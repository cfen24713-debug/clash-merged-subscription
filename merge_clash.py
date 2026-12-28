#!/usr/bin/env python3
"""Merge AutoMergePublicNodes (list.meta.yml) + freeip (output/clash.yaml)
into one Mihomo / Clash Meta config (clash.yaml in this repo).

Sources (upstream repos, auto-updated):
  - https://github.com/chengaopan/AutoMergePublicNodes
  - https://github.com/such757/freeip

Run by GitHub Actions every 6 hours; can also be run locally:
    pip install pyyaml && python3 merge_clash.py

AI routing groups (🤖 AI-Claude / AI-OpenAI / AI-Gemini / AI-DevTools) are
generated here too: fixed single-node select groups so AI sessions do not
hop IPs. Domain list adapted from sajabahvly/mihomo-ai-rules (MIT),
trimmed of over-broad entries (generic LiveKit hosts, ai.com).
"""
import collections
import copy
import datetime
import pathlib
import re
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
    ("🇺🇸 美国", ["美国", "United States", "🇺🇸", "US", "USA"]),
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


def match_region(name, keywords):
    """Region match by flag / Chinese / English name, or by country code as a
    standalone token. Token matching avoids substring false positives such as
    "de" inside "speednode" or "us" inside "Australia"."""
    for k in keywords:
        if k.isalpha() and k.isupper() and len(k) <= 3:
            if re.search(rf"(?<![A-Za-z]){k}(?![A-Za-z])", name):
                return True
        elif k.lower() in name.lower():
            return True
    return False


# AI groups: candidate regions in priority order (HK/CN/MO always excluded).
AI_REGION_LABELS = [
    "🇺🇸 美国", "🇯🇵 日本", "🇸🇬 新加坡", "🇹🇼 台湾", "🇬🇧 英国",
    "🇩🇪 德国", "🇰🇷 韩国", "🇨🇦 加拿大", "🇦🇺 澳大利亚", "🇫🇷 法国", "🇳🇱 荷兰",
]
AI_EXCLUDE_KEYWORDS = ["香港", "Hong Kong", "🇭🇰", "HK", "中国", "澳门", "CN", "MO"]

# (group name, rule prefixes without target). Adapted from
# sajabahvly/mihomo-ai-rules (MIT); generic livekit hosts and ai.com dropped.
AI_GROUPS = [
    ("🤖 AI-Claude", [
        "DOMAIN-SUFFIX,anthropic.com",
        "DOMAIN-SUFFIX,claude.ai",
        "DOMAIN-SUFFIX,claude.com",
        "DOMAIN-SUFFIX,claudeusercontent.com",
        "DOMAIN-SUFFIX,clau.de",
        "DOMAIN-SUFFIX,claude.gg",
        "DOMAIN-SUFFIX,claude.site",
        "DOMAIN,servd-anthropic-website.b-cdn.net",
    ]),
    ("🤖 AI-OpenAI", [
        "DOMAIN-SUFFIX,openai.com",
        "DOMAIN-SUFFIX,chatgpt.com",
        "DOMAIN-SUFFIX,chat.com",
        "DOMAIN-SUFFIX,oaistatic.com",
        "DOMAIN-SUFFIX,oaiusercontent.com",
        "DOMAIN-SUFFIX,sora.com",
        "DOMAIN-SUFFIX,chatgpt.livekit.cloud",
        "DOMAIN,openaiapi-site.azureedge.net",
        "DOMAIN,openaicom-api-bdcpf8c6d2e9atf6.z01.azurefd.net",
        "DOMAIN,openaicomproductionae4b.blob.core.windows.net",
        "DOMAIN,production-openaicom-storage.azureedge.net",
    ]),
    ("🤖 AI-Gemini", [
        "DOMAIN-SUFFIX,gemini.google.com",
        "DOMAIN-SUFFIX,generativelanguage.googleapis.com",
        "DOMAIN-SUFFIX,aistudio.google.com",
        "DOMAIN-SUFFIX,makersuite.google.com",
        "DOMAIN-SUFFIX,ai.google.dev",
        "DOMAIN-SUFFIX,notebooklm.google.com",
        "DOMAIN-SUFFIX,jules.google.com",
        "DOMAIN-SUFFIX,labs.google",
        "DOMAIN-SUFFIX,deepmind.com",
        "DOMAIN-SUFFIX,deepmind.google",
        "DOMAIN-SUFFIX,aisandbox-pa.googleapis.com",
        "DOMAIN-SUFFIX,geller-pa.googleapis.com",
        "DOMAIN-SUFFIX,proactivebackend-pa.googleapis.com",
        "DOMAIN-SUFFIX,alkalimakersuite-pa.clients6.google.com",
        "DOMAIN,bard.google.com",
    ]),
    ("🤖 AI-DevTools", [
        "DOMAIN-SUFFIX,cursor.com",
        "DOMAIN-SUFFIX,cursor.sh",
        "DOMAIN-SUFFIX,cursor-cdn.com",
        "DOMAIN-SUFFIX,windsurf.com",
        "DOMAIN-SUFFIX,windsurf.ai",
        "DOMAIN-SUFFIX,codeium.com",
        "DOMAIN-SUFFIX,v0.dev",
        "DOMAIN-SUFFIX,v0.app",
        "DOMAIN-SUFFIX,bolt.new",
        "DOMAIN-SUFFIX,lovable.dev",
        "DOMAIN-SUFFIX,augmentcode.com",
        "DOMAIN-SUFFIX,manus.im",
        "DOMAIN-SUFFIX,perplexity.ai",
        "DOMAIN-SUFFIX,pplx.ai",
        "DOMAIN-SUFFIX,x.ai",
        "DOMAIN-SUFFIX,grok.com",
        "DOMAIN-SUFFIX,mistral.ai",
        "DOMAIN-SUFFIX,cohere.ai",
        "DOMAIN-SUFFIX,cohere.com",
        "DOMAIN-SUFFIX,groq.com",
        "DOMAIN-SUFFIX,openrouter.ai",
        "DOMAIN-SUFFIX,poe.com",
        "DOMAIN-SUFFIX,api.githubcopilot.com",
        "DOMAIN-SUFFIX,copilot-proxy.githubusercontent.com",
        "DOMAIN-SUFFIX,huggingface.co",
        "DOMAIN-SUFFIX,meta.ai",
    ]),
]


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
            if raw.get("type") in RISKY_TYPES:  # plaintext http/socks5: drop entirely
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
        members = [n for n in safe_names if match_region(n, keywords)]
        if members:
            region_groups.append({"name": label, "type": "select", "proxies": members})

    # AI candidates: safe (non-plaintext) nodes in AI-supported regions,
    # residential first, then the 🏠 group, then the rest by region priority.
    # Never fall back to DIRECT: AI traffic must not leak out unproxied.
    region_keywords = dict(REGIONS)

    def ai_region_rank(name):
        if match_region(name, AI_EXCLUDE_KEYWORDS):
            return None
        for rank, label in enumerate(AI_REGION_LABELS):
            if match_region(name, region_keywords[label]):
                return rank
        return None

    safe_set = set(safe_names)
    ai_res = sorted(
        (n for n in res_names if n in safe_set and ai_region_rank(n) is not None),
        key=lambda n: (ai_region_rank(n), n),
    )
    ai_other = sorted(
        (n for n in safe_names if n not in res_names and ai_region_rank(n) is not None),
        key=lambda n: (ai_region_rank(n), n),
    )
    ai_proxies = ai_res + (["🏠 家宽节点"] if res_names else []) + ai_other
    if not ai_proxies:
        ai_proxies = ["🚀 选择代理"]
    ai_groups = [
        {"name": group, "type": "select", "proxies": list(ai_proxies)}
        for group, _ in AI_GROUPS
    ]

    test_url = "http://www.gstatic.com/generate_204"
    groups = [
        {"name": "🚀 选择代理", "type": "select",
         "proxies": ["🔰 延迟最低", "♻ 自动选择", "🏠 家宽节点", "✅ 手动选择", "DIRECT"]},
        *ai_groups,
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
    # AI rules first so they win over generic upstream rules.
    for group, prefixes in AI_GROUPS:
        rules.extend(f"{prefix},{group}" for prefix in prefixes)
    for rule in auto_doc.get("rules") or []:
        rules.append(str(rule))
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
        "# 🤖 AI-Claude/OpenAI/Gemini/DevTools 为 AI 专用手动组：固定一个节点用，勿选自动测速组以免频繁切 IP。\n"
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
    print(f"ai_candidates={len(ai_proxies)} (residential={len(ai_res)}) "
          f"ai_rules={sum(len(p) for _, p in AI_GROUPS)} first={ai_proxies[:3]}")


if __name__ == "__main__":
    main()
