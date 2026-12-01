# AGENTS.md — nyl星图（公开接手入口）

本仓库是「nyl星图」的全部源码与已发布产物：中文站 <https://lxp4.github.io/>，英文站 `/en/`。
纯静态、零后端，`main` 分支直接由 GitHub Pages 发布。

## 目录

```
index.html / en/index.html          中英首页（由脚本生成，卡片是真 HTML）
d/<id>/ · en/d/<id>/                每条优惠的中英独立详情页（含归档条目）
category/<slug>/ · en/category/<slug>/  6 类目页（ai / crypto / bank / cloud / esim / software）
archive/ · en/archive/              归档列表页（全部已结束条目，按截止时间倒序）
collections/ · en/collections/      场景专辑索引 + 12 个专辑页（零门槛、中国可办、≥$100、即将截止等）
compare/ · en/compare/              六个分区的横向对比表（真 <table>，带 caption 与 th scope）
feed.xml · feed.json · en/feed.*    订阅源（RSS 2.0 / JSON Feed 1.1，最新 50 条在效条目）
about|privacy|disclosure/ · en/…    合规页（中英各一份；披露页的项目清单由 affiliates.json 生成）
data/deals.json                     优惠数据（中文，12 项标准字段 + 资格/通信等扩展字段）
data/affiliates.json                联盟项目注册表（总开关默认关；启用后按分区策略自动挂链与披露）
data/deals_en.json                  英文翻译，按 id 一一对应
data/meta.json                      统计与最后更新时间
data/sources.json                   信源分层调度表（P0/P1/P2，含暂停与手动源）
scripts/                            common / i18n / maintain_deals / build_site / check_schema / plan_round / affiliates 等
docs/                               规则文档：scoring、dedup-key、eligibility-fields
assets/                             css / js / 本地品牌图标（48×48 WebP）
```

## 构建与发布

```bash
python3 scripts/maintain_deals.py   # 去重、补 added_at、标状态、归档、写 meta 与 sitemap
python3 scripts/build_site.py       # 生成全部页面；任一校验不过就构建失败
```

- `build_site.py` 内含 `validate()`、`check_en_pages()`（英文页不许残留中日文）、`check_descriptions()`（120–156 字）与结构化数据体检，失败即中止。
- 产物（`index.html`、`en/`、`d/`、`en/d/`、`category/`、`en/category/`、`archive/`、`en/archive/`、`collections/`、`en/collections/`、`compare/`、`en/compare/`、`feed.xml`、`feed.json`、`en/feed.*`、合规页、`data/meta.json`、`data/search-index.zh.json`、`data/search-index.en.json`、`sitemap.xml`、`sitemap-N.xml`、`sitemap-plain.xml`）都提交进仓库，`main` 推送即上线。搜索索引这两份 JSON 是首页搜索弹窗按需 fetch 的数据源（首页只挂 `/data/search-index.<lang>.json?v=<内容哈希>`），漏提交会让页面请求到旧索引。
- 巡检取本轮计划：`python3 scripts/plan_round.py --json`；结束时用 `--mark-hit` / `--mark-done` / `--mark-zero` 回写 `data/sources.json`。
- 根目录不放任何第三方站长验证文件；需要验证 Search Console / IndexNow 时，用自己账号重新生成后再放进仓库，并在本文件里补一行说明。
- 不要提交 `reports/`（内部回测表）与 `scripts/__pycache__/`。

## 改动规则

- 收录口径、字段、门槛分类、区服区分、eSIM 9 维、SEO 与校验口径**只在 `README.md` 与 `docs/` 维护**；本文件不复写，冲突时以它们为准。
- 改数据后必须重跑构建；英文缺字段会回退中文，构建会打印「缺少英文翻译」清单，请补齐 `data/deals_en.json`。
- **中文 `title` 的空格边界**：中文与英文 / 数字 / 标点之间不加空格（`[美区]Clear Street券商3%现金配比：最高$10,000`）；纯英文单词之间留单个空格（`Google Cloud`、`U.S. Bank`、`Drei eSIM`、`Bill Pay`）；**英文词 / 品牌后接数值时留一个空格**（`eSIM 3–7天`、`Talkmobile 150GB`、`Capital One 360 Checking`、`Verizon 30天`、`AED 400`、`Gemini 3.1 Pro`）。数字 + 单位仍连写不拆（`1GB`、`500MB`、`1USDT`、`24h`、`30+`、`1C2G`），常见型号 / 缩写 / 版本号 / 优惠码不动（`B2B`、`Web3`、`S3`、`v2`、`H100`、`3D`、`4G`、`5G`、`iOS18`、`MI300X`、`IPv4`、`Qwen4-Max`、`GLM-5.3-Flash`、`MAKE400`）。英文站 `data/deals_en.json` 的 `title` 照常使用英文空格。
- **文案精炼（强制）**：`content` 写短句精炼、目标约 100–220 字（复杂阶梯奖励、多维 eSIM 参数可酌情略长，但不得有废话）。禁播报腔前缀（「官方活动页（2026-11-xx 实读）：」「官网写明」式整段广播），禁重复「开始及截止时间」已单独展示的起止日期套话；多条硬事实用分号或短句并列，不用连篇连接词。`conditions` 约 40–100 字，只写参与前提与硬门槛。
- **`regions` 只写简明区服**：格式 `[区标] 简明地区 + 核心地域限制`，一般 6–25 字（国家/州清单本身即限制时可略长），**禁**把参与条件、开户步骤、KYC 材料清单整段搬进 `regions`，那些放 `conditions`。
- 压缩必须是**无损**的：金额档位、返现比例、截止日期、优惠码、SSH/端口/IP/Docker 限制、eSIM 9 维参数（含号 / 漫游 / VoWiFi / eUICC）、资格门槛（税号 / eVisa / 居留抽查等）一律不得删减或改写数值。
- 归档条目永久保留，不清理；归档页的替代推荐与 JSON-LD 由构建自动生成。

## 真实性 6 条

1. 已实现与计划分开，未上线的不要写成已上线。
2. 只收录能在官方页面核实的优惠；不确定的字段写「待核实」并放进风险提示。
3. 严禁编造优惠、金额、截止日或链接。
4. 区分区服（美区 / 英区 / 德区等）与币种，不同区服分别核验，不合并。
5. 被否决或已归档的方案不要当成现行做法。
6. 代码与数据现状优先于文档描述；发现矛盾先标记，不擅自选。

## 接手顺序

`AGENTS.md` → `README.md` → 需要的 `docs/` → 核对 `data/` 与 `scripts/`。
先输出：项目理解、当前阶段、不可擅改的规则、文档与代码不一致处、最重要待办、建议下一步。
**在维护者确认理解正确之前，不改代码、不推送。**

## 维护边界

- 本仓库就是这套站点的全部：源码、数据、生成产物与规则文档都在里面，不依赖任何外部私有仓库或第三方后台。
- 投稿收件箱是仓库 Issues（`SUBMIT_ISSUES_URL`），站点没有任何自有服务端、统计脚本或广告脚本。
- 站内所有链接默认都是官方活动页直链；要接入合作推广，只改 `data/affiliates.json`（总开关 + 该项目 active + 真实
  aff_url / coupon_code），构建会自动加「推广」标与 `rel="sponsored"`，并同步重写 `/disclosure/`。不要手工往 `deals.json`
  里塞第三方邀请码，也不要直接改披露页的项目清单。
- 场景专辑只靠 `deals.json` 既有字段筛（`collection_match()`），不手工点名条目；新增专辑要同时补 `i18n.COLLECTIONS`
  的中英文案，改筛选口径要同步改本文件与 README 的口径表。
- `is_ath` / `value_hist` / `ath_note` 只在有官方依据时填写；没有任何依据就不标「历史最高」（构建另算的「同品牌在册最高」
  只陈述本站收录范围，不是品牌历史最高）。
