# nyl星图

全球优惠情报导航：AI 工具大全、Crypto 空投与积分、海外银行·U卡·跨境汇款、全球 VPS 与云资源、全球 eSIM 指南、软件与数字服务。
每个条目都带价值、门槛与截止时间，点击直达官方活动页。

线上地址：

- 中文：<https://lxp4.github.io/>
- English：<https://lxp4.github.io/en/>（`https://lxp4.github.io/?lang=en` 也可直接进英文版）
- 仓库：<https://github.com/lxp4/lxp4.github.io>（`main` 分支由 GitHub Pages 直接发布，仓库 Issues 就是投稿收件箱）

品牌与视觉：中文名「nyl星图」、英文名「nyl星图」，副标「全球优惠 · 逐条核源 / Global perks · source-checked」；
配色是冷白纸底 + 星紫主色（`--amber` 系列实值为 `#5B4BE0` 一族）+ 青绿副色（`--mint` 系列为 `#0E7C6B` 一族）+ 陶橘告警色。
旧品牌、旧配色与旧站长的外链、统计 ID、投稿接口都不在仓库里，构建产物里也搜不到。

## 结构

```
index.html              # 中文静态页面（纯中文 DOM，由脚本生成，卡片全部是真 HTML，利于 SEO）
en/index.html           # 英文静态页面（纯英文 DOM，英文 title / description / OG，方便分享到英文社区）
d/<id>/index.html       # 每条优惠的中文独立详情页（含已归档条目，页顶挂归档提示），给外链与搜索长尾一个稳定落脚点
en/d/<id>/index.html    # 每条优惠的英文独立详情页（title / description / canonical / hreflang / og / JSON-LD 各自独立）
category/<slug>/index.html     # 6 大类的中文静态目录页（banner 面包屑 / 导语 / 全部活跃优惠 / 其他分类导航）
en/category/<slug>/index.html  # 同上，纯英文；slug 取 ai / crypto / bank / cloud / esim / software
archive/index.html             # 归档列表页：全部已结束条目按截止时间倒序，可展开卡片 / 翻页 / 进详情页
en/archive/index.html          # 同上，纯英文（与 /archive/ 的 hreflang 互指）
collections/index.html         # 场景专辑索引：12 个按处境筛选的入口
collections/<slug>/index.html  # 单个专辑（零门槛 / 中国可办 / ≥$100 / 30 天内截止 / 免费 eSIM / 永久免费云 / AI 额度 / 学生 / 不绑卡 / 加密新人 / 开户奖 / 本周新收录）
en/collections/…               # 同上，纯英文
compare/index.html             # 六个分区的横向对比表（价值 / 门槛 / 地区 / 截止 / 直达）
en/compare/index.html          # 同上，纯英文
feed.xml · feed.json           # 中文订阅源（RSS 2.0 / JSON Feed 1.1，各取最新 50 条在效条目）
en/feed.xml · en/feed.json     # 英文订阅源
about|privacy|disclosure/index.html     # 合规页（中英各一份，页脚只有一行「关于 · 隐私 · 披露」文字链接）
en/about|privacy|disclosure/index.html  # 同上，纯英文；给 AdSense 审核与投稿说明用
assets/css/style.css        # 手写样式：公共骨架 + 首页（刊头 / 检索台 / 精选 / 目录 / 条目行 / 弹层）
assets/css/detail.css       # 手写样式：详情页、分类页、归档页、合规页（.pa-d-* / .pa-cat-* / .pa-legal-*）
assets/css/consent.css      # 手写样式：Cookie 同意抽屉（只有 CONSENT_REQUIRED=1 时页面才引用）
assets/css/style.min.css    # 构建产物：style.css 压缩（全站都引用）
assets/css/detail.min.css   # 构建产物：detail.css 压缩（详情 / 分类 / 归档 / 合规页引用）
assets/css/consent.min.css  # 构建产物：consent.css 压缩
assets/js/app.js        # 检索台筛选 / 条目展开 / 全库搜索弹层 / 投稿弹层 / 抽屉（构建期压成 app.min.js）
assets/fav/<domain>.webp # 构建时缓存到本地的站点图标（48×48 WebP，境内直连即可显示，不依赖 google.com）
assets/og-cover.png     # 1200×630 中文社交分享封面（scripts/make_og_cover.py 生成）
assets/og-cover-en.png  # 1200×630 英文社交分享封面（/en/ 的 og:image，同一脚本 `en` 参数生成）
data/deals.json         # 优惠条目（中文 12 项标准字段；抽奖 / 阶梯类另有 value_expected）
data/affiliates.json    # 联盟项目注册表（总开关 + 每项目 active / aff_url / coupon_code；默认全关）
data/deals_en.json      # 全部条目的英文翻译，按 id 对应 deals.json（title / highlight / regions / value / content / conditions / steps / risk / source）
data/meta.json          # 统计与最后更新时间
data/sources.json       # 信源分层调度表（P0/P1/P2 + 暂停源 + 关键词组），plan_round.py 读它、回写各源的抓取时间
scripts/common.py          # 共用常量与函数（北京时间、类别、状态、value_expected）
scripts/i18n.py            # 界面文案的中英对照表、类别 / 门槛英文标签、英文日期格式
scripts/maintain_deals.py  # 去重、状态标记、归档、meta 与 sitemap（索引 + 分片，含 /en/ 与 hreflang）
scripts/build_site.py      # 由 deals.json + deals_en.json 生成中英两个 index.html、全部 /d/<id>/ 与 /en/d/<id>/ 详情页、12 个分类目录页、24 个专辑页、2 个对比页、4 个订阅源，并重建 sitemap.xml（索引）+ sitemap-N.xml（分片）+ sitemap-plain.xml（精简诊断版）
scripts/check_schema.py    # 结构化数据体检：每段 ld+json 必须合法 JSON，Offer / HowTo 字段齐全（构建时自动跑，也可单独跑）
scripts/make_og_cover.py   # 生成中英两张分享封面（`python3 scripts/make_og_cover.py` 全出，加 `en` 只出英文）
scripts/plan_round.py      # 采集调度器：按轮次挑到期源、轮转关键词、排重核队列、回写抓取时间（--dry-run / --json / --status / --validate）
scripts/affiliates.py      # 联盟注册表的读取、域名匹配、分区策略（secondary / link）与配置体检
scripts/eligibility.py     # 参与资格 6 个字段的枚举、默认值、双语标签与 JSON-LD（eligibleRegion / ineligibleRegion）取数
scripts/label_eligibility.py # Bank / eSIM 的 6 个资格字段逐条标定（幂等，漏标直接报错）
scripts/label_deals.py     # kyc_level / vowifi / utility（U）逐条标定（幂等，漏标直接报错）
scripts/dedup_audit.py     # dedup_key 巡检：缺失 / 格式错 / 撞键 + 疑似重复清单（--write 顺带写 docs/dedup-audit.md）
docs/scoring.md             # 分类排序的打分规则（只在构建时算分，前端永不重排）
docs/dedup-key.md           # 去重键 dedup_key 的四段格式与生成规则
docs/eligibility-fields.md  # 参与资格 6 个字段的口径、页面渲染与 kyc_level 的对应关系
docs/workflows-reference/daily-rebuild.yml  # 每日重建工作流模板（不放进 .github/workflows）
ads.txt                        # AdSense 发布商授权文件（当前只有注释，拿到 pub-… 后取消注释填 ID）
robots.txt                     # Sitemap: https://lxp4.github.io/sitemap.xml（索引）
sitemap.xml                    # sitemap index，只列 sitemap-1.xml …（不进页面、由脚本生成）
sitemap-N.xml                  # 分片（每片 ≤ 450 条 URL，中英两版同片，带 xhtml:link 与 lastmod）
sitemap-plain.xml               # 精简诊断版：同一批 URL，只有 loc + lastmod，用于排查 Google 抓取
reports/score_explain.csv # 构建时写的内部回测表（不进 sitemap、不被页面链接、.gitignore 忽略，线上不存在）
```

规则文档都在 `docs/`，改口径前先读它们：[分类排序打分](docs/scoring.md) · [去重键 dedup_key](docs/dedup-key.md) · [参与资格字段](docs/eligibility-fields.md)。

**首页瘦身（2026-11-21）**：首页的分类 module 只内联「四个聚合分区用到的卡 + 每类按 S 前
25 条」（`HOME_CAT_CARDS`，合计 155 张卡、155 个「详情页 ↗」），其余全部由 `/category/<slug>/` 承接；每个
模块底部有一颗「查看全部 N 条 · 分类名 →」。搜索仍覆盖全库：索引拆成 `t/h/k/c/p`
五张表，搜索或筛时把首页没内联的在效条目补成一行轻量结果行（点进 `/d/<id>/`），
平时不为全库铺 DOM。验收口径：gzip ≤ 250KB、DOM ≤ 1.3 万、CLS = 0。

**首页 DOM 再瘦身（2026-12-01）**：卡片数量随收录一直涨（178 张时 18,279 个节点、超过 1.3 万上限），
根因是每张卡折叠时也把整个展开面板（6 个字段 + 步骤 + 风险 + 页脚，约 66 个节点）铺在首屏 DOM 里。
现在折叠卡的详情写进 `<template class="d-tpl">`（惰性内容，不进文档树、不参与样式计算、也数不进
`querySelectorAll('*')`），第一次展开时由 `app.js` 的 `mountDetail()` 把子树搬进 `.detail-in`，
之后的 DOM 与搬迁前一模一样（展开动画、点按复制、优惠内容浮层全部走原选择器）。
实测（无头 Chromium，390×844 与 1280×900）：元素数 **18,279 → 6,267**、`index.html` gzip **224.5KB**、
CLS **0**、零横向溢出、展开 / 复制 / 浮层全部正常；归档卡的虚线框也改成纯 CSS
`border: 1.5px dashed`（去掉每张卡一个内联 SVG 描边与整卡 `opacity`，安卓 WebView 上不再漏绘）。

**分类页增量（2026-12-01）**：6 个中英文分类页（共 12 页）把 H1 / `<title>` 换成带长尾词的写法
（如「AI 工具免费额度与优惠大全」），整块 `ul.cat-list` 按子主题拆成 `<h2 class="cat-h2">` 小节
（卡片仍是同一个 `a.cat-card`，样式未改），页底补 4 条该分类专属 FAQ（同时输出 `FAQPage`
结构化数据）+「最近收录」，`.cat-arch` 与 `.cat-chips` 保留。新增小节/问答文案在
`scripts/i18n.py` 的 `CAT_SECTIONS` / `CAT_FAQ`，归类规则在 `scripts/build_site.py` 的 `sect_match()`。

## 投稿 / 反馈（原生弹窗 → GitHub Issue）

右侧滑轨正上方的「投稿 / Submit」按钮打开**纯原生 `<dialog>` 弹窗**（Gmail 写信式布局：
左上 `←` 关闭、横线分行的名称 / 链接 / 地区 / 亮点说明），不加载任何第三方脚本。

- **收件箱是本仓库的 Issues**：`scripts/build_site.py` 的 `SUBMIT_ISSUES_URL`
  （默认 `https://github.com/lxp4/lxp4.github.io/issues/new`）写进弹窗的 `data-endpoint`，
  `app.js` 把字段拼成 `?title=…&body=…` 的预填链接，在新标签页打开，由投稿人自己按「Submit new issue」发布。
  没有服务端、没有第三方表单、没有外部 API；换收件箱只改这一处常量再重建。
- 标题 = 优惠名称（反馈模式下自动加 `【失效反馈】` 前缀，仓库 Issues 里一搜就能挑出失效反馈单）；
  正文 = 链接、地区（选填）、说明（选填）。弹窗底部一行小字说明「会打开公开 Issue，请勿填私人信息」。
- 必填：名称、链接（链接只要求非空，`http(s)://` 前缀与域名格式都不校验）；地区与亮点选填。
- 防刷：表单里有一个移出屏幕、不占布局、读屏与 Tab 都碰不到的蜜罐字段（`app.js` 读它的 `.value`，故意不用
  `website` / `email` 这类名字，免得密码管理器自动填上把真人误判成机器人）；同一份表单 5 秒内重复提交只开一次
  新标签页（`COOLDOWN_MS`，起点存在 `sessionStorage` 的 `pat_last_sent`，只有打开失败才清零）。
- 没有 `<form>`：弹窗内容用 `<div class="sd-form">` 承载，发送按钮（`type="button"`）与单行字段的 Enter
  在 `app.js` 里触发同一段提交逻辑。原因：安卓 Chrome 的 Autofill 启发式会忽略 `autocomplete="off"`，
  只要检测到 `<form>` 加带 `name` / `region` 这类关键词的输入框，就会在 Gboard 上方弹出钥匙 / 银行卡 / 地址填充条；
  因此输入框用中性 `id`（`sd-f1`～`sd-f4`）、不设 `name` 属性，并带 `autocomplete="nope"` + `data-lpignore` /
  `data-1p-ignore` / `data-bwignore` / `data-form-type="other"`。
- 三个单行字段（名称 / 链接 / 地区）是 `<textarea rows="1" wrap="off">` 而不是 `<input>`：真机实测那条 🔑💳📍 辅助栏
  只按控件类型判断，对 `<textarea>` 完全不弹。视觉由 `.sd-field-single` 压成 46px 单行，`app.js` 里 `keydown` 拦 Enter 发送、
  `beforeinput` 兜底拦换行、输入法组字中不发送、粘贴进来的换行折成空格。
- 兜底：禁用 JS / 不支持 `showModal()` 时，按钮本身就是那个 `issues/new` 页面，不会走进死路。
- 关闭：左上 `←`、ESC、点遮罩都可以；提交后同一张卡片就地换成紧凑回执（绿色对勾 +「已在 GitHub 打开提交页，
  确认发布即送达 ✨」+ 关闭 / 再投一条），此时表单与发送按钮隐藏。
- **投稿 / 反馈两个模式**：切到「反馈」时只换占位文案（名称→「失效的活动名称」、链接→「活动页或站内链接」、
  说明→「失效情况：页面 404 / 活动已结束 / 接口报错…」）、说明框 `aria-label` 与名称字数上限（80→74，给前缀留位置），
  已填内容不动；每次打开弹窗、提交成功后的「再投一条」、关闭弹窗都会回到默认「投稿」。
- 手机端位置自适应：平时垂直居中；输入法弹起时加 `.kb-open` 贴到可视区域顶部，
  位置与最大高度由 `visualViewport.offsetTop` / `.height` 写成的 CSS 变量 `--vv-top` / `--vv-max-h` 决定。

## 中英双语

- **切换**：右下角悬浮小胶囊（中文页显示 `EN`，英文页显示 `中文`），点一下整页跳到另一语言版本，保留当前 `#hash` 与 `?q=` 等筛选参数。
- **渲染方式**：两页各自只输出一种语言。文案仍以 `(中文, English)` 成对维护在 `scripts/i18n.py`，`build_site.py` 渲染 `/` 时取中文、渲染 `/en/` 时取英文，HTML 里不再有 `<span class="t-zh"> / <span class="t-en">` 双份节点。
- **老链接兼容**：`<head>` 最前面有一段极短脚本，`/?lang=en` 立即 `location.replace` 到 `/en/`（`/en/?lang=zh` 跳回 `/`），此前发到 X / Dev.to / Hashnode / Medium 的外链照旧直达。
- **SEO**：两页都带 `hreflang="zh-CN" / "en" / "x-default"`，`x-default` 指向中文首页；`og:image` 各用自己的封面（中文 `og-cover.png` / 英文 `og-cover-en.png`），并用 `og:locale:alternate` 互相声明另一种语言。
- **搜索**：每页只带自己语言的搜索索引（体积减半），中文页用中文关键词、英文页用英文关键词。
- **新增条目记得补翻译**：英文缺字段时页面会回退中文，但 `build_site.py` 会打印“缺少英文翻译”清单，请补齐 `data/deals_en.json`。

## 页面框架（2026-12-01 重构）

全站换成「纸张 + 墨色 + 朱砂」的编辑风目录，不再有右侧滑轨、热榜 tab 或三列圆角卡片：

- **顶栏**：深墨通栏，品牌 + 六个分区 + 归档 + 搜索 / 语言 / 投稿，手机收进抽屉。
- **刊头**：日期与在册数做眉标，衬线大标题，右侧「检索台」卡片（关键词 + 分区 chips + 排序 + 只看免费）。
  检索台只筛本页已渲染的条目，结果数写在 `role="status" aria-live="polite"` 里。
- **本期精选**：横向滚动的深色小卡（新收录 4 条 + 高价值 4 条），点一下跳到目录里对应行并展开。
- **目录**：吸顶的分区索引 + 七个编号分区；每区是两栏信息条目（编号 / 图标 / 标题 / 门槛 / 截止 / 价值 / 原文或官网 / 详情）。
  展开详情走 `<template>` 延迟挂载，`aria-expanded` / `aria-controls` 跟着按钮走，同一时间只开一条。
- **搜索弹层**：按需 fetch `/data/search-index.<lang>.json`，四组筛选（时间 / 分区 / 花费 / 核验）+ 排序，结果行用轻量链接。
- **详情 / 分类 / 合规页**：共用同一套 `<head>`、顶栏与页脚；详情页是一张要点卡 + 分节正文，分类页按子主题分节列条目。
- 类名统一 `pa-` 前缀；公共与首页样式在 `style.css`，其余在 `detail.css`，Cookie 抽屉在 `consent.css`，构建期各自压缩并逐条对账。

## 「直达」按钮指向哪

主按钮默认指向条目自己的 `url`（官方活动页）。
如果条目是从社区原帖抓的（NodeSeek、NodeLoc、linux.do、Reddit、美卡论坛、Doctor of Credit、官方博客公告等），在 `data/deals.json` 里给它加 `source_url`，按钮就改指原帖；也可以在 `source` 字段里直接写原帖链接，构建时会自动识别。
官方活动链接始终保留在展开详情里，不会丢（2026-11-23 起它是一个「点按复制」的按钮，不再跳转：
`button.url-copy` + `data-copy`，跳转仍由上面那颗主按钮负责；详情页顶部按钮下方也加了同样的一行）。

**网址怎么显示**：展示文字一律过 `display_url()`（`urllib.parse.unquote`）还原成中文原字。
像工银环球旅行 Plus 这种中文页面地址，数据里存的就是中文原网址，页面上不会再出现 `%E7%89%A1…` 这种编码长串；
`href`、JSON-LD 与剪贴板写进去的都是 `copy_url()` 出的纯 ASCII 编码形式，粘贴到任何地方都是干净链接。
（英文页的中文 CJK 体检对 `.url-copy` 里的网址文本放行：网址不是待翻译的文案。）

按钮文案跟着去向变：`source_url` 与 `url` 不同时写「原文 ↗ / Source ↗」；确实只有官方活动页可点（包括 `url` 本身就是第三方报道或论坛帖的情形）时写「官网 ↗ / Official ↗」，不再让官方页冒充原帖。构建结束会打印「原文 / 官网」各多少条。

## 推广 / 返佣链接（affiliate）

钱路由 `data/affiliates.json` + `scripts/affiliates.py` 统一控制，**默认全关**（顶层 `active: false`）：
构建产物与未接入时逐字一致，不会出现任何推广参数。

- **注册表**：每个项目一条，含 `id / name / domains / categories / network / commission / cookie_days /
payout / trust_level / apply_url / aff_url / coupon_code / disclosure_zh / disclosure_en / notes`，
  外加本站字段 `policy`（`secondary` 或 `link`）、`active`、`status`（`verified` / `paused` / `rejected`）、`priority`。
- **分区策略**：`bank` / `crypto` 走 `secondary`——主按钮永远是官方直链（不加任何参数），邀请链接与邀请码
  只出现在详情页的次级说明块；`esim` / `cloud` / `ai` / `software` 走 `link`——主按钮可用含佣链接。
- **启用条件**：总开关 `active: true` + 该项目 `active: true` + `status: "verified"` + 有真实 `aff_url`
  （secondary 项目至少要 `aff_url` 或 `coupon_code`）。缺一项就不挂；已归档条目与 `aff_ok: false` 的条目一律不挂。
- **渲染**：含佣主按钮与链接自动加 `rel="sponsored noopener noreferrer"`，卡片第二行、分类目录行与
  详情页徽标行显示「推广」小标，详情页按钮下多一行「不增加你的费用」披露；次级邀请块同样带 `sponsored` 与「推广」标。
- **披露页自动生成**：`/disclosure/` 与 `/en/disclosure/` 的第二段由 `disclosure_page_data()` 按注册表实时生成——
  总开关关闭时写明「站内零推广参数」并公开已核验但未启用的项目数；启用后逐条列出项目、分区、佣金口径、
  Cookie 天数、结算方式与挂链策略。不要手改这两页的项目清单。
- **校验**：`affiliates.validate()` 在每次构建时跑；id 重复、域名解析不了、已启用却缺链接、strategy 与分区
  不自洽，都会直接拒绝构建。
- **旧字段兜底**：`data/deals.json` 里的 `"affiliate": true` / `"aff_url"` 仍可用（手工单条挂链），同样过
  http(s) 白名单并加 `sponsored`；新接入一律走注册表。

## 详情页结论卡与历史最高

- **四行结论卡**：标题下方的 `<section class="pa-vd">`，用 `<dl>` 成对输出「能拿多少 / 谁能办 / 何时截止 /
  最后核验」。四行全部来自既有字段：价值取展示口径，门槛由 `kyc_level` + 身份 / 居住 / 入金拼短句，地区取
  `regions` 第一个分号前的地理范围（过长的收尾），截止取 `end`，核验取 `last_verified`。不新增判断、不估算。
- **历史最高**：数据里写 `"is_ath": true` 才会出「历史最高」标；有 `value_hist`
  （`[{"date": "2025-08", "value_num": 300}]`）时自动写成「历史最高 $300（2025-08）」，`ath_note` / `ath_note_en`
  可覆盖这句说明。**严禁无依据地标历史最高。**
- **同品牌在册最高**：构建时另算一种标注——同一品牌在站内有 ≥2 条在效条目、这条可预期价值最高且 ≥$100，
  详情页出「同品牌在册最高」标并注明「在本站收录的同品牌条目里额度最高」。它只陈述本站收录范围，
  不冒充品牌的历史最高。

## 场景专辑（collections）

- `/collections/` 索引 + 12 个专辑（`/collections/<slug>/`），中英各一套，共 24 页 + 2 个索引页。
- 文案（标题 / 导语 / description）在 `scripts/i18n.py` 的 `COLLECTIONS`；筛选规则在 `build_site.collection_match()`，
  **只靠 `deals.json` 既有字段**：

  | slug | 口径 |
  | --- | --- |
  | `free-zero` | 真正免费 + 免 KYC + 无入金 / 居住 / 手机 / 证件要求 |
  | `china-ok` | `kyc_level` 为 `cn_ok` 或 `cn_ok_extra` |
  | `high-value` | `value_expected ≥ 100` |
  | `closing-30d` | 30 天内截止，按截止日升序 |
  | `esim-free` | eSIM 分区 + 真正免费 / 免费试用 |
  | `cloud-always-free` | 云分区 + 真正免费 |
  | `ai-credits` | AI 分区 + 免费 / 试用 + 价值 > 0 |
  | `student` | 学生身份，或标题 / 正文含「学生 / 教育 / edu / student」 |
  | `no-card` | 真正免费 + 无入金要求 |
  | `crypto-signup` | 加密分区 + 价值 > 0 |
  | `bank-bonus` | 银行分区 + 需要充值 + 价值 ≥ 100 |
  | `new-week` | 最近 7 天入库，按入库时间倒序 |

- 专辑不内联在首页，首页只放 12 个入口 chips（含条数）与「全部专辑 / 对比表」两个链接；专辑页用分类页那套
  `pa-cat__*` 行卡，保证与全站同一套读屏语义。

## 分区横向对比（compare）

- `/compare/` 与 `/en/compare/`：六个分区各一张表，取该分区在效条目里可预期价值最高的 12 条。
- 表格是真 `<table>`：`<caption>`（读屏可读，视觉隐藏）+ `<thead>` + 每列 `<th scope="col">` + 每行首格
  `<th scope="row">`；列为「条目 / 价值 / 门槛（KYC / 身份）/ 地区 / 截止 / 直达」。
- 截止列写具体日期 + 剩余天数；地区列取 `regions` 的地理范围短句；直达列永远指向官方 `url`（不挂佣），
  用 `rel="noopener nofollow"`。
- 分类页标题行有「这个分区的对比表 →」直达对应锚点（`#cmp-<slug>`），锚点带 `scroll-margin-top`，不被吸顶导航盖住。

## 订阅源（RSS / JSON Feed）

- `feed.xml`（RSS 2.0，带 `atom:link rel=self`）与 `feed.json`（JSON Feed 1.1），中英各一份，取最新 50 条在效条目，
  按 `added_at` 倒序；条目字段只用数据里已有的事实：标题、链接、highlight（附价值）、分类、入库时间。
- 全站 `<head>` 用两个 `<link rel="alternate">`（`application/rss+xml` / `application/feed+json`）做自动发现，
  语言跟着页面走（英文页指向 `/en/feed.*`）；页脚「订阅」列有 RSS 与 JSON Feed 两个文字链接。
- 订阅源不进 sitemap；条目链接都是 `/d/<id>/` 详情页，带 canonical 与结构化数据。

## 站内链接与 sitemap（新增页面）

`scripts/common.py` 的 `_sitemap_groups()` 已把 `/collections/`、12 个专辑、`/compare/` 与中英成对写进分片，
`check_schema.py` 也会扫专辑页与对比页（要求 `CollectionPage` + `ItemList` + `BreadcrumbList`），
`check_en_pages()` 的英文 CJK 体检覆盖 `/en/collections/**` 与 `/en/compare/`。

## 第三方 / 风控小徽标（caution）

默认不显示，只有条目自己写了才出：

- `data/deals.json` 里加 `"caution_badge": "⚠️谨慎使用第三方机器人"`，英文版另给
  `"caution_badge_en": "⚠️Caution: Third-party bot"`（不给英文时退回中文，英文页的 CJK 扫描会拦住）；
- 卡片第二行（门槛标签后面）与详情页标题下的徽标行各显示一颗暖橙小胶囊，不占额外行高，
  没写这两个字段的条目渲染与以前完全一样；
- 适合第三方 Telegram 机器人、非官方渠道这类「先提醒一句再用」的条目；
- ⚠️ 后面不留空格，保持「⚠️谨慎使用第三方机器人」的紧凑写法。

## Cookie 同意与合规页

- 页脚「Cookie 设置 / Cookie Settings」打开全站共用的 `assets/js/consent.js` 抽屉（`position: fixed`，零 CLS）；
  选择存在 `localStorage["pat_consent_v1"]`（`necessary / analytics / ads / ts`），并暴露 `window.__patConsent`
  （`get / has / allows / set / open`）与 `pat:consent-changed` 事件。以后接 GA4 / AdSense 时按
  `__patConsent.allows("analytics")` / `allows("ads")` 加载即可。
- 目前全站零追踪脚本、零广告脚本，`scripts/build_site.py` 的 `CONSENT_REQUIRED = "0"`：首访不弹面板；
  真接了统计 / 广告后改成 `"1"`，未做过选择的 EU/EEA/UK/CH 访客（按浏览器时区粗略判断）首访才会自动弹出。
- 隐私政策（`/privacy/`、`/en/privacy/`）覆盖 GDPR 与 CCPA/CPRA 条款；事实口径跟实现一致，
  改实现时同步改 `scripts/i18n.py` 的 `LEGAL_PAGES` 与 `LEGAL_UPDATED`。

## 日常维护

```bash
python3 scripts/maintain_deals.py   # 先维护数据（去重 / 标记到期 / 归档，过期条目永久保留）
python3 scripts/build_site.py       # 再生成中英两个页面（会顺便把新域名图标下载成 assets/fav/*.webp）
```

新增一条优惠：往 `data/deals.json` 里追加一个对象（字段说明见现有条目），再往 `data/deals_en.json` 补同样的英文，两条命令跑一遍即可。
“最高 $2,000”这类抽奖或阶梯奖励，请同时填 `value_expected`（实际到手期望值），排行榜按它排序。

## 规则

- 只收录能在官方页面核实的优惠；不确定的字段写「待核实」，并放进风险提示。
- 参与门槛分五类：真正免费 / 免费试用 / 需要充值 / 需要交易量 / 需要邀请条件。
- 过期活动全部保留进归档，不再自动清理：历史条目是 SEO 长尾流量的落地页，也方便对照往年同期活动。
- 英文翻译保留所有优惠码、金额、百分比与限制条件，不做本地化改写（金额仍是原币种）。
  英文页不允许中日文残留：构建结束会扫一遍 `/en/` 与 `/en/d/**`（去掉注释 / script / svg / `data-*` 后的可见文字），
  命中就让构建失败；白名单只有两个——站名「nyl星图」（中英共用同一写法，专有名词）与语言切换徽标「中文」（`check_en_pages()` 的 `_EN_ALLOWED`）。品牌中文名仍留在 JSON-LD 的 `seller.name` 与搜索索引里，那是数据不是漏翻。
- 详情页底部内链固定「同类相邻 4 条 + 同地区 2 条」，按条目 id 轮转（`related_deals()`），让每个页面都有入链；
  首页 155 个「详情页 ↗」的可见文字保持一致，`aria-label` 带条目标题，读屏与搜索能分清指向哪一条。

## 归档列表页 / 分类目录页 / 替代优惠 / HowTo 结构化数据

- **归档列表页**（`/archive/`、`/en/archive/`，共 2 页）：首页归档区只内联最近 24 条，其余与「查看全部 N 条归档 →」
  都落到这里；列出**全部** `status == "expired"` 条目（按截止时间倒序，无截止日按收录时间），用首页那套可展开的
  `.card`（`app.min.js` 接管折叠与翻页：手机 5 张 / 桌面 8 张一页），点开看门槛 / 地区 / 步骤，展开区里的
  「详情页 ↗」通向 `/d/<id>/`。JSON-LD 为 `CollectionPage` + `BreadcrumbList` + `ItemList`，hreflang 中英互指，
  与首页归档区、分类页底部「查看归档」共同构成归档内链；`sitemap` 分片里成对写入两页。
- **分类目录页**（`/category/<slug>/`、`/en/category/<slug>/`，共 12 页）：分类标题、导语与独立 meta description
  收在 `scripts/i18n.py` 的 `CATEGORY_PAGE`（中英成对，中文 description ≥120 字）；列表只收当前活跃条目
  （`status != expired`），按可预期价值降序、同价值新收录在前，每条带图标、价值、门槛、截止、地区与直达详情页的内链；
  页底是其余 5 个分类的横向切换条。详情页面包屑、JSON-LD `BreadcrumbList` 与页底「查看全部优惠」都指向这里，
  `sitemap.xml` 索引下的分片也写入 12 个 URL（`<lastmod>` 取该分类最新核验日）。
- **已归档详情页的「替代优惠」**：仅 `status == "expired"` 时渲染（`alternative_deals()`），放在标题 / 状态提示之后、
  参与步骤之前，最多 3 条同分类活跃优惠 + 一个直达分类目录页的按钮，避免过期页把人直接送走。
- **HowTo JSON-LD**：有参与步骤（`steps` 非空）的详情页在 `Offer` 之外多输出一份 `HowTo`（`name` / `description` /
  `step[]` 为 `HowToStep`，每步带 `text`），整段 JSON 统一把 `</` 转义成 `<\/`，不会提前结束 `<script>`。
- **构建时体检**：`scripts/check_schema.py` 扫全部产物（首页、详情页、分类页、归档列表页），每段 `ld+json` 必须是合法 JSON，
  详情页必须有 `Offer` + `BreadcrumbList`、有步骤的还必须有字段完整的 `HowTo`，不通过就让构建失败（`check_jsonld()`）。
  单独体检：`python3 scripts/check_schema.py`（加 `--list` 顺便列出各页结构化数据类型）。
