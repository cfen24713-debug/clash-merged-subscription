# Clash 整合订阅

把两个公开免费节点聚合源自动合并成一份 Clash / Mihomo 配置，每 6 小时由 GitHub Actions 自动更新。

## 订阅链接

```
https://raw.githubusercontent.com/cfen24713-debug/clash-merged-subscription/main/clash.yaml
```

在 Clash Verge Rev / Mihomo Party 里新建订阅、粘贴上面的链接即可（建议开启订阅自动更新）。

CDN 备用链接（raw 连不上时用）：

```
https://cdn.jsdelivr.net/gh/cfen24713-debug/clash-merged-subscription@main/clash.yaml
```

## 来源

- [chengaopan/AutoMergePublicNodes](https://github.com/chengaopan/AutoMergePublicNodes) 的 `list.meta.yml`
- [such757/freeip](https://github.com/such757/freeip) 的 `output/clash.yaml`（含家宽/住宅 IP 节点）

合并时按「协议 + 服务器 + 端口 + 凭据」去重，节点名前缀 `[A]` = AutoMerge 来源，`[F]` = freeip 来源，`🏠` = 住宅/家宽 IP。分组包含延迟最低（自动测速）、自动选择（故障转移）、家宽节点、地区分组和手动选择；分流规则沿用 AutoMerge 的规则集（广告拦截、国内直连等）。

## AI 分流

配置顶部有四个 AI 专用手动组：`🤖 AI-Claude`、`🤖 AI-OpenAI`、`🤖 AI-Gemini`、`🤖 AI-DevTools`（Cursor / Windsurf / Perplexity / Copilot 等）。对应域名规则置于规则表最前面，候选节点只含美/日/新/台/英/德/韩等地区的非明文节点（家宽节点排最前，已排除香港/大陆/澳门），不会直连兜底。

用法：在每个 AI 组里**手动固定一个测通的节点**长期用，不要选自动测速组——AI 服务对频繁切 IP 敏感，容易掉登录态或触发风控。Claude 风控最严，建议单独固定最干净的出口。域名清单改编自 [sajabahvly/mihomo-ai-rules](https://github.com/sajabahvly/mihomo-ai-rules)（MIT），已删减过宽条目，规则内嵌在 `merge_clash.py` 里生成，不依赖第三方仓库更新。

## 注意

- 含 hysteria2 / anytls / mieru 等协议，**需要 Mihomo 内核客户端**（Clash Verge Rev、Mihomo Party 等），老版 Clash for Windows 无法解析。
- 节点全部来自公开免费聚合，**未经信任验证，不要用来登录银行、邮箱等敏感账号**。
- HTTP/SOCKS5 明文节点被排除在自动测速之外，单独放在「⚠️ HTTP/SOCKS5 明文节点」分组，不建议使用。

## 本地运行

```bash
pip install pyyaml
python3 merge_clash.py
```
