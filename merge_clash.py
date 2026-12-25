#!/usr/bin/env python3
"""Merge AutoMergePublicNodes (list.meta.yml) + freeip (output/clash.yaml)
into one Mihomo / Clash Meta config (clash.yaml in this repo).

Sources (upstream repos, auto-updated):
  - https://github.com/chengaopan/AutoMergePublicNodes
  - https://github.com/such757/freeip

Run by GitHub Actions every 6 hours; can also be run locally:
    pip install pyyaml && python3 merge_clash.py
"""
import collections
import copy
import datetime
import pathlib
import urllib.request

import yaml

BASE = pathlib.Path(__file__).resolve().parent
OUT = BASE / "clash.yaml"

SOURCES = {
    "auto": "https://raw.githubusercontent.com/chengaopan/AutoMergePublicNodes/master/list.meta.yml",
    "free": "https://raw.githubusercontent.com/such757/freeip/main/output/clash.yaml",
    "res": "https://raw.githubusercontent.com/such757/freeip/main/output/residential-clash.yaml",
}

REGIONS = [
    ("🇯🇵 日本", ["日本", "Japan", "🇯🇵", "JP"]),
    ("🇺🇸 美国", ["美国", "United States", "🇺🇸", "US"]),
    ("🇹🇼 台湾", ["台湾", "Taiwan", "🇹🇼", "TW"]),
    ("🇭🇰 香港", ["香港", "Hong Kong", "🇭🇰", "HK"]),
    ("🇸🇬 新加坡", ["新加坡", "Singapore", "🇸🇬", "SG"]),
    ("🇬🇧 英国", ["英国", "United Kingdom", "🇬🇧", "UK", "GB"]),
    ("🇩🇪 德国", ["德国", "Germany", "🇩🇪", "DE"]),
    ("🇫🇷 法国", ["法国", "France", "🇫🇷", "FR"]),
    ("🇰🇷 韩国", ["韩国", "Korea", "🇰🇷", "KR"]),
    ("🇨🇦 加拿大", ["加拿大", "Canada", "🇨🇦", "CA"]),
    ("🇳🇱 荷兰", ["荷兰", "Netherlands", "🇳🇱", "NL"]),
    ("🇦🇺 澳大利亚", ["澳大利亚", "Australia", "🇦🇺", "AU"]),
]

# Plaintext open proxies: kept for manual use, excluded from auto groups.
RISKY_TYPES = {"http", "socks5"}


def cred_key(p):
    return (
        p.get("type"),
        str(p.get("server", "")).lower(),
        p.get("port"),
        p.get("uuid") or p.get("password") or p.get("auth") or "",
    )


def richness(p):
    """Prefer the fuller description of the same node."""
    score = len(p)
    if p.get("tls"):
        score += 2
    if p.get("udp"):
        score += 1
    if p.get("network") not in (None, "tcp"):
        score += 1
    return score


def load(url):
    req = urllib.request.Request(url, headers={"User-Agent": "clash-merge/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return yaml.safe_load(resp.read().decode("utf-8"))


def main():
    auto_doc = load(SOURCES["auto"])
    free_doc = load(SOURCES["free"])
    res_doc = load(SOURCES["res"])
    for label, doc in (("auto", auto_doc), ("free", free_doc), ("res", res_doc)):
        if not isinstance(doc, dict) or not doc.get("proxies"):
            raise SystemExit(f"source {label} returned no proxies; keeping old clash.yaml")

    residential_keys = {cred_key(p) for p in res_doc["proxies"]}
    residential_names = {cred_key(p): p["name"] for p in res_doc["proxies"]}

    merged = {}  # cred_key -> (proxy, source)
    for source, proxies in (("Auto", auto_doc["proxies"]), ("freeip", free_doc["proxies"])):
        for raw in proxies:
            if not raw.get("server") or not raw.get("port") or not raw.get("type"):
                continue
            p = copy.deepcopy(raw)
            key = cred_key(p)
            if key in merged and richness(merged[key][0]) >= richness(p):
                continue
            merged[key] = (p, source)

    proxies, auto_names, free_names, res_names, risky_names = [], [], [], [], []
    used_names = collections.Counter()
    for key, (p, source) in merged.items():
        is_res = key in residential_keys
        base_name = residential_names[key] if is_res else str(p.get("name") or key[1])
        prefix = "🏠 " if is_res else ("[A] " if source == "Auto" else "[F] ")
        name = prefix + base_name
        used_names[name] += 1
        if used_names[name] > 1:
            name = f"{name} #{used_names[name]}"
        p["name"] = name
        proxies.append(p)
        (auto_names if source == "Auto" else free_names).append(name)
        if is_res:
            res_names.append(name)
        if p["type"] in RISKY_TYPES:
            risky_names.append(name)

    proxies.sort(key=lambda p: p["name"])
    all_names = [p["name"] for p in proxies]
    safe_names = [p["name"] for p in proxies if p["type"] not in RISKY_TYPES]
    auto_names.sort(); free_names.sort(); res_names.sort(); risky_names.sort()

    region_groups = []
    for label, keywords in REGIONS:
        members = [n for n in safe_names if any(k in n for k in keywords)]
        if members:
            region_groups.append({"name": label, "type": "select", "proxies": members})

    test_url = "http://www.gstatic.com/generate_204"
    groups = [
        {"name": "🚀 选择代理", "type": "select",
         "proxies": ["🔰 延迟最低", "♻ 自动选择", "🏠 家宽节点", "✅ 手动选择", "DIRECT"]},
        {"name": "🔰 延迟最低", "type": "url-test", "proxies": safe_names,
         "url": test_url, "interval": 600, "tolerance": 50, "lazy": True},
        {"name": "♻ 自动选择", "type": "fallback", "proxies": safe_names,
         "url": test_url, "interval": 600, "lazy": True},
        {"name": "🏠 家宽节点", "type": "select",
         "proxies": (["🏠 家宽自动"] + res_names) if res_names else ["DIRECT"]},
        {"name": "🏠 家宽自动", "type": "url-test", "proxies": res_names or ["DIRECT"],
         "url": test_url, "interval": 600, "tolerance": 50, "lazy": True},
        {"name": "📦 AutoMerge 节点", "type": "url-test",
         "proxies": [n for n in auto_names if n in safe_names] or ["DIRECT"],
         "url": test_url, "interval": 600, "tolerance": 50, "lazy": True},
        {"name": "📦 freeip 节点", "type": "url-test",
         "proxies": [n for n in free_names if n in safe_names] or ["DIRECT"],
         "url": test_url, "interval": 600, "tolerance": 50, "lazy": True},
        {"name": "✅ 手动选择", "type": "select", "proxies": all_names},
        {"name": "⚠️ HTTP/SOCKS5 明文节点", "type": "select",
         "proxies": risky_names or ["DIRECT"]},
        {"name": "🗺️ 选择地区", "type": "select",
         "proxies": [g["name"] for g in region_groups] or ["DIRECT"]},
        *region_groups,
        {"name": "🌐 突破锁区", "type": "select", "proxies": ["🚀 选择代理", "DIRECT"]},
        {"name": "❓ 疑似国内", "type": "select", "proxies": ["DIRECT", "🚀 选择代理"]},
        {"name": "🐟 漏网之鱼", "type": "select", "proxies": ["🚀 选择代理", "DIRECT"]},
        {"name": "🚨 病毒网站", "type": "select", "proxies": ["REJECT", "DIRECT"]},
        {"name": "⛔ 广告拦截", "type": "select", "proxies": ["REJECT", "DIRECT"]},
    ]

    rules = [
        "IP-CIDR,127.0.0.0/8,DIRECT,no-resolve",
        "IP-CIDR,192.168.0.0/16,DIRECT,no-resolve",
        "IP-CIDR,10.0.0.0/8,DIRECT,no-resolve",
        "IP-CIDR,172.16.0.0/12,DIRECT,no-resolve",
    ]
    for rule in auto_doc.get("rules") or []:
        rule = str(rule)
        if rule.startswith("GEOIP,CN,"):
            rules.append("GEOIP,TW,DIRECT")  # user is in Taiwan: local traffic direct
        rules.append(rule)
    if not any(r.startswith("MATCH,") for r in rules):
        rules.append("MATCH,🐟 漏网之鱼")

    config = {
        "mixed-port": 7890,
        "allow-lan": False,
        "mode": "rule",
        "log-level": "info",
        "ipv6": True,
        "external-controller": "127.0.0.1:9090",
        "unified-delay": True,
        "tcp-concurrent": True,
        "dns": {
            "enable": True,
            "listen": ":1053",
            "ipv6": True,
            "enhanced-mode": "fake-ip",
            "fake-ip-range": "198.18.0.1/16",
            "nameserver": [
                "https://dns.google/dns-query",
                "https://cloudflare-dns.com/dns-query",
            ],
            "fallback": ["8.8.8.8", "1.1.1.1"],
        },
        "proxies": proxies,
        "proxy-groups": groups,
        "rules": rules,
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    today = datetime.date.today().isoformat()
    header = (
        f"# Clash / Mihomo 整合配置 · 生成于 {today}\n"
        f"# 来源: AutoMergePublicNodes list.meta.yml ({len(auto_doc['proxies'])} 节点)"
        f" + freeip output/clash.yaml ({len(free_doc['proxies'])} 节点)"
        f"，去重后 {len(proxies)} 节点，其中家宽 {len(res_names)} 个\n"
        "# [A]=AutoMerge 来源 [F]=freeip 来源 🏠=住宅/家宽 IP\n"
        "# 公开免费节点未经信任验证，勿用于登录银行、邮箱等敏感账号。\n"
        "# 含 hysteria2/anytls/mieru 等协议，需 Clash Verge Rev / Mihomo Party 等 Mihomo 内核客户端。\n"
    )
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(header)
        yaml.safe_dump(config, fh, allow_unicode=True, sort_keys=False, width=120)

    types = collections.Counter(p["type"] for p in proxies)
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")
    print(f"proxies={len(proxies)} types={dict(types)}")
    print(f"auto={len(auto_names)} freeip={len(free_names)} residential={len(res_names)} "
          f"risky(http/socks5)={len(risky_names)} groups={len(groups)} rules={len(rules)}")


if __name__ == "__main__":
    main()
