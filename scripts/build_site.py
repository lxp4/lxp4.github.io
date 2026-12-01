#!/usr/bin/env python3
"""nyl星图 — 静态页面生成器。

读取 data/deals.json 与 data/meta.json，生成纯静态 index.html
（卡片全部是真实 HTML，方便搜索引擎抓取；筛选 / 手风琴 / 折叠由 app.js 增强）。

工程要点：
  · 时区统一北京时间（见 scripts/common.py）；
  · 分类区渲染完整 12 字段卡片，每个活动只出现一次（#deal-<id>）；首页每个分类只内联
    按 S 分排序的前 25 条（再加四个聚合分区用到的条目），其余由分类目录页承接；
  · 顶部热榜板（新收录 / 高价值榜 | 即将截止 / 抽奖）与各分区用精简跳转卡，
    点一下滚到分类区那张卡片并展开，这样 index.html 不重复三遍详情；
  · 所有图标抽成一份 <svg> sprite，卡片里只剩 <use href="#i-xxx">；
  · 搜索文本单独写成 /data/search-index.<lang>.json，首页只挂一个带内容哈希的地址，
    打开搜索弹窗时 app.js 才按需 fetch（首屏不再背这 70 KB）；
  · 单语渲染：`/` 只输出中文、`/en/` 只输出英文，不再内联 <span class="t-zh">/…t-en> 双份文案；
    文案仍以 (中文, English) 成对维护在 scripts/i18n.py，构建时按页面语言取一侧；
  · 图标在构建时下载成 assets/fav/<domain>.webp（48×48，透明通道），境内直连 GitHub Pages 即可显示。
"""
from __future__ import annotations

import csv
import hashlib
import html
import io
import json
import math
import re
import shutil
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from common import (  # noqa: E402
    ARCHIVE_DIR,
    ARCHIVE_DIR_EN,
    CAT_META,
    CATEGORY_DIR,
    CATEGORY_DIR_EN,
    CLOSING_SLOTS,
    CLOSING_WINDOW_DAYS,
    DATA,
    DEALS_DIR,
    DEALS_DIR_EN,
    EXPIRING_DAYS,
    FAV_DIR,
    FRESH_PER_CATEGORY,
    FRESH_SLOTS,
    META,
    OG_IMAGE,
    OG_IMAGE_EN,
    OUT,
    SITE_URL,
    TODAY_WINDOW_DAYS,
    TZ,
    added_date,
    archive_path,
    archive_url,
    cat_path,
    cat_url,
    collection_path,
    collection_url,
    collections_path,
    collections_url,
    compare_path,
    compare_url,
    compute_status,
    deal_path,
    deal_url,
    ensure_added_at,
    lastmod_of,
    now_local,
    parse_date,
    short_date,
    sitemap_shards,
    today_local,
    value_expected,
    write_sitemap,
)
from i18n import (  # noqa: E402
    CATEGORY_PAGE,
    CAT_FAQ,
    CAT_SECTIONS,
    COLLECTION_BY_SLUG,
    COLLECTIONS,
    ascii_punct,
    CAT_EN,
    COST_EN,
    LEGAL_LINKS,
    LEGAL_PAGES,
    LEGAL_UPDATED,
    U,
    load_en,
    short_date_en,
    upair,
)
import affiliates  # noqa: E402
from check_schema import check_jsonld, expected_howto  # noqa: E402
from eligibility import eligibility_entries, geo_ld  # noqa: E402

# 英文版页面：/en/index.html（纯英文 DOM），中文首页 /index.html（纯中文 DOM）。
# 两页各自独立，语言切换直接跳转；老外链 /?lang=en 由 <head> 里的极短脚本转到 /en/。
EN_OUT = ROOT / "en" / "index.html"

try:
    from PIL import Image
except ImportError:  # Pillow 缺失时图标退化为字母块，不阻塞构建
    Image = None  # type: ignore[assignment]

FAV_UA = "Mozilla/5.0 (compatible; YangMaoBot/1.0; +https://lxp4.github.io/)"
FAV_SIZE = 48
FAV_QUALITY = 82
FAV_METHOD = 6

# 图标抓取是构建里唯一一次出网：626 条里有 500 多个域名，串行抓一轮（每个域名最多
# 5 个候选地址、每个 8 秒超时）能把构建拖到两分钟以上。现在：
#   · 只抓本地还没有的域名，缓存命中直接跳过；
#   · 剩下的用线程池并发抓（默认 8 路），单个请求 4 秒超时；
#   · 整轮有一个总预算（30 秒），预算用完的请求立刻返回 None，后面的候选地址不再尝试；
#   · 抓不到的域名记进 reports/fav-missing.json，7 天内不再重试（reports/ 不进仓库，
#     所以 CI 上没有这个文件时照常重试一次），页面回退字母块。
PAGE_WORKERS = 8   # 详情页落盘的并发数（纯 I/O 等待，8 路足够跑满慢盘）
PAGE_CHUNK = 128   # 每段先串行渲染这么多页，再并发写（渲染依赖模块级 CUR_LANG，不能并发）
FAV_TIMEOUT = 4.0
FAV_WORKERS = 8
FAV_BUDGET_SECONDS = 30.0
FAV_RETRY_DAYS = 7
FAV_MISSING_LOG = ROOT / "reports" / "fav-missing.json"
_FAV_DEADLINE: float | None = None

# 不用站点图标的域名：它自己的 favicon 不是自己的 Logo。nodaroo.com 首页把
# <link rel="icon"> 指向 horizon.embernix.org（另一家主机商 Horizon Hosting），
# 各大 favicon 服务也镜像了这张图，装上就是把别人的牌子挂到我们卡片上。
FAV_SKIP = {"nodaroo.com"}

# Cookie 同意开关：目前全站零追踪 / 零广告脚本，首访不主动弹面板（只写进 <html
# data-consent-required="0">，用户点页脚「Cookie 设置」时才打开）。以后接入
# GA4 / AdSense 时把这里改成 "1"，consent.js 就会给未做过选择的欧洲首访者弹出面板，
# 已同意 / 已拒绝的访客不会再被重复打扰。
CONSENT_REQUIRED = "0"

# ------------------------------------------------ 站点身份（Google 站点名 / 图标）
# Google 每个 hostname（域或子域）只认一个站点名，而且不支持子目录级：/en/ 是子目录，
# 只能沿用根域的名字。所以两个首页共用同一个 WebSite 节点——@id 固定在根域 #website，
# name 用中文主名，alternateName 依次给出英文名与其他写法，让 Google 自己挑。
# /en/ 不再单独声明 "nyl星图" 版 WebSite（那会跟根域的站点名互相打架，
# Google 打架时直接退回平台名 GitHub）。改主名只需要动这三行。
SITE_WEB_ID = SITE_URL + "#website"
SITE_WEB_NAME = "nyl星图"
# 备用名：英文名在前；最后一条是 Google 站点名文档 troubleshooting 里建议的
# 「把子域名当备用名」兜底（必须全小写）。宁可显示 lxp4.github.io，
# 也比被回退成平台名 GitHub 好。
SITE_WEB_ALT = ["nyl星图 · 全球优惠情报", "lxp4.github.io"]

# ------------------------------------------------ 首页瘦身（2026-11-21 第七轮定稿）
# 分类区只内联按 S 分排序的前 N 条，其余全部交给分类目录页 /category/<slug>/ 承接；
# 四个聚合分区（新收录 / 高价值榜 / 即将截止 / 抽奖）用到的条目另外并入对应分类，
# 保证点跳转卡一定能滚到那张卡（#deal-<id> 必须存在）。
# 验收口径：首页 gzip ≤ 250KB、DOM ≤ 1.3 万、CLS = 0。
HOME_CAT_CARDS = 25
HOME_ARCHIVE_CARDS = 24

# 搜索索引里只收导语的头一小段：整段导语占 ~30K 字、gzip 多 +20KB，而常见关键词
# （开户 / 试用 / 邀请 等）几乎都出现在前 60 个字内；截到前 N 字后「开户」「试用」
# 这类词的命中条数与全文入库时一致，页尾体积却只多 ~7KB。
SEARCH_HIGHLIGHT_CHARS = 40

# 评分解释表：构建时落到 reports/score_explain.csv，只做内部回测用，
# 不进 sitemap、不被任何页面链接，也不进仓库（.gitignore + robots.txt 双保险）。
SCORE_REPORT = ROOT / "reports" / "score_explain.csv"

# ------------------------------------------------------- 两枚 3D 质感小徽标
# 按 Jun 的参考图手绘：都靠「多层实色 + 渐变」堆出立体感，14–16px 下要的还是
# 一块完整的色块轮廓，所以线条都取整、不留发丝细节。两枚的渐变统一放在页面里
# 唯一的 <defs> 容器（见 vector_defs()），symbol 里只引用 vs- / hg- 前缀的 id。
#
# 已核验：圆润厚实的浅天蓝盾面 + 右下方一块深蓝厚边（就是把盾面整条路径平移
# 1.35/0.95 垫在后面）+ 内凹浅描边槽 + 居中纯白对勾（自带蓝调投影与上缘高光）。
_SHIELD_PATH = (
    'M5.4 3.6Q12 1.95 18.6 3.6Q20 4.25 20 5.9L20 11.9C20 16.5 16.7 19.45 12.35 21.45'
    'Q12 21.6 11.65 21.45C7.3 19.45 4 16.5 4 11.9L4 5.9Q4 4.25 5.4 3.6Z'
)
_SHIELD_INNER = (
    f'<path d="{_SHIELD_PATH}" fill="url(#vs-side)" stroke="none" transform="translate(1.35 .95)"/>'
    f'<path d="{_SHIELD_PATH}" fill="url(#vs-face)" stroke="none"/>'
    '<path d="M5.95 5.5Q12 4.05 18.05 5.5Q18.75 5.85 18.75 6.85L18.75 11.85C18.75 15.6 16.05 18.15 12 20.2'
    'C7.95 18.15 5.25 15.6 5.25 11.85L5.25 6.85Q5.25 5.85 5.95 5.5Z"'
    ' fill="none" stroke="#AAC9FF" stroke-opacity=".6" stroke-width=".6"/>'
    '<path d="M6.55 6.55Q12 5.25 17.45 6.55Q18.05 6.85 18.05 7.65L18.05 11.8C18.05 15.05 15.5 17.35 12 19.2'
    'C8.5 17.35 5.95 15.05 5.95 11.8L5.95 7.65Q5.95 6.85 6.55 6.55Z"'
    ' fill="none" stroke="#2F5AD0" stroke-opacity=".16" stroke-width=".5"/>'
    '<path d="M7.55 12.95 10.25 15.65 16.1 9.1" stroke="#2B55C6" stroke-opacity=".32" stroke-width="3.5"'
    ' fill="none" transform="translate(.28 .72)"/>'
    '<path d="M7.55 12.95 10.25 15.65 16.1 9.1" stroke="#FFFFFF" stroke-width="2.6" fill="none"/>'
    '<path d="M7.55 12.95 10.1 15.4 15.95 8.9" stroke="#FFFFFF" stroke-opacity=".5" stroke-width=".95"'
    ' fill="none" transform="translate(-.3 -.32)"/>'
)

# 截止徽标：整体顺时针倾斜 12° 的暖橘木框沙漏——上下两块陶土橙圆角盘 + 两根立柱，
# 中间玻璃腔（淡蓝白、带白色高光弧），上腔未流完的沙 + 中间细沙流 + 下腔沙堆。
_HOURGLASS_INNER = (
    '<g transform="rotate(12 12 12)">'
    '<rect x="5.35" y="4.6" width="1.55" height="14.9" rx=".78" fill="url(#hg-wood-dark)" stroke="none"/>'
    '<rect x="17.1" y="4.6" width="1.6" height="14.9" rx=".8" fill="url(#hg-wood-dark)" stroke="none"/>'
    '<path d="M8.15 5.35 15.85 5.35 15.85 6.55C15.85 8.85 14.45 10.1 13.05 11.35L12.75 11.62 12.75 12.4'
    ' 13.05 12.65C14.45 13.9 15.85 15.15 15.85 17.45L15.85 18.65 8.15 18.65 8.15 17.45'
    'C8.15 15.15 9.55 13.9 10.95 12.65L11.25 12.4 11.25 11.62 10.95 11.35'
    'C9.55 10.1 8.15 8.85 8.15 6.55Z" fill="url(#hg-glass)" stroke="#FFFFFF" stroke-opacity=".9" stroke-width=".5"/>'
    '<path d="M11.55 11.3h.9v2.75h-.9Z" fill="url(#hg-sand)" stroke="none"/>'
    '<path d="M8.45 6.9 15.55 6.9C15.45 9 14.05 10.05 12.75 11.1 12.35 11.4 12.05 11.5 12 11.75'
    ' 11.95 11.5 11.65 11.4 11.25 11.1 9.95 10.05 8.55 9 8.45 6.9Z" fill="url(#hg-sand)" stroke="none"/>'
    '<path d="M8.35 18.55C8.45 16.35 9.85 14.85 12 14.85 14.15 14.85 15.55 16.35 15.65 18.55Z"'
    ' fill="url(#hg-sand)" stroke="none"/>'
    '<path d="M8.85 7.1C8.9 8.75 9.6 9.6 10.3 10.2" stroke="#FFFFFF" stroke-opacity=".95" stroke-width=".55"'
    ' stroke-linecap="round" fill="none"/>'
    '<path d="M8.75 18.1C8.85 16.9 9.45 16.1 10.15 15.7" stroke="#FFFFFF" stroke-opacity=".85"'
    ' stroke-width=".5" stroke-linecap="round" fill="none"/>'
    '<rect x="4.9" y="2.75" width="14.2" height="2.3" rx="1.15" fill="url(#hg-wood)" stroke="none"/>'
    '<rect x="4.9" y="18.95" width="14.2" height="2.3" rx="1.15" fill="url(#hg-wood)" stroke="none"/>'
    '<rect x="5.35" y="3.2" width="13.3" height=".62" rx=".31" fill="#FFD6B8" fill-opacity=".8" stroke="none"/>'
    '<rect x="5.35" y="19.35" width="13.3" height=".52" rx=".26" fill="#FFD6B8" fill-opacity=".4" stroke="none"/>'
    '</g>'
)

# 投稿弹窗右上角的发送徽标（viewBox 0 0 40 40）：
# 星紫 #5B4BE0 正圆 + 象牙白折角纸飞机，和新的主色一致。
SEND_BADGE_PATHS = (
    '<path d="M20,20m-20,0a20,20 0,1 1,40 0a20,20 0,1 1,-40 0" fill="#5B4BE0"/>'
    '<path d="M12.614,12.413C12.148,10.818 13.83,9.445 15.299,10.222L29.148,17.548C31.15,18.607 31.145,21.476'
    ' 29.139,22.527L15.294,29.779C13.823,30.549 12.148,29.173 12.618,27.58L14.252,22.047L14.298,21.923'
    'C14.425,21.644 14.681,21.441 14.988,21.386L21.437,20.222C21.518,20.208 21.543,20.18 21.554,20.166'
    'C21.572,20.142 21.592,20.098 21.592,20.038C21.592,19.978 21.573,19.934 21.555,19.91'
    'C21.544,19.896 21.518,19.866 21.437,19.851L14.986,18.677C14.635,18.612 14.351,18.356 14.251,18.014'
    'L12.614,12.413Z" fill="#FDFDFF"/>'
)

# 渐变定义：单独一份 0×0 的可见 svg（见 vector_defs 的 CSS 说明），
# 页面里只出现一次，symbol 复用同一个 id，220 张卡不会各带一份渐变。
VECTOR_GRADS = (
    '<linearGradient id="vs-face" x1=".18" y1="0" x2=".8" y2="1">'
    '<stop offset="0" stop-color="#8FBEFF"/><stop offset=".42" stop-color="#6399FF"/>'
    '<stop offset="1" stop-color="#4C7DF2"/></linearGradient>'
    '<linearGradient id="vs-side" x1=".05" y1=".05" x2=".6" y2="1">'
    '<stop offset="0" stop-color="#4E80F2"/><stop offset=".5" stop-color="#2E5BD6"/>'
    '<stop offset="1" stop-color="#1E45BC"/></linearGradient>'
    '<linearGradient id="hg-wood" x1="0" y1="0" x2=".35" y2="1">'
    '<stop offset="0" stop-color="#F9B181"/><stop offset=".42" stop-color="#EE8449"/>'
    '<stop offset="1" stop-color="#BF5528"/></linearGradient>'
    '<linearGradient id="hg-wood-dark" x1="0" y1="0" x2="1" y2=".25">'
    '<stop offset="0" stop-color="#F29459"/><stop offset=".5" stop-color="#D2662F"/>'
    '<stop offset="1" stop-color="#A2451D"/></linearGradient>'
    '<linearGradient id="hg-sand" x1=".2" y1="0" x2=".7" y2="1">'
    '<stop offset="0" stop-color="#FFE98C"/><stop offset=".45" stop-color="#FBC846"/>'
    '<stop offset="1" stop-color="#EFA01F"/></linearGradient>'
    '<linearGradient id="hg-glass" x1=".1" y1="0" x2=".9" y2="1">'
    '<stop offset="0" stop-color="#FFFFFF" stop-opacity=".98"/>'
    '<stop offset=".45" stop-color="#DFEBFB" stop-opacity=".92"/>'
    '<stop offset="1" stop-color="#C3D9F4" stop-opacity=".9"/></linearGradient>'
)

# ---------------------------------------------------------------- svg sprite
# (viewBox 边长, 内部图形, stroke-width)。所有图标统一 currentColor 描边，
# 有颜色的部位直接在图形上写 fill，跟以前逐处内联的效果一致。
_SYMBOLS: dict[str, tuple[int, str, float]] = {
    # 新收录：暖色火苗
    "today": (24, '<path d="M12 2.9c2.9 3.1 4.6 5.7 4.6 8.5a4.6 4.6 0 1 1-9.2 0c0-2.8 1.7-5.4 4.6-8.5Z" fill="#C9BEFF"/>'
                  '<path d="M12 9.4c1.3 1.5 2 2.7 2 4a2 2 0 1 1-4 0c0-1.3.7-2.5 2-4Z" fill="#E7E2FF"/>', 1.9),
    # 发现（滑轨唯一的热榜入口）：Google Trends 风格的四色上升折线箭头——
    # 蓝 #4285F4 上升段 → 红 #EA4335 下折段 → 黄 #FBBC05 上升段 → 绿 #34A853 实心箭头。
    # 三段折线各 3.6 的粗描边、圆头圆角，17px 下每段仍是清楚的色块；颜色全走
    # --tr-1 … --tr-4 四个变量，选中态（薄荷绿实心底）整枚切成纯白，对比拉满。
    "trends": (24, '<path d="M3.3 18.4 7.7 14.0" stroke="var(--tr-1,#4285F4)" stroke-width="3.6"/>'
                   '<path d="M7.7 14.0 11.0 17.3" stroke="var(--tr-2,#EA4335)" stroke-width="3.6"/>'
                   '<path d="M11.0 17.3 17.4 10.9" stroke="var(--tr-3,#FBBC05)" stroke-width="3.6"/>'
                   '<path d="M22.0 6.5 20.58 12.16 16.34 7.92Z" fill="var(--tr-4,#34A853)" stroke="none"/>',
             1.9),
    # 榜单：奖杯
    "rank": (24, '<path d="M7.6 3.5h8.8v4.9a4.4 4.4 0 0 1-8.8 0V3.5Z" fill="#FCD34D"/>'
                 '<path d="M7.6 5.1H5.1a2.6 2.6 0 0 0 2.6 4.6"/>'
                 '<path d="M16.4 5.1h2.5a2.6 2.6 0 0 1-2.6 4.6"/>'
                 '<path d="M12 12.8v2.4"/><path d="M9.2 15.2h5.6v3.3H9.2z" fill="#D6CEFF"/>'
                 '<path d="M7.8 18.5h8.4"/>', 1.9),
    # AI：AI 芯片（Jun 的原始 SVG，viewBox 512）：方芯 + 四则引脚 + 芯内「A」「I」。
    # 默认 #3292FF，滑轨该格选中（薄荷绿实心胶囊）时由 CSS 把 --ai-ic 换成纯白。
    "ai": (512, '<path d="M384,128L384,384L128,384L128,128L384,128ZM235.75,192L210.82,192L163.48,320L185.98,320'
                 'L194.91,294.98L251.58,294.98L260.32,320L284.17,320L235.75,192ZM324.09,192L301.69,192L301.69,320'
                 'L324.09,320L324.09,192ZM223.09,213.48L245.41,277.33L201.14,277.33L223.09,213.48ZM405.33,320L448,320'
                 'L448,362.67L405.33,362.67L405.33,320ZM149.33,405.33L192,405.33L192,448L149.33,448L149.33,405.33'
                 'ZM234.67,405.33L277.33,405.33L277.33,448L234.67,448L234.67,405.33ZM149.33,64L192,64L192,106.67'
                 'L149.33,106.67L149.33,64ZM320,405.33L362.67,405.33L362.67,448L320,448L320,405.33ZM234.67,64L277.33,64'
                 'L277.33,106.67L234.67,106.67L234.67,64ZM320,64L362.67,64L362.67,106.67L320,106.67L320,64'
                 'ZM405.33,234.67L448,234.67L448,277.33L405.33,277.33L405.33,234.67ZM64,320L106.67,320L106.67,362.67'
                 'L64,362.67L64,320ZM405.33,149.33L448,149.33L448,192L405.33,192L405.33,149.33ZM64,234.67L106.67,234.67'
                 'L106.67,277.33L64,277.33L64,234.67ZM64,149.33L106.67,149.33L106.67,192L64,192L64,149.33Z"'
                 ' fill="var(--ai-ic, #3292FF)" stroke="none"/>', 0),
    # 币：经典比特币徽标——亮橙正圆 + 微向右倾的纯白 ₿（选中态由 CSS 换成白圆绿 ₿）
    "crypto": (24, '<circle cx="12" cy="12" r="11" fill="var(--btc-bg, #F7931A)"/>'
                   '<g transform="rotate(14 12 12)" fill="var(--btc-fg, #FFFFFF)">'
                   '<rect x="9.15" y="4.4" width="2.2" height="15.2" rx="1.1"/>'
                   '<path d="M10.9 5.5h2.9a3.1 3.1 0 0 1 0 6.2h-2.9v-1.9h2.8a1.2 1.2 0 0 0 0-2.4h-2.8z"/>'
                   '<path d="M10.9 12.1h3.3a3.45 3.45 0 0 1 0 6.9h-3.3v-1.95h3.2a1.5 1.5 0 0 0 0-3h-3.2z"/>'
                   '<rect x="9.45" y="2.4" width="1.55" height="3.9" rx=".77"/>'
                   '<rect x="12.05" y="2.4" width="1.55" height="3.9" rx=".77"/>'
                   '<rect x="9.45" y="17.7" width="1.55" height="3.9" rx=".77"/>'
                   '<rect x="12.05" y="17.7" width="1.55" height="3.9" rx=".77"/>'
                   '</g>', 0),
    # 卡：银行卡（磁条 + 芯片）
    "bank": (24, '<rect x="2.4" y="5.4" width="19.2" height="13.2" rx="3.2" fill="#BBF7D0"/>'
                 '<path d="M2.4 9.2h19.2" stroke-width="2.4"/>'
                 '<rect x="4.9" y="12.2" width="4.1" height="3.3" rx="1" fill="#D8D1FF" stroke="none"/>'
                 '<path d="M11.4 14.4h6.4"/>', 1.9),
    # 云：云朵
    "cloud": (24, '<path d="M7.4 17.9h9.2a3.5 3.5 0 0 0 .4-7A5.3 5.3 0 0 0 7 10.3a3.8 3.8 0 0 0 .4 7.6Z" fill="#BFDBFE"/>', 1.9),
    # eSIM：SIM 卡（切角 + 信号弧）
    "esim": (24, '<path d="M7.4 3.4h5.9l4.1 4.1v12.1a1.9 1.9 0 0 1-1.9 1.9H7.4a1.9 1.9 0 0 1-1.9-1.9V5.3a1.9 1.9 0 0 1 1.9-1.9Z" fill="#D6CEFF"/>'
                '<rect x="8.3" y="11.3" width="6.2" height="5.5" rx="1.2" fill="#FDFDFF" stroke="none"/>'
                '<path d="M9.7 8.6a4.2 4.2 0 0 1 3.4 0"/>', 1.9),
    # 截止：闹钟
    "clock": (24, '<circle cx="12" cy="13.6" r="6.8" fill="#FECDD3"/>'
                  '<path d="M12 10.1v3.6l2.3 1.5"/>'
                  '<path d="M4.9 6.9 7 4.8M19.1 6.9 17 4.8"/>'
                  '<path d="M9 20.4l-1.1 1.2M15 20.4l1.1 1.2"/>', 1.9),
    # 软件：2×2 应用宫格
    "software": (24, '<rect x="3.6" y="3.6" width="7.2" height="7.2" rx="2.1" fill="#C4B5FD" stroke="none"/>'
                     '<rect x="13.2" y="3.6" width="7.2" height="7.2" rx="2.1" fill="#A5B4FC" stroke="none"/>'
                     '<rect x="3.6" y="13.2" width="7.2" height="7.2" rx="2.1" fill="#A5B4FC" stroke="none"/>'
                     '<rect x="13.2" y="13.2" width="7.2" height="7.2" rx="2.1" fill="#C4B5FD" stroke="none"/>', 1.9),
    # 抽奖：礼物盒
    "gift": (24, '<path d="M3.9 9.5h16.2v3.4H3.9z" fill="#D8D1FF"/>'
                '<path d="M5.3 12.9h13.4v7.2a1.7 1.7 0 0 1-1.7 1.7H7a1.7 1.7 0 0 1-1.7-1.7v-7.2Z" fill="#D6CEFF"/>'
                '<path d="M12 9.5v12.1"/>'
                '<path d="M12 9.2C10.6 5.9 9.3 4.9 7.9 4.9a2.05 2.05 0 0 0 0 4.1H12Zm0 0c1.4-3.3 2.7-4.3 4.1-4.3a2.05 2.05 0 0 1 0 4.1H12Z"/>', 1.9),
    # 归档：档案盒
    "archive": (24, '<rect x="3.2" y="4" width="17.6" height="4.2" rx="1.2"/><path d="M4.8 8.2v10a2 2 0 0 0 2 2h10.4a2 2 0 0 0 2-2v-10"/><path d="M9.4 12.4h5.2"/>', 1.7),
    # 火箭（回到顶部）
    "rocket": (24, '<path d="M12 2.7c3 2.3 4.6 5.7 4.6 9.3 0 2.1-.6 4-1.7 5.5H9.1c-1.1-1.5-1.7-3.4-1.7-5.5 0-3.6 1.6-7 4.6-9.3Z" fill="#D6CEFF"/>'
                   '<circle cx="12" cy="10.1" r="1.9" fill="#BFDBFE"/>'
                   '<path d="M9.1 17.1 6.5 19.8c.1-1.9.6-3.3 1.5-4.3"/>'
                   '<path d="M14.9 17.1l2.6 2.7c-.1-1.9-.6-3.3-1.5-4.3"/>'
                   '<path d="M12 20.9c-.9 0-1.6-.9-1.6-2.1h3.2c0 1.2-.7 2.1-1.6 2.1Z" fill="#D8D1FF"/>', 1.9),
    # 外链箭头
    "external": (12, '<path d="M3 9 9 3M4.5 3H9v4.5"/>', 1.6),
    # 复制网址：两页叠放的小纸片（「官方活动链接」那一行的点按复制提示）
    "copy": (12, '<rect x="2.4" y="2.4" width="5.4" height="5.4" rx="1.1"/>'
                 '<path d="M4.4 9.6h3.8c.8 0 1.4-.6 1.4-1.4V4.4"/>', 1.5),
    # 口径说明（ⓘ）：细圈 + 小写 i
    "info": (16, '<circle cx="8" cy="8" r="6.3"/><path d="M8 7.3v4.1"/><path d="M8 4.8v.1"/>', 1.35),
    # 展开箭头
    "chevron": (12, '<path d="m2.5 4.5 3.5 3.5 3.5-3.5"/>', 1.8),
    # 搜索
    "search": (16, '<circle cx="7" cy="7" r="4.4"/><path d="m10.4 10.4 3 3"/>', 1.6),
    # 风险提示
    "warn": (16, '<path d="M8 2.6 14.2 13H1.8L8 2.6Z"/><path d="M8 6.6v3.1M8 11.6v.1"/>', 1.4),
    "close": (16, '<path d="m3.2 3.2 9.6 9.6M12.8 3.2 3.2 12.8"/>', 1.7),
    "menu": (18, '<path d="M2.5 5h13M2.5 9h13M2.5 13h13"/>', 1.6),
    "check": (16, '<path d="m2.8 8.4 3.4 3.4 7-7.4"/>', 1.8),
    "arrow-up": (16, '<path d="M8 13.6V2.8M3.3 7.5 8 2.7l4.7 4.8"/>', 1.7),
    "arrow-right": (16, '<path d="M2.8 8h10.4M9 3.4 13.6 8 9 12.6"/>', 1.7),
    # 已核验：3D 蓝盾白勾（见文件上方 _SHIELD_INNER）
    "verified-shield": (24, _SHIELD_INNER, 1.9),
    # 截止：3D 倾斜沙漏（见文件上方 _HOURGLASS_INNER）
    "hourglass": (24, _HOURGLASS_INNER, 1.9),
    # 投稿：纸飞机 + 暖色尾迹
    "send": (24, '<path d="M21 3 10.4 13.6"/><path d="M21 3 14.6 21l-4.2-7.4L3 9.4 21 3Z"/>', 1.7),
}

# 详情页专用符号：只在某条详情页真的用到时才写进那份小 sprite，
# 首页与分类页的全量 sprite 不带它们（首页 gzip 一字节不涨）。
_DP_SYMBOLS: dict[str, tuple[int, str, float]] = {
    # 可用平台：iOS 咬一口的苹果 / Android 小机器人 / Web 浏览器窗口（详情页资格行 14px 内联，
    # 零额外请求；fills 直接写死品牌色，strokes 也写死，跟旁边小字一起读得清）
    "plat-ios": (24, '<path d="M16.15 12.55c-.02-2.06 1.68-3.05 1.76-3.1-.96-1.4-2.45-1.6-2.98-1.62-1.27-.13-2.48.75-3.12.75-.64 0-1.64-.73-2.7-.71-1.39.02-2.67.81-3.38 2.05-1.44 2.5-.37 6.2 1.04 8.23.69.99 1.51 2.1 2.58 2.06 1.03-.04 1.42-.67 2.67-.67s1.6.67 2.7.65c1.11-.02 1.82-1.01 2.5-2 .79-1.14 1.11-2.24 1.13-2.3-.02-.01-2.17-.83-2.2-3.34Z" fill="#27272A" stroke="none"/>'
                     '<path d="M14.15 6.1c.55-.68.93-1.62.83-2.56-.8.03-1.77.53-2.35 1.2-.51.59-.96 1.55-.84 2.46.9.07 1.81-.45 2.36-1.1Z" fill="#27272A" stroke="none"/>', 0),
    "plat-android": (24, '<path d="M3 18.3a9 9 0 0 1 18 0Z" fill="#34A853" stroke="none"/>'
                         '<path d="M7.2 12 4.8 8.3M16.8 12 19.2 8.3" stroke="#34A853" stroke-width="2.3"/>'
                         '<circle cx="9.1" cy="14.6" r="1.35" fill="#FFFFFF" stroke="none"/>'
                         '<circle cx="14.9" cy="14.6" r="1.35" fill="#FFFFFF" stroke="none"/>', 1.9),
    "plat-web": (24, '<rect x="2.7" y="4.5" width="18.6" height="15" rx="3" stroke="#3B7DD8"/>'
                     '<path d="M3 9.2h18" stroke="#3B7DD8"/>'
                     '<circle cx="6" cy="6.85" r="1.3" fill="#3B7DD8" stroke="none"/>'
                     '<circle cx="9.3" cy="6.85" r="1.3" fill="#3B7DD8" stroke="none"/>', 1.9),
}

# 投稿：纯原生 <dialog> 弹窗 → app.js 把内容拼成一条 GitHub Issue 预填链接，在新标签页打开。
# 收件箱就是本仓库（lxp4/lxp4.github.io）的 Issues，不经过任何第三方服务，也不留任何外部 API。
# 换收件地址只改这一处再重建；app.js 从弹窗的 data-endpoint 读地址。
SUBMIT_ISSUES_URL = "https://github.com/lxp4/lxp4.github.io/issues/new"

# OG / Twitter 分享封面（og-cover*.png）的缓存版本参数。
# Telegram、X、WhatsApp 等平台会把抓过的封面长缓存，换图后不加新参数就不会重抓；
# 每次重制 og-cover.png / og-cover-en.png 时，把这里改成当天日期（YYYYMMDD）。
OG_IMAGE_VER = "20261130b"


def sprite_svg(keys: tuple[str, ...] | None = None) -> str:
    """整页共用的一份图标 sprite：<symbol> 定义一次，各处 <use> 引用。

    keys 只为详情页准备：那 440 个独立页每种图标只用得到几个，
    只带需要的 symbol 能把每页体积压到一半。
    """
    parts = [
        '<svg class="sprite" style="display:none" aria-hidden="true" focusable="false">',
    ]
    items = (
        list(_SYMBOLS.items())
        if keys is None
        else [(k, _SYMBOLS.get(k) or _DP_SYMBOLS[k]) for k in dict.fromkeys(keys) if k in _SYMBOLS or k in _DP_SYMBOLS]
    )
    for key, (size, inner, sw) in items:
        parts.append(
            f'<symbol id="i-{key}" viewBox="0 0 {size} {size}" fill="none" stroke="currentColor" '
            f'stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round">{inner}</symbol>'
        )
    parts.append("</svg>")
    return "".join(parts)


def icon(key: str, cls: str = "") -> str:
    return f'<svg class="i{" " + cls if cls else ""}" aria-hidden="true"><use href="#i-{key}"/></svg>'


def icon3d(key: str, cls: str = "") -> str:
    """3D 小徽标（蓝盾 / 沙漏）：行内排在文字前面，尺寸由 .ic3d 与各处的 class 决定。

    外层 svg 不写 viewBox / focusable：symbol 自带 viewBox，只留 class + aria-hidden，
    每处引用压到 80 字节上下（一张列表 200+ 处，省下来的都是 HTML 体积）。
    """
    return f'<svg class="ic3d{" " + cls if cls else ""}" aria-hidden="true"><use href="#i-{key}"/></svg>'


# iOS 苹果 / Android 小机器人的图形本身够认，徽标只留图标：可见文字去掉，
# 悬停靠 <title> 出「iOS」「Android」小提示，读屏靠 role="img" + aria-label。
# 网页端（浏览器窗口图标）仍配「网页端 / Web」文字，图标不如前两个有共识。
_PLAT_ICON_ONLY = {"ios": "iOS", "android": "Android"}


def plat_badges(items: list[tuple[str, str]]) -> str:
    """可用平台：紧挨成一排的小徽标（只给 bank / esim 详情页的资格行）。

    图标走同一份 sprite 的 #i-plat-*，14×14、currentColor 以外的颜色写在 symbol 里。
    iOS / Android 只出图标（title 提示 + aria-label），网页端仍出图标 + 文字。
    """
    parts = []
    for key, text in items:
        if key in _PLAT_ICON_ONLY:
            label = _PLAT_ICON_ONLY[key]
            parts.append(
                f'<span class="dp-plat is-icon" title="{label}">'
                f'<svg class="dp-plat-i" role="img" aria-label="{label}">'
                f'<use href="#i-plat-{key}"/></svg></span>'
            )
        else:
            parts.append(
                f'<span class="dp-plat"><svg class="dp-plat-i" aria-hidden="true">'
                f'<use href="#i-plat-{key}"/></svg>{e(text)}</span>'
            )
    return "".join(parts)


def vector_defs() -> str:
    """3D 蓝盾 / 3D 沙漏用到的渐变，全页只写一次。

    必须是一个「0×0 但可见」的 svg：放进 display:none 的精灵里，Chrome/Android 会让
    symbol 内的 url(#id) 失效（跟页头精灵那个坑同源）。所以用 position:absolute 压成
    0×0，既不占位也不影响 CLS。
    """
    return (
        '<svg class="vdefs" aria-hidden="true" focusable="false">'
        f"<defs>{VECTOR_GRADS}</defs></svg>"
    )


def send_badge(cls: str = "") -> str:
    """投稿弹窗发送键的星紫圆徽标（viewBox 0 0 40 40）。"""
    return (
        f'<svg class="{cls}" viewBox="0 0 40 40" aria-hidden="true" focusable="false">{SEND_BADGE_PATHS}</svg>'
    )


# Telegram 纸飞机（圆底 + 折角）徽标：投稿弹窗顶栏与首屏行内的小徽标共用一份，
# 保证两处的图形完全一致；颜色走 currentColor，尺寸由各自的 class 决定。
def telegram_svg(cls: str = "") -> str:
    return (
        f'<svg class="{cls}" viewBox="0 0 24 24" aria-hidden="true">'
        '<path d="M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20Zm4.62 7.06-1.53 7.2c-.11.51-.42.63-.85.39'
        'l-2.34-1.73-1.13 1.09c-.13.13-.24.24-.48.24l.17-2.4 4.38-3.95c.19-.17-.04-.27-.29-.1'
        'l-5.41 3.41-2.33-.73c-.5-.16-.51-.5.11-.74l9.11-3.51c.42-.15.79.1.65.83Z" fill="currentColor"/>'
        '</svg>'
    )


def calendar_badge(num: int, tone: str = "amber") -> str:
    """迷你日历小标：日历框里直接印数字（参考 Jun 的日历 App 图标）。

    15×16 的内联 SVG，不引额外请求；只能画在页面上，不走 <use>。
    tone="amber"（默认七天窗口）或 "mint"（这批用到了三十天窗口补足）。
    """
    ink, head = ("#4232BF", "#5B4BE0") if tone == "amber" else ("#0B6255", "#14A38F")
    return (
        '<svg class="cal" viewBox="0 0 15 16" aria-hidden="true" focusable="false">'
        f'<rect x="1.1" y="2.6" width="12.8" height="12.4" rx="2.6" fill="#FDFDFF" '
        f'stroke="{ink}" stroke-width="1.2"/>'
        f'<path d="M1.1 5.2a2.6 2.6 0 0 1 2.6-2.6h7.6a2.6 2.6 0 0 1 2.6 2.6v1.1H1.1z" fill="{head}"/>'
        f'<rect x="4.1" y="1" width="1.5" height="2.9" rx=".75" fill="{ink}"/>'
        f'<rect x="9.4" y="1" width="1.5" height="2.9" rx=".75" fill="{ink}"/>'
        f'<text x="7.5" y="13.8" text-anchor="middle" font-family="Menlo, Consolas, monospace" '
        f'font-size="7" font-weight="700" fill="{ink}">{num}</text></svg>'
    )


# 中文页面的关键词（英文页不放 keywords：那边受众按 offer / freebies 这类词搜，
# 中文词组只对中文搜索结果有意义）。按页面类型分层：首页核心词、6 个分类页各自的类目词、
# 详情页跟随所属分类；一律英文逗号分隔、逗号后不留空格。「福利羊毛」每页都带。
KW_HOME = (
    "免费资源,全球优惠,免费福利,福利羊毛,AI额度,免费VPS,免费eSIM,海外银行开户奖励"
)
KW_BY_CAT = {
    "ai": "免费AI Token,免费AI额度,免费AI工具,学生免费AI,AI Credits,福利羊毛",
    "crypto": "Crypto空投,加密交易所福利,空投任务,交易返佣,积分计划,福利羊毛",
    "bank": "海外银行开户奖励,跨境汇款优惠,虚拟卡返现,U卡返现,邀请奖励,福利羊毛",
    "cloud": "免费VPS,免费云服务器,永久免费主机,云服务器体验金,黑五主机折扣,福利羊毛",
    "esim": "免费eSIM,免费境外流量,eSIM试用,旅行上网卡,eSIM首单优惠,福利羊毛",
    "software": "免费软件,免费域名,学生免费计划,开发者礼包,订阅折扣,福利羊毛",
    "archive": "已结束活动,历史优惠查档,往期羊毛,已结束返现,过期活动,福利羊毛",
}
KW_LEGAL = "福利羊毛,全球优惠,免费资源,nyl星图"


def kw_meta(kind: str, is_en: bool) -> str:
    """按页面类型给中文页写 <meta name="keywords">；英文页一律不写。"""
    if is_en:
        return ""
    words = KW_HOME if kind == "home" else KW_BY_CAT.get(kind, KW_LEGAL)
    return f'<meta name="keywords" content="{words}">'

# 右侧滑轨：新收录 / 高价值榜 / 即将截止 三块板同在页面顶部的一个聚合看板里，
# 合成一个「发现」锚点指向 .hot-board 顶部（#hot），放在原来「新收录」的位置。
NAV = [
    ("hot", "nav_hot", "trends"),
    ("ai", "nav_ai", "ai"),
    ("crypto", "nav_crypto", "crypto"),
    ("bank", "nav_bank", "bank"),
    ("cloud", "nav_cloud", "cloud"),
    ("esim", "nav_esim", "esim"),
    ("software", "nav_software", "software"),
    ("archive", "nav_archive", "archive"),
]

COST_CLASS = {
    "真正免费": "cost-free",
    "免费试用": "cost-trial",
    "需要充值": "cost-deposit",
    "需要交易量": "cost-volume",
    "需要邀请条件": "cost-invite",
}


ZH_DESC = (
    "nyl星图是一本人工核验的全球优惠目录：AI 额度、加密奖励、开户与汇款优惠、主机与云资源、"
    "eSIM 流量、软件订阅，六类分区。每条都写清价值、门槛、区服与截止日，并直达官方页面。"
)
EN_TITLE = "nyl星图 · A field guide to global perks, credits and bonuses"
EN_DESC = (
    "nyl星图 is a hand-checked field guide to global offers: AI credits, crypto rewards, bank and transfer bonuses, "
    "hosting and cloud, eSIM data and software. Value, requirements, region and deadline on every line, straight to the official page."
)
EN_OG_DESC = (
    "Six sections of hand-checked global offers — AI credits, crypto rewards, bank bonuses, hosting, eSIM and software. "
    "Value, requirements and deadline at a glance."
)

# 老外链兼容：页面上只有一种语言，语言由 URL 决定。之前发到 X / Dev.to / Hashnode / Medium
# 的 `/?lang=en` 链接会在 <head> 最前面立刻跳到 /en/（反之 /en/?lang=zh 跳回 /），
# 保留 #hash 与 ?q= 等其他参数；脚本失败时页面照常按自己的语言渲染。
LANG_BOOT = (
    "<script>!function(){try{var p=new URLSearchParams(location.search),l=p.get('lang'),to='';"
    "if(/^\\/en(\\/|$)/.test(location.pathname)){if(l==='zh')to='/';}"
    "else if(l==='en'){to='/en/';}"
    "if(to){p.delete('lang');var q=p.toString();"
    "location.replace(to+(q?'?'+q:'')+location.hash);}}catch(e){}}();</script>"
)


_ASSET_VER_CACHE: dict[tuple[str, int, int], str] = {}


def asset_ver(rel: str) -> str:
    """给静态资源带上内容哈希，避免 GitHub Pages CDN 缓存旧样式。

    1252 个详情页每个都要问一次 CSS / JS 的版本号，原来每次都把整份文件读一遍
    （实测占构建时间的 12 秒上下）。同一进程里文件没变就没必要重算：按
    (路径, mtime_ns, 大小) 记一个缓存即可，构建中途改了文件也会自动失效。
    """
    path = ROOT / rel
    try:
        st = path.stat()
    except OSError:
        return "1"
    key = (rel, st.st_mtime_ns, st.st_size)
    hit = _ASSET_VER_CACHE.get(key)
    if hit is None:
        hit = hashlib.sha1(path.read_bytes()).hexdigest()[:8]
        _ASSET_VER_CACHE[key] = hit
    return hit


# ------------------------------------------- 静态资源压缩 + 样式按页拆文件
# PageSpeed Insights（移动端，2026-11-28）给了三条静态资源警告：
#   · Minify CSS 16 KiB / Minify JS 9 KiB —— 源码里大量给人看的注释与缩进，浏览器要照单全收；
#   · Reduce unused CSS 27 KiB —— 详情页 / 分类页 / 合规页才用得到的 .dp-* / .cat-* /
#     .legal-* 规则，首页一条也用不上，却要下载、要参与样式计算。
# 源码（style.css / app.js）照旧保持可读可改，压缩与拆分全在构建期做：
#   assets/css/style.css   → assets/css/style.min.css    （全站公共 + 首页）
#                          → assets/css/detail.min.css   （只有 .dp-* / .cat-* / .legal-*
#                                                        规则，详情 / 分类 / 合规页才引用）
#   assets/js/app.js       → assets/js/app.min.js
# 拆分的判据不是硬编码的规则清单，而是「选择器全部落在详情/分类/合规命名空间里」——
# 以后新加的 .dp-* / .cat-* / .legal-* 规则会自动跟着走，不用再维护一份表。
CSS_SRC = ROOT / "assets" / "css" / "style.css"
CSS_MIN = ROOT / "assets" / "css" / "style.min.css"
CSS_DETAIL_SRC = ROOT / "assets" / "css" / "detail.css"
CSS_DETAIL = ROOT / "assets" / "css" / "detail.min.css"
CSS_CONSENT_SRC = ROOT / "assets" / "css" / "consent.css"
CSS_CONSENT = ROOT / "assets" / "css" / "consent.min.css"
JS_SRC = ROOT / "assets" / "js" / "app.js"
JS_MIN = ROOT / "assets" / "js" / "app.min.js"
# 只有详情页 / 分类页 / 合规页才会出现的类名命名空间
DETAIL_NS = re.compile(r"\.dp(?![\w-])|\.dp-[\w-]+|\.cat-[\w-]+|\.legal-[\w-]+")
# Cookie 同意抽屉：只有 CONSENT_REQUIRED = "1"（接了 GA4 / AdSense）才会渲染出来，
# 现在是 "0"，所以单独一份、按需引用 —— 首页不必为它背 5 KB。
CONSENT_NS = re.compile(r"\.consent(?![\w-])|\.consent-[\w-]+")


def _css_scan(text: str):
    """把一份 CSS 扫成顶层条目：('comment'|'at-stmt'|'at-block'|'rule', start, end,
    prelude, body_start, body_end)。字符串与嵌套括号都按字面跳过，不会被花括号骗到。"""
    items = []
    i, n = 0, len(text)
    while i < n:
        if text[i] in " \t\r\n":
            i += 1
            continue
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            items.append({"kind": "comment", "start": i, "end": j})
            i = j
            continue
        j = i
        while j < n and text[j] not in "{;":
            c = text[j]
            if c in "\"'":
                j += 1
                while j < n and text[j] != c:
                    j += 2 if text[j] == "\\" else 1
                j += 1
                continue
            j += 1
        if j >= n:
            break
        prelude = text[i:j].strip()
        if text[j] == ";":
            items.append({"kind": "at-stmt", "start": i, "end": j + 1, "prelude": prelude})
            i = j + 1
            continue
        k, depth = j, 0
        while k < n:
            c = text[k]
            if c in "\"'":
                k += 1
                while k < n and text[k] != c:
                    k += 2 if text[k] == "\\" else 1
                k += 1
                continue
            if c == "/" and text.startswith("/*", k):
                e2 = text.find("*/", k + 2)
                k = n if e2 < 0 else e2 + 2
                continue
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    break
            k += 1
        items.append({"kind": "at-block" if prelude.startswith("@") else "rule",
                      "start": i, "end": k + 1, "prelude": prelude,
                      "body_start": j + 1, "body_end": k})
        i = k + 1
    return items


def _css_split_sel(prelude: str) -> list[str]:
    """按逗号切选择器（括号里的逗号不切：:is(a, b)、[title=\"a,b\"]）。"""
    out, cur, depth = [], "", 0
    for c in prelude:
        if c in "([":
            depth += 1
        elif c in ")]":
            depth -= 1
        if c == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
        else:
            cur += c
    if cur.strip():
        out.append(cur.strip())
    return out


def _css_minify(text: str) -> str:
    """保守压缩：只删注释与多余空白，不动任何声明、简写、单位、自定义属性。
    calc() 里 + - 两侧的空格、字符串内部、url() 一律原样 —— 压完还要跟源码逐条
    对账（见 _css_audit），少一条规则、多一条规则都会让构建停手。"""
    out: list[str] = []
    i, n = 0, len(text)
    # 空白只在这两种位置整段删掉：紧贴 { } ; , : ( 之前 / 紧贴 { } ; , : 之后。
    # 注意 ")" 只在「之前」的集合里 —— .module:not(.a) .b 的那个空格是后代选择器，删了选择器就变味。
    no_space_before = set("{};,:)")
    no_space_after = set("{};,:(")
    while i < n:
        c = text[i]
        if c == "/" and text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        if c in "\"'":
            j = i + 1
            while j < n and text[j] != c:
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
            continue
        if c in " \t\r\n":
            prev = out[-1][-1] if out else ""
            if prev and prev not in no_space_after:
                out.append(" ")
            i += 1
            continue
        if c in no_space_before:
            while out and out[-1] == " ":
                out.pop()
            if c == ";":
                # 右键前的那一个分号省掉（中间隔着空白也算，所以压缩是幂等的）
                k = i + 1
                while k < n and text[k] in " \t\r\n":
                    k += 1
                if k < n and text[k] == "}":
                    i += 1
                    continue
            out.append(c)
            i += 1
            continue
        out.append(c)
        i += 1
    return "".join(out).strip()


def _css_partition(text: str) -> tuple[str, str]:
    """把 CSS 按命名空间分成 (公共, 详情/分类/合规) 两份源码，各自保留原有先后顺序。
    @media / @supports 里逐条拆开，拆完仍包回同样的条件块；@keyframes / @property /
    @font-face 这类声明块一律留在公共文件（体积小，且被谁引用不好静态判断）。
    判据：一条规则的所有选择器都落在 .dp / .dp-* / .cat-* / .legal-* 命名空间里 →
    它只可能在详情页 / 分类目录页 / 合规页生效。这条判据已用无头浏览器逐页比对过
    （首页 617 条、详情 192 条、分类 122 条、合规 92 条命中，零例外）。"""
    pub: list[tuple[int, str]] = []
    det: list[tuple[int, str]] = []
    con: list[tuple[int, str]] = []
    seq = [0]

    def take(n: int = 1) -> int:
        seq[0] += n
        return seq[0]

    def bucket(prelude: str) -> str:
        sels = _css_split_sel(prelude)
        if not sels:
            return "pub"
        if all(CONSENT_NS.search(s) for s in sels):
            return "consent"
        if all(DETAIL_NS.search(s) for s in sels):
            return "detail"
        return "pub"

    def walk(source: str) -> dict[str, list[str]]:
        """把一段源码按桶分好（保持原有先后顺序）。"""
        mine: dict[str, list[str]] = {"pub": [], "detail": [], "consent": []}
        for it in _css_scan(source):
            kind = it["kind"]
            if kind == "comment":
                continue
            if kind in ("at-stmt", "rule"):
                chunk = source[it["start"]:it["end"]]
                mine[bucket(it["prelude"]) if kind == "rule" else "pub"].append(chunk)
                continue
            prelude = it["prelude"].strip()
            inner = source[it["body_start"]:it["body_end"]]
            if prelude.startswith(("@media", "@supports")):
                sub = walk(inner)
                for name in ("pub", "detail", "consent"):
                    if sub[name]:
                        mine[name].append(prelude + "{" + "".join(sub[name]) + "}")
                continue
            mine["pub"].append(source[it["start"]:it["end"]])
        return mine

    # 逐条扫一遍源文件，按原始顺序落进三个桶（顶层条目逐个入桶，保证顺序）
    for it in _css_scan(text):
        kind = it["kind"]
        if kind == "comment":
            continue
        if kind in ("at-stmt", "rule"):
            chunk = text[it["start"]:it["end"]]
            name = bucket(it["prelude"]) if kind == "rule" else "pub"
            {"pub": pub, "detail": det, "consent": con}[name].append((take(), chunk))
            continue
        prelude = it["prelude"].strip()
        inner = text[it["body_start"]:it["body_end"]]
        if prelude.startswith(("@media", "@supports")):
            sub = walk(inner)
            for name, sink in (("pub", pub), ("detail", det), ("consent", con)):
                if sub[name]:
                    sink.append((take(), prelude + "{" + "".join(sub[name]) + "}"))
            continue
        pub.append((take(), text[it["start"]:it["end"]]))

    pub.sort(key=lambda x: x[0])
    det.sort(key=lambda x: x[0])
    con.sort(key=lambda x: x[0])
    return ("\n".join(x[1] for x in pub),
            "\n".join(x[1] for x in det),
            "\n".join(x[1] for x in con))


def _css_audit(src: str, outputs: dict[str, str]) -> list[str]:
    """压完逐条对账：源码里每一条规则的「选择器 + 声明体」都必须原样出现在某份产物里，
    产物里也不能多出源码没有的东西（声明体的比较用同一套压缩规则归一）。"""
    def sig(text: str) -> set:
        got = set()
        for it in _css_scan(text):
            if it["kind"] == "rule":
                got.add((tuple(_css_split_sel(it["prelude"])),
                         _css_minify(text[it["body_start"]:it["body_end"]]).rstrip(";")))
            elif it["kind"] == "at-block":
                prelude = it["prelude"].strip()
                body = text[it["body_start"]:it["body_end"]]
                if prelude.startswith(("@media", "@supports")):
                    for sub in sig(body):
                        got.add(sub)
                else:
                    got.add(((prelude,), _css_minify(body).rstrip(";")))
        return got

    src_sig = sig(src)
    out_sig: set = set()
    for text in outputs.values():
        out_sig |= sig(text)
    missing = src_sig - out_sig
    extra = out_sig - src_sig
    errs = []
    if missing:
        errs.append(f"压缩/拆分后丢了 {len(missing)} 条规则，第一条：{sorted(missing)[0][0][:1]}")
    if extra:
        errs.append(f"产物里多出 {len(extra)} 条源码没有的规则：{sorted(extra)[0][0][:1]}")
    return errs


def consent_css_link() -> str:
    """Cookie 同意抽屉的样式：只有 data-consent-required="1" 时才跟着页面走。
    consent.js 认的就是 <html data-consent-required>，两边同一个开关，不会出现
    「抽屉弹出来了但没有样式」的错配。"""
    if CONSENT_REQUIRED != "1":
        return ""
    return ('<link rel="stylesheet" href="/assets/css/consent.min.css'
            f'?v={asset_ver("assets/css/consent.min.css")}">')


def _js_tidy(src: str) -> str:
    """没有 rjsmin 时的保底压缩：去掉整行注释、行首缩进与空行。

    刻意只做「不可能改变语义」的那几件事——整行 // 注释、独占一行的 /* … */ 块注释、
    行首缩进、行尾空白、连续空行。**不动行内 // 注释、不合并行**：app.js 里有正则字面量
    与模板字符串，逐字符判断「这里的 / 是正则还是除号」一旦判错就会把代码改坏，
    而合并行会碰上自动分号插入（ASI）。压完约省三成，比原样输出小得多，也绝不冒险。
    """
    out: list[str] = []
    in_block = False
    for line in src.split("\n"):
        stripped = line.strip()
        if in_block:
            if "*/" in stripped:
                in_block = False
            continue
        if not stripped:
            continue
        if stripped.startswith("//"):
            continue
        if stripped.startswith("/*"):
            if "*/" not in stripped:
                in_block = True
            continue
        out.append(stripped)
    return "\n".join(out) + "\n"


def _js_minify(src: str) -> tuple[str, str]:
    """压 JS：优先 rjsmin（PyPI，纯 Python），并用 quickjs 真编译一遍确认语法零错误；
    两个都没装就原样输出（页面照常工作，只是不省字节）。返回 (代码, 说明)。"""
    note = "原样输出"
    out = src
    try:
        import rjsmin
        out = rjsmin.jsmin(src)
        note = f"rjsmin {len(src)}→{len(out)} B"
    except Exception as exc:                                    # pragma: no cover
        out = _js_tidy(src)
        note = f"rjsmin 不可用（{exc}）→ 保底压缩 {len(src)}→{len(out)} B"
    try:
        import quickjs
        # 只解析、不执行：外面再包一层函数，函数体照常编译，但一行都不会跑
        # （app.js 是 IIFE，直接 eval 会因为没有 DOM 而报错，那不算语法问题）。
        quickjs.Context().eval("void function(){" + out + "}")
    except ImportError:                                         # pragma: no cover
        note += " · 未做语法校验（quickjs 不可用）"
    except Exception as exc:                                    # pragma: no cover
        if out != src:
            raise SystemExit(f"压缩后的 app.min.js 语法错误，已停止构建：{exc}")
        note += f" · 语法校验问题：{exc}"
    else:
        note += " · 语法校验通过"
    return out, note


def build_assets() -> None:
    """构建期压出 style.min.css / detail.min.css / consent.min.css 与 app.min.js。

    三份样式各写各的源文件：公共与首页在 style.css，详情/分类/归档/合规在 detail.css，
    Cookie 抽屉在 consent.css。每份压完都按规则逐条对账（_css_audit），少一条就停手。
    """
    pairs = (
        ("style", CSS_SRC, CSS_MIN),
        ("detail", CSS_DETAIL_SRC, CSS_DETAIL),
        ("consent", CSS_CONSENT_SRC, CSS_CONSENT),
    )
    sizes = []
    for name, source, target in pairs:
        raw = source.read_text(encoding="utf-8")
        out = _css_minify(raw)
        errs = _css_audit(raw, {name: out})
        if errs:
            print(f"{source.name} 压缩对账未通过，已停止构建：", file=sys.stderr)
            for line in errs:
                print("  · " + line, file=sys.stderr)
            raise SystemExit(1)
        target.write_text(out, encoding="utf-8")
        sizes.append(f"{source.name} {len(raw.encode()) / 1024:.1f} KB → {target.name} "
                     f"{len(out.encode()) / 1024:.1f} KB")
    js_out, js_note = _js_minify(JS_SRC.read_text(encoding="utf-8"))
    JS_MIN.write_text(js_out, encoding="utf-8")
    print("  样式：" + " · ".join(sizes))
    print(f"  脚本：app.js {len(JS_SRC.read_bytes()) / 1024:.1f} KB → "
          f"app.min.js {len(js_out.encode()) / 1024:.1f} KB（{js_note}）")

def e(value: object) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def safe_url(value: object) -> str:
    """只放行 http:// 与 https://。

    href 里的 `javascript:` / `data:` / `vbscript:` 在 HTML 转义后依然可执行，
    所以外链（url / source_url / source 里抓到的原帖）在渲染前统一过一遍协议白名单。
    不通过就返回空串，调用处渲染成不可点的文本。
    """
    s = ("" if value is None else str(value)).strip()
    if not s:
        return ""
    low = s.lower()
    if low.startswith("https://") or low.startswith("http://"):
        return s
    return ""


def display_url(value: object) -> str:
    """页面「给人看」的网址：把 %E7%89%A1... 这类百分号编码还原成中文原字。

    工行那类中文路径存下来就是 388 个字符的编码串，直接印在页面上没法看、也没法
    抄给别人。展示文本一律过这里；href / JSON-LD / 剪贴板仍用原始地址（见 copy_url）。
    """
    s = ("" if value is None else str(value)).strip()
    if not s:
        return ""
    try:
        return urllib.parse.unquote(s)
    except Exception:
        return s


def copy_url(value: object) -> str:
    """写进剪贴板的地址：只把非 ASCII 字符按 UTF-8 百分号编码。

    中文原网址直接复制出去，粘到微信 / Telegram / 邮件里常常不会被识别成链接；
    统一成纯 ASCII 的编码形式，href 与粘贴两处都能直接用。safe 里留着 % 是为了
    不把数据里本来就编码好的地址二次编码。
    """
    s = ("" if value is None else str(value)).strip()
    if not s:
        return ""
    return urllib.parse.quote(s, safe=":/?#[]@!$&'()*+,;=%")


# 当前正在渲染的页面语言。main() 里每个页面渲染前设置一次，`bi()` / `ui()` 据此只取一侧文案，
# 页面里不再同时存在中英两份 DOM。
CUR_LANG = "zh"


def set_lang(lang: str) -> None:
    global CUR_LANG
    CUR_LANG = "en" if lang == "en" else "zh"


def bi(zh: str, en: str, cls: str = "") -> str:
    """单语片段：只输出当前页面语言的一份文案（zh / en 都已转义）。

    文案仍在调用处成对书写，方便一处维护两种语言；构建时按页面语言取一侧，
    不再生成 <span class="t-zh"> + <span class="t-en"> 的双份 DOM（体积与节点数减半）。
    cls 参数保留给旧调用点，单语输出下已无需要。
    """
    return en if CUR_LANG == "en" else zh


def ui(key: str, **fmt) -> str:
    """界面文案的单语片段；带占位符的 key 用 fmt 填。"""
    zh, en = U[key]
    if fmt:
        return bi(zh.format(**fmt), en.format(**fmt))
    return bi(zh, en)


def al(zh: str, en: str) -> str:
    """无障碍标签：构建时按当前语言直接写成 aria-label，不用再在 DOM 上挂 data-al-zh/-en 让 JS 回填。"""
    return f'aria-label="{e(en if CUR_LANG == "en" else zh)}"'


def tt(zh: str, en: str) -> str:
    """原生 title 提示：纯图形徽标（没有可见文字）鼠标悬停时用同一句文案补一句说明。"""
    return f'title="{e(en if CUR_LANG == "en" else zh)}"'


def deadline_html(deal: dict, today) -> str:
    """条目行的截止提示：只留一行短句，快到期换成朱砂色。"""
    end = parse_date(deal.get("end", ""))
    if not end:
        return f'<span class="pa-due">{e(ui("ongoing"))}</span>'
    left = (end - today).days
    if left < 0:
        text = bi(short_date(deal["end"]) + " 结束", "Ended " + short_date_en(end))
        return f'<span class="pa-due">{e(text)}</span>'
    if left == 0:
        text, hot = ui("ends_today"), " is-hot"
    elif left == 1:
        text, hot = ui("ends_tomorrow"), " is-hot"
    elif left <= 30:
        text = bi(f"剩 {left} 天 · {short_date(deal['end'])}",
                  f"{left} days left · {short_date_en(end)}")
        hot = " is-hot"
    else:
        text = bi(short_date(deal["end"]) + " 截止", "Ends " + short_date_en(end))
        hot = ""
    return f'<span class="pa-due{hot}">{e(text)}</span>'


def added_day(deal: dict, today) -> str:
    """卡片上展示的收录日期（YYYY-MM-DD）。

    数据里理论上一定有 added，但外部脚本 / 手工追加可能只写了 added_at，
    渲染层再兜一层，保证不会出现空的「收录 · 」。
    """
    return str(deal.get("added") or deal.get("added_at") or today.isoformat())[:10]


def short_deadline(deal: dict, today) -> tuple[str, str]:
    """跳转卡第二行用的极短截止提示（(中文, English)）。"""
    end = parse_date(deal.get("end", ""))
    if not end:
        return U["ongoing"]
    left = (end - today).days
    if left < 0:
        return (U["ended_word"][0], U["ended_word"][1])
    if left == 0:
        return U["ends_today"]
    if left == 1:
        return U["ends_tomorrow"]
    if left <= 30:
        return (f"剩 {left} 天", f"{left}d left")
    return (short_date(deal["end"]), short_date_en(end))


# ---------------------------------------------------------------- 价值展示
# 只看「上限」会把 Coinbase 的 $2,000 排到第一，所以排序与展示都优先用
# value_expected（可预期到手金额）。单位统一折成 ≈$ 后再附原币，方便横向对比。
_USD_RATE = {
    "$": 1.0,
    "USDT": 1.0,
    "USD": 1.0,
    "£": 1.27,
    "€": 1.08,
    "¥": 0.14,
    "HKD": 0.128,
    "₹": 0.0119,
}
_MONEY_RE = re.compile(r"(USDT|USD|HKD|[$€£¥₹])\s*([\d,]+(?:\.\d+)?)")
_MONEY_SUFFIX_RE = re.compile(r"([\d,]+(?:\.\d+)?)\s*(USDT|USD|HKD)")


def _paren_estimate(raw: str) -> tuple[float | None, str]:
    """把「（≈$42）」里的折算值抽出来，并把那段数字从原文里去掉。"""
    m = re.search(r"[（(]([^）()]*?[≈约]\s*(?:US)?\$\s*[\d,]+(?:\.\d+)?[^）()]*)[）)]", raw)
    if not m:
        return None, raw
    inner = m.group(1)
    found = re.search(r"[≈约]\s*(?:US)?\$\s*([\d,]+(?:\.\d+)?)", inner)
    if not found:
        return None, raw
    est = float(found.group(1).replace(",", ""))
    rest = re.sub(r"[,，\s]*[≈约]\s*(?:US)?\$\s*[\d,]+(?:\.\d+)?", "", inner).strip(" ，,、")
    if rest:
        lp, rp = ("(", ")") if CUR_LANG == "en" else ("（", "）")
        new = raw[: m.start()] + lp + rest + rp + raw[m.end():]
    else:
        new = raw[: m.start()] + raw[m.end():]
    return est, new.strip()


def value_display(deal: dict) -> str:
    """统一成「≈$25 · 最高 $2,000」这种可比格式。"""
    return value_text((deal.get("value") or "").strip(), deal)


def value_text(raw: str, deal: dict) -> str:
    """对任意语言的 value 原文做同一套折算：
    括号里的折算值提前、非美元金额补 ≈$ 对照、上限型补期望值。"""
    exp = value_expected(deal)

    est, rest = _paren_estimate(raw)
    if est is not None:
        return f"≈${est:,.0f} · {rest}" if rest else f"≈${est:,.0f}"

    if is_high_cap(deal):
        return f"≈${exp:,.0f} · {raw}" if raw else f"≈${exp:,.0f}"

    m = _MONEY_RE.search(raw) or None
    cur = num = None
    if m:
        cur, num = m.group(1), m.group(2)
    else:
        m2 = _MONEY_SUFFIX_RE.search(raw)
        if m2:
            num, cur = m2.group(1), m2.group(2)
    if cur and num:
        if cur in ("$", "USD", "USDT"):
            return raw  # 本来就是美元，不用再折一次
        usd = float(num.replace(",", "")) * _USD_RATE.get(cur, 1.0)
        return f"≈${usd:,.0f} · {raw}"

    if exp <= 0:
        return raw
    return f"≈${exp:,.0f} · {raw}" if raw else f"≈${exp:,.0f}"


def value_pair(deal: dict, en: dict) -> tuple[str, str]:
    """卡面价值徽标：中文取 value，英文取 value_en（缺字段时退回原文）。"""
    raw_en = (en.get("value") or "").strip() or (deal.get("value") or "").strip()
    return value_text((deal.get("value") or "").strip(), deal), value_text(raw_en, deal)


# ------------------------------------------------------- 收起态价值胶囊
# 折叠卡右上角只放「一眼就知道值多少钱」：≈$ 折算值，或核心金额 + 极短单位。
# 括号里的补充说明、第二段条件全部留给展开态那个完整的「实际价值」气泡，
# 胶囊不再靠 text-overflow: ellipsis 截断成「$500 GLM-5.3 月用…」。
_EST_PREFIX_RE = re.compile(r"^[≈约]\s*\$\s*(\d[\d,]*(?:\.\d+)?)")
_BADGE_MONEY_RE = re.compile(
    r"(?:US|HK|A|C|NZ)?\$\s*\d[\d,]*(?:\.\d+)?"
    r"|[£€¥₹₩]\s*\d[\d,]*(?:\.\d+)?"
    r"|\d[\d,]*(?:\.\d+)?\s*(?:USDT|USD|HKD|AUD|CAD|EUR|GBP)"
    r"|(?:CNY|RMB|JPY|KRW|SGD|CHF|TWD|THB)\s*\d[\d,]*(?:\.\d+)?"
)
# 紧跟在金额后面的型号 / 规格记号（GLM-5.3、GPT-5、H100、v2）：带着它才说得清
# 这笔额度是给哪个模型的，「$500/mo」去掉它就成了通用额度。
_MODEL_AFTER_RE = re.compile(
    r"\s*(?:of|on|for)?\s*([A-Za-z][A-Za-z0-9.\-]*)"
)
# 期间词：判定「/月」「/年」这类单位，以及它是挂在哪个金额上
_VAL_PERIOD_RE = re.compile(
    r"(月用量|年用量|每月|每年|每日|每周|每晚|/月|/年|/mo\b|/yr\b|monthly|per month|a month|per year|a year)",
    re.I,
)
_VAL_PAREN_RE = re.compile(r"[（(][^（）()]*[）)]")
# 句末逗号只认「全角，」和「后面跟空格的半角 ,」——“100,000”里的千位逗号不能当分句
_VAL_CLAUSE_RE = re.compile(r"\s*(?:[；;，]|,(?=\s)).*$")
_VAL_EDGE_RE = re.compile(r"^[\s/／·→+、]+|[\s/／·→+、]+$")
# 句子切分：中英文句末标点后切开（保留标点），给详情页描述拼句子用
_SENT_SPLIT_RE = re.compile(r"(?<=[。！？；!?;])\s*|(?<=[.])\s+")


# 英文徽标的长度预算：手机端卡片胶囊内容宽约 109px（.value 的 max-width:46% +
# 10px 等宽字体），实测 18 个字符以内完整显示，19 个字符起会被省略号截断
# （Hark 复查点名 8 条：19–23 字符）。中文页的 17 个视觉单位是老口径，保持不变。
_EN_BADGE_BUDGET = 18

# 英文长徽标的等价短写：只在超预算时才用，改完仍是完整的说法
_EN_BADGE_SHORT = (
    (r"^Free for a limited time$", "Free (limited)"),
    (r"^Unlimited for (\d+) hours?$", r"\1h unlimited"),
    (r"\bsandbox minutes\b", "sandbox min"),
    (r"\bwon Naver Pay$", "won"),
    (r"\btokens a night$", "tokens/night"),
    (r"^(\d+) fractional shares$", r"\1 free shares"),
    (r"^(\d+) hours of (.+)$", r"\1h \2"),
)


def _val_width(s: str) -> int:
    """视觉宽度：中文/全角算 2、半角算 1，用来估算胶囊放不放得下。"""
    return sum(2 if unicodedata.east_asian_width(c) in "WFA" else 1 for c in s)


def value_badge(text: str, lang: str = "zh") -> str:
    """折叠卡胶囊文案：能短就短，但不留半截话。

    1. 「≈$130 · £100 返现」这类已折算的，只留 ≈$130——横向可比的那个数；
    2. 先剥掉括号补充、分句补充，短得了就原样用；
    3. 还是太长，就退到「核心金额（+ 极短单位）」，绝不输出截断的残句。
    """
    t = " ".join((text or "").split())
    if not t:
        return ""
    est = _EST_PREFIX_RE.match(t)
    if est:
        return f"≈${est.group(1)}"

    t = _tight_value(_VAL_PAREN_RE.sub("", t), lang)
    t = _VAL_CLAUSE_RE.sub("", t)
    # 英文胶囊里的期限尾巴（「Free API calls until Nov 30」）对「值多少」没有信息量，
    # 日期本身在卡片的截止行里已经有了：先去掉，能省下十来个字符。
    if lang == "en":
        t = re.sub(r"\s+(?:until|through|till|valid until|expires?)\s+.*$", "", t, flags=re.I)
    t = _VAL_EDGE_RE.sub("", " ".join(t.split()))
    # 英文的「a month / a year」尾巴收成 /mo、/yr（中文那头由下面的「每月→/月」管）
    t = re.sub(r"\s+(?:a|per)\s+month$", "/mo", t, flags=re.I)
    t = re.sub(r"\s+(?:a|per)\s+year$", "/yr", t, flags=re.I)
    t = re.sub(r"\s+(?:a|per)\s+day$", "/day", t, flags=re.I)
    t = re.sub(r"\s+(?:a|per)\s+week$", "/wk", t, flags=re.I)
    if lang == "en":
        for pat, rep in _EN_BADGE_SHORT:
            t = re.sub(pat, rep, t, flags=re.I)
    # 手机端胶囊内容宽约 109px：中文 17 个视觉单位 / 英文 18 个字符以内不截断；
    # 中文结尾是 /月、/年 这类单位后缀时再多给 3 个视觉单位的余量
    budget = 17 if lang == "zh" else _EN_BADGE_BUDGET
    if _val_width(t) <= budget + (
        3 if lang == "zh" and re.search(r"/(?:mo|yr|day|wk|月|年|日|周|晚)$", t) else 0
    ):
        return t

    amounts = list(_BADGE_MONEY_RE.finditer(t))
    if amounts:
        def _cash(match: re.Match) -> str:
            return re.sub(r"((?:US|HK|A|C|NZ)?\$|[£€¥₹₩])\s+", r"\1", match.group(0))

        core = _cash(amounts[0])
        period = _VAL_PERIOD_RE.search(t)
        if period:
            # 期间词只属于离它最近的那个金额。原文「$40 兑换码 + 每月 $10」里 /月 是 $10 的，
            # 一律套到第一个金额上就会变成「$40/月」——金额与期间张冠李戴。
            near = [a for a in amounts if a.end() <= period.start()]
            far = [a for a in amounts if a.start() >= period.end()]
            cands = [(period.start() - near[-1].end(), near[-1])] if near else []
            cands += [(far[0].start() - period.end(), far[0])] if far else []
            owner = min(cands, key=lambda c: c[0])[1] if cands else amounts[0]
            word = period.group(1).lower()
            if "month" in word or word in ("月用量", "每月", "/月", "/mo"):
                unit = "/mo" if lang == "en" else "/月"
            elif "year" in word or word in ("年用量", "每年", "/年", "/yr"):
                unit = "/yr" if lang == "en" else "/年"
            else:
                unit = ""   # 每日 / 每周 / 每晚没有短单位，就只留金额
            if owner is not amounts[0]:
                # 一次性部分 + 持续的每月部分，两段都留着：$40 + $10/月
                return f"{core} + {_cash(owner)}{unit}"
            model = _MODEL_AFTER_RE.match(t[owner.end():])
            # 只收带数字的型号记号（GLM-5.3 / GPT-5 / H100）；「monthly」「Go」这类词不算
            if model and re.search(r"\d", model.group(1)):
                core = f"{core} {model.group(1)}"
            return f"{core}{unit}"
        return core
    # 没有金额（免费 / 流量 / 名额类）：先把开头的时间状语收成后缀
    # （「每月 100,000 次请求」→「100,000 次请求/月」），再从分隔符或介词前收住
    suffix = ""
    for pre, suf in (("每月", "/月"), ("每年", "/年"), ("每日", "/日"), ("每周", "/周"), ("每晚", "/晚")):
        if t.startswith(pre):
            t, suffix = t[len(pre):].strip(), suf
            break
    # 英文的 /mo、/night 结尾先摘下来，避免下面按「/」分段时把单位切成半截
    if lang == "en":
        m_period = re.search(r"/(mo|yr|day|wk|night)$", t)
        if m_period:
            suffix = "/" + m_period.group(1)
            t = t[: m_period.start()].strip()
    # 先在符号处分段（「4GB global + 4GB APAC」→「4GB global」），
    # 再在介词前收住（「… plus 15 GB」→ 前半句）；短句宁可整句留着，不把话说半截
    for _ in range(2):
        sym = re.split(r"\s*[/／+·]\s*", t)
        if len(sym) > 1 and sym[0].strip():
            t = sym[0].strip()
            continue
        if _val_width(t + suffix) > (budget if lang == "en" else 23):
            cut = re.split(
                r"\s+\b(?:for|on|with|plus|from|after|that|when|and|of|at|to)\b\s*", t
            )[0].strip()
            if cut and cut != t:
                t = cut
                continue
        break
    # 英文还超预算：千分位收成 K（100,000 requests → 100K requests）
    if lang == "en" and _val_width(t + suffix) > budget:
        t = re.sub(r"(\d{1,3}),000\b", r"\1K", t)
    # 加了单位仍放不下：宁可留着完整短语，也不要半截单位
    if lang == "en" and _val_width(t + suffix) > budget:
        return _VAL_EDGE_RE.sub("", t)
    # 找不到语义断点就整句留着：宁可胶囊略宽，也不输出「Unlimited for 24」这种半截话
    return _VAL_EDGE_RE.sub("", t) + suffix


def title_parts(raw_title: str) -> tuple[str, str]:
    """拆出标题前的 [地区] 标签与正文。"""
    m = re.match(r"^\[([^\]]{1,24})\]\s*(.*)$", raw_title)
    return (m.group(1), m.group(2)) if m else ("", raw_title)


def strip_region_bracket(value: str) -> str:
    """卡片第三行的地区说明去掉 [美区] 这类前缀——标题前的胶囊已经有了。"""
    return re.sub(r"^\s*\[[^\]]{1,24}\]\s*", "", (value or "").strip())


def is_high_cap(deal: dict) -> bool:
    """上限远高于可预期到手金额：抽奖 / 随机 / 阶梯类。"""
    exp = deal.get("value_expected")
    vn = float(deal.get("value_num") or 0)
    return isinstance(exp, (int, float)) and vn > 0 and float(exp) < vn * 0.9


# ------------------------------------------------------------------ favicons
def fav_name(domain: str) -> str:
    return re.sub(r"[^a-z0-9.-]+", "_", (domain or "").lower()).strip("._") or "site"


def _download(url: str, timeout: float = FAV_TIMEOUT) -> bytes | None:
    # 总预算用完就立刻放弃，剩下几个候选地址不再各等一个超时
    if _FAV_DEADLINE is not None:
        left = _FAV_DEADLINE - time.monotonic()
        if left <= 0.2:
            return None
        timeout = min(timeout, left)
    req = urllib.request.Request(url, headers={"User-Agent": FAV_UA, "Accept": "image/*,*/*;q=0.8"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read(2_000_000)
        return data or None
    except Exception:
        return None


def _save_icon(raw: bytes, dest: Path) -> bool:
    """把任意格式（png / ico / svg 转出的位图）统一成 48×48 WebP（保留透明通道）。"""
    if Image is None or not raw:
        return False
    try:
        icon = Image.open(io.BytesIO(raw))
        icon.load()
    except Exception:
        return False
    if icon.width < 8 or icon.height < 8:
        return False
    icon = icon.convert("RGBA")
    side = max(icon.size)
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    canvas.paste(icon, ((side - icon.width) // 2, (side - icon.height) // 2), icon)
    resample = Image.LANCZOS if side >= FAV_SIZE else Image.BICUBIC
    canvas.resize((FAV_SIZE, FAV_SIZE), resample).save(
        dest, "WEBP", quality=FAV_QUALITY, method=FAV_METHOD
    )
    return True


def _same_site(host: str, domain: str) -> bool:
    """图标地址是否还属于这个域名（含子域、www、同一注册域）。

    有站点把首页的 <link rel="icon"> 指向别家域名（Nodaroo 的 favicon 就指向
    horizon.embernix.org，那是另一家主机商的 Logo），照搬会把别人的牌子挂到我们
    卡片上，所以跨站图标一律不用，退回字母块。
    """
    host = (host or "").lower().split(":")[0]
    domain = (domain or "").lower().split(":")[0]
    if not host or not domain:
        return False
    if host == domain or host.endswith("." + domain) or domain.endswith("." + host):
        return True
    return host.split(".")[-2:] == domain.split(".")[-2:]


def _icon_from_homepage(domain: str) -> bytes | None:
    """兜底：读首页 <link rel="...icon..."> 指到的图标（有些站点不在 /favicon.ico）。"""
    for base in (f"https://{domain}/", f"https://www.{domain}/"):
        page = _download(base)
        if not page:
            continue
        text = page.decode("utf-8", "ignore")
        for tag in re.findall(r"<link[^>]+>", text, re.I):
            if not re.search(r"rel=[\"'][^\"']*icon[^\"']*[\"']", tag, re.I):
                continue
            href = re.search(r"href=[\"']([^\"']+)[\"']", tag, re.I)
            if not href:
                continue
            url = urllib.parse.urljoin(base, href.group(1))
            if not _same_site(urllib.parse.urlsplit(url).netloc, domain):
                continue
            raw = _download(url)
            if raw:
                return raw
    return None


def ensure_favicon(domain: str) -> bool:
    """把域名图标缓存成 assets/fav/<domain>.webp；有缓存就直接复用。"""
    if not domain:
        return False
    if domain in FAV_SKIP:
        # 站点自己的 favicon 指向别家的 Logo（见 FAV_SKIP），宁可回退字母块
        return False
    FAV_DIR.mkdir(parents=True, exist_ok=True)
    dest = FAV_DIR / f"{fav_name(domain)}.webp"
    if dest.exists() and dest.stat().st_size > 100:
        return True
    if Image is None:
        return False

    candidates = [
        f"https://www.google.com/s2/favicons?domain={domain}&sz=64",
        f"https://icons.duckduckgo.com/ip3/{domain}.ico",
        f"https://{domain}/favicon.ico",
    ]
    if not domain.startswith("www."):
        # 有些站点裸域不解析（例如 www.antbank.mo），补一轮 www 变体
        candidates += [
            f"https://www.google.com/s2/favicons?domain=www.{domain}&sz=64",
            f"https://www.{domain}/favicon.ico",
        ]
    for url in candidates:
        if _save_icon(_download(url) or b"", dest):
            return True

    raw = _icon_from_homepage(domain)
    return _save_icon(raw or b"", dest)


def _fav_cached(domain: str) -> bool:
    dest = FAV_DIR / f"{fav_name(domain)}.webp"
    return dest.exists() and dest.stat().st_size > 100


def _load_fav_misses() -> dict[str, str]:
    try:
        raw = json.loads(FAV_MISSING_LOG.read_text(encoding="utf-8"))
        return {str(k): str(v) for k, v in raw.items()} if isinstance(raw, dict) else {}
    except Exception:
        return {}


def _save_fav_misses(misses: dict[str, str]) -> None:
    try:
        FAV_MISSING_LOG.parent.mkdir(parents=True, exist_ok=True)
        FAV_MISSING_LOG.write_text(
            json.dumps(misses, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    except Exception:
        pass  # 只是加速缓存，写不进去不影响构建


def warm_favicons(deals: list[dict]) -> list[str]:
    """补齐 assets/fav/ 里还缺的域名图标，返回仍然缺的域名清单。

    并发 + 总预算 + 失败短期不再重试：串行抓 91 个域名能把构建拖到两分钟以上，
    改为线程池后同样的网络条件下通常 5 秒内结束（本地全命中时几乎不耗时）。
    """
    global _FAV_DEADLINE
    domains: list[str] = []
    seen: set[str] = set()
    for deal in deals:
        domain = (deal.get("domain") or "").strip()
        if not domain or domain in seen:
            continue
        seen.add(domain)
        domains.append(domain)

    misses = _load_fav_misses()
    today = today_local()
    pending: list[str] = []
    skipped = 0
    for domain in domains:
        if domain in FAV_SKIP or _fav_cached(domain):
            continue
        last = misses.get(domain)
        if last:
            try:
                if (today - parse_date(last)).days < FAV_RETRY_DAYS:  # type: ignore[operator]
                    skipped += 1
                    continue
            except Exception:
                pass
        pending.append(domain)

    if not pending:
        if skipped:
            print(f"  图标：{len(domains)} 个域名全部就绪（{skipped} 个此前抓取失败、仍在 {FAV_RETRY_DAYS} 天冷却期）")
        return [d for d in domains if not FAV_SKIP and not _fav_cached(d)]

    started = time.monotonic()
    _FAV_DEADLINE = started + FAV_BUDGET_SECONDS
    failed: list[str] = []
    try:
        with ThreadPoolExecutor(max_workers=FAV_WORKERS) as pool:
            futures = {pool.submit(ensure_favicon, domain): domain for domain in pending}
            for future, domain in futures.items():
                try:
                    if not future.result(timeout=FAV_BUDGET_SECONDS + 5):
                        failed.append(domain)
                except Exception:
                    failed.append(domain)
    finally:
        _FAV_DEADLINE = None
    elapsed = time.monotonic() - started

    now_stamp = today.isoformat()
    for domain in failed:
        if not _fav_cached(domain):
            misses[domain] = now_stamp
    for domain in pending:
        if _fav_cached(domain):
            misses.pop(domain, None)
    _save_fav_misses(misses)

    print(
        f"  图标：{len(domains)} 个域名 · 新抓 {len(pending)} 个 · 成功 "
        f"{sum(1 for d in pending if _fav_cached(d))} · 失败 {len(failed)} · "
        f"冷却跳过 {skipped} · 耗时 {elapsed:.1f}s"
    )
    return [d for d in domains if not FAV_SKIP and not _fav_cached(d)]



# ---------------------------------------------------------------- 新框架：共享骨架
# 全站四类页面（首页 / 详情 / 分类·归档 / 合规）共用同一份 <head>、顶栏、页脚，
# 只是正文与结构化数据不同。改一次等于全站改一次，避免四处文案走样。
PA_COST = {
    "真正免费": "pa-cost--free",
    "免费试用": "pa-cost--trial",
    "需要充值": "pa-cost--deposit",
    "需要交易量": "pa-cost--volume",
    "需要邀请条件": "pa-cost--invite",
}


def pa_head(*, lang: str, title: str, desc: str, canonical: str, alt_zh: str, alt_en: str,
            keywords: str, jsonld: str, image: str, image_alt: str, og_title: str,
            og_desc: str, og_type: str = "website", extra_css: bool = False,
            today) -> str:
    """统一的 <head>：SEO / Open Graph / 图标 / 样式 / 结构化数据都从这里出。"""
    is_en = lang == "en"
    css = ('<link rel="stylesheet" href="/assets/css/style.min.css?v='
           + asset_ver("assets/css/style.min.css") + '">')
    if extra_css:
        css += ('\n<link rel="stylesheet" href="/assets/css/detail.min.css?v='
                + asset_ver("assets/css/detail.min.css") + '">')
    return f"""<!DOCTYPE html>
<html lang="{'en' if is_en else 'zh-CN'}" data-lang="{'en' if is_en else 'zh'}" data-today="{today.isoformat()}" data-consent-required="{CONSENT_REQUIRED}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover, interactive-widget=resizes-content">
{LANG_BOOT}
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
{kw_meta(keywords, is_en)}
<meta name="author" content="nyl星图">
<meta name="robots" content="index, follow, max-image-preview:large">
<meta name="theme-color" content="#14171B">
<link rel="canonical" href="{canonical}">
<link rel="alternate" hreflang="zh-CN" href="{alt_zh}">
<link rel="alternate" hreflang="en" href="{alt_en}">
<link rel="alternate" hreflang="x-default" href="{alt_zh}">
<link rel="alternate" type="application/rss+xml" title="{e(U['feed_title'][1 if is_en else 0])}" href="{'/en/feed.xml' if is_en else '/feed.xml'}">
<link rel="alternate" type="application/feed+json" title="{e(U['feed_title'][1 if is_en else 0])} (JSON)" href="{'/en/feed.json' if is_en else '/feed.json'}">

<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="nyl星图">
<meta property="og:locale" content="{'en_US' if is_en else 'zh_CN'}">
<meta property="og:locale:alternate" content="{'zh_CN' if is_en else 'en_US'}">
<meta property="og:title" content="{e(og_title)}">
<meta property="og:description" content="{e(og_desc)}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="{image}?v={OG_IMAGE_VER}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{e(image_alt)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{e(og_title)}">
<meta name="twitter:description" content="{e(og_desc)}">
<meta name="twitter:image" content="{image}?v={OG_IMAGE_VER}">

<link rel="icon" href="/favicon.ico" sizes="16x16 32x32 48x48">
<link rel="icon" type="image/png" sizes="32x32" href="/assets/favicon-32.png">
<link rel="icon" type="image/png" sizes="96x96" href="/assets/favicon-96.png">
<link rel="apple-touch-icon" sizes="180x180" href="/assets/apple-touch-icon.png">
<link rel="manifest" href="/manifest.webmanifest">
{css}
{consent_css_link()}
<meta name="pa-copy" content="{e(ui('copy_done'))}|{e(ui('copy_manual'))}">
<script src="/assets/js/copy.js?v={asset_ver('assets/js/copy.js')}" defer></script>
<script type="application/ld+json">
{jsonld}
</script>
</head>"""


def pa_header(lang: str, home: str, switch_href: str, switch_lang: str, switch_aria: str,
              *, search: bool = False, submit_modal: bool = False) -> str:
    """全站顶栏：品牌 + 分区导航 + 搜索 / 语言 / 投稿；手机折叠成抽屉。"""
    is_en = lang == "en"
    items = [
        (home + "#pa-featured", ui("nav_featured")),
        ("/" + cat_path("ai", lang), ui("nav_ai")),
        ("/" + cat_path("crypto", lang), ui("nav_crypto")),
        ("/" + cat_path("bank", lang), ui("nav_bank")),
        ("/" + cat_path("cloud", lang), ui("nav_cloud")),
        ("/" + cat_path("esim", lang), ui("nav_esim")),
        ("/" + cat_path("software", lang), ui("nav_software")),
        ("/" + collections_path(lang), ui("nav_collections")),
        ("/" + compare_path(lang), ui("nav_compare")),
        ("/" + archive_path(lang), ui("nav_archive")),
    ]
    nav = "".join(f'<a href="{e(href)}">{e(label)}</a>' for href, label in items)
    drawer = "".join(
        f'<a href="{e(href)}"><span>{e(label)}</span><span class="n" aria-hidden="true">'
        f'{i:02d}</span></a>'
        for i, (href, label) in enumerate(items, start=1)
    )
    if submit_modal:
        submit = (f'<button class="pa-submit" type="button" data-pa-submit-open '
                  f'{al(*U["nav_submit_aria"])}>{icon("send")}<span>{ui("nav_submit")}</span></button>')
        submit_drawer = (f'<a href="#pa-submit" data-pa-submit-open>'
                         f'<span>{ui("nav_submit")}</span><span class="n">+</span></a>')
    else:
        submit = (f'<a class="pa-submit" href="{SUBMIT_ISSUES_URL}" target="_blank" rel="noopener" '
                  f'{al(*U["nav_submit_aria"])}>{icon("send")}<span>{ui("nav_submit")}</span></a>')
        submit_drawer = (f'<a href="{SUBMIT_ISSUES_URL}" target="_blank" rel="noopener">'
                         f'<span>{ui("nav_submit")}</span><span class="n">↗</span></a>')
    search_btn = ""
    if search:
        search_btn = (f'<button class="pa-searchbtn" type="button" data-pa-search '
                      f'{al(*U["search_open_aria"])}>{icon("search")}'
                      f'<span class="pa-lbl">{ui("search_open")}</span><kbd>/</kbd></button>')
    return f"""<header class="pa-top" data-pa-top>
  <div class="pa-top__in">
    <a class="pa-brand" href="{home}" {al(*U['brand_aria'])}>
      <img class="pa-brand__mark" src="/assets/favicon-96.png?v={asset_ver('assets/favicon-96.png')}" alt="" width="34" height="34" decoding="async">
      <span class="pa-brand__text">
        <span class="pa-brand__name">{ui('brand')}</span>
        <span class="pa-brand__tag">{ui('brand_sub')}</span>
      </span>
    </a>
    <nav class="pa-nav" {al(*U['nav_aria'])}>{nav}</nav>
    <div class="pa-tools">
      {search_btn}
      <a class="pa-lang" href="{switch_href}" hreflang="{switch_lang}" aria-label="{e(switch_aria)}"><span lang="{switch_lang}">{ui('lang_switch')}</span></a>
      {submit}
      <button class="pa-burger" id="pa-burger" type="button" aria-expanded="false" aria-controls="pa-drawer" {al(ui('menu'), ui('menu'))}>{icon('menu')}<span class="pa-sr">{ui('menu')}</span></button>
    </div>
  </div>
  <div class="pa-drawer" id="pa-drawer">{drawer}{submit_drawer}</div>
</header>"""


def pa_footer(lang: str, today, updated: str = "") -> str:
    """深色页脚：品牌说明 + 分区 / 站点 / 说明三列 + 版权与同意入口。"""
    is_en = lang == "en"
    home = "/en/" if is_en else "/"
    cats = "".join(
        f'<a href="/{e(cat_path(slug, lang))}">{e(ui("nav_" + slug))}</a>'
        for slug in CAT_META
    )
    about = "".join(
        f'<a href="/{e(legal_path(kind, lang))}">{e(ui(key))}</a>'
        for kind, key in LEGAL_LINKS
    )
    legal = "".join(
        f'<a href="/{e(legal_path(kind, lang))}">{e(ui(key))}</a><span class="pa-foot__sep" aria-hidden="true">·</span>'
        for kind, key in LEGAL_LINKS
    )
    upd = f'<span>{e(ui("foot_updated", t=updated))}</span>' if updated else ""
    return f"""<footer class="pa-foot">
  <div class="pa-wrap">
    <div class="pa-foot__grid">
      <div class="pa-foot__brand">
        <span class="pa-brand__name">{ui('brand')}</span>
        <p>{ui('foot_statement')}</p>
      </div>
      <div class="pa-foot__col">
        <p class="pa-foot__h">{ui('foot_h_sections')}</p>
        {cats}
      </div>
      <div class="pa-foot__col">
        <p class="pa-foot__h">{ui('foot_h_site')}</p>
        <a href="{home}">{ui('foot_index')}</a>
        <a href="/{e(collections_path(lang))}">{ui('nav_collections')}</a>
        <a href="/{e(compare_path(lang))}">{ui('nav_compare')}</a>
        <a href="/{e(archive_path(lang))}">{ui('foot_archive')}</a>
        <a href="{SUBMIT_ISSUES_URL}" target="_blank" rel="noopener">{ui('foot_submit')}</a>
      </div>
      <div class="pa-foot__col">
        <p class="pa-foot__h">{ui('foot_h_feeds')}</p>
        <a href="/{'en/' if is_en else ''}feed.xml">{ui('foot_rss')}</a>
        <a href="/{'en/' if is_en else ''}feed.json">{ui('foot_json')}</a>
      </div>
      <div class="pa-foot__col">
        <p class="pa-foot__h">{ui('foot_h_about')}</p>
        {about}
      </div>
    </div>
    <div class="pa-foot__bar">
      <span>{ui('foot_brand', y=today.year)}</span>
      {upd}
      <span class="pa-foot__legal"><button class="pa-cookie" type="button" data-consent-open {al(*U['cookie_settings_aria'])}>{ui('cookie_settings')}</button></span>
    </div>
  </div>
</footer>"""


def pa_search_modal(lang: str, index_url: str) -> str:
    """全库检索弹层：输入框 + 四组筛选（时间 / 分区 / 花费 / 核验）+ 排序。"""
    is_en = lang == "en"
    cat_btns = "".join(
        f'<button class="pa-chip" type="button" aria-pressed="{"true" if slug == "all" else "false"}" '
        f'data-pa-value="{slug}">{"全部" if slug == "all" else ui("cat_" + slug) if slug != "all" else ""}</button>'
        for slug in ("all", "ai", "crypto", "bank", "cloud", "esim", "software")
    )
    # 上一行的占位文案只为保持模板整齐，下面按语言重写「全部」
    cat_btns = cat_btns.replace("全部", ui("all"))
    times = "".join(
        f'<button class="pa-chip" type="button" aria-pressed="{"true" if v == "all" else "false"}" '
        f'data-pa-value="{v}">{ui(k)}</button>'
        for v, k in (("all", "time_all"), ("24h", "time_24h"), ("48h", "time_48h"),
                     ("7d", "time_7d"), ("past", "time_past"))
    )
    costs = (
        f'<button class="pa-chip" type="button" aria-pressed="true" data-pa-value="all">{ui("all")}</button>'
        f'<button class="pa-chip" type="button" aria-pressed="false" data-pa-value="free">{ui("cost_free")}</button>'
        f'<button class="pa-chip" type="button" aria-pressed="false" data-pa-value="trial">{ui("cost_trial")}</button>'
    )
    verifies = (
        f'<button class="pa-chip" type="button" aria-pressed="true" data-pa-value="all">{ui("all")}</button>'
        f'<button class="pa-chip" type="button" aria-pressed="false" data-pa-value="1">{ui("verified")}</button>'
        f'<button class="pa-chip" type="button" aria-pressed="false" data-pa-value="0">{ui("unverified")}</button>'
    )
    sorts = "".join(
        f'<option value="{v}">{e(ui(k))}</option>'
        for v, k in (("value", "sort_value"), ("new", "sort_new"), ("end", "sort_end"))
    )
    return f"""<div class="pa-modal" id="pa-search" role="dialog" aria-modal="true" aria-labelledby="pa-search-t" aria-hidden="true" data-pa-index="{e(index_url)}">
  <div class="pa-modal__bg" data-pa-close></div>
  <div class="pa-modal__panel">
    <div class="pa-modal__head">
      <h2 id="pa-search-t">{ui('modal_title')}</h2>
      <button class="pa-modal__close" type="button" data-pa-close {al(*U['close'])}>{icon('close')}</button>
    </div>
    <div class="pa-modal__body">
      <div class="pa-field">{icon('search')}<input class="pa-input" id="pa-q-modal" type="search" {al(*U['search_modal_aria'])} placeholder="{e(ui('search_ph'))}" autocomplete="off" spellcheck="false"></div>
      <div class="pa-filters">
        <div class="pa-filter"><span class="pa-filter__k" id="pa-f-time">{ui('f_time')}</span><div class="pa-chips" data-pa-group="time" role="group" aria-labelledby="pa-f-time">{times}</div></div>
        <div class="pa-filter"><span class="pa-filter__k" id="pa-f-cat">{ui('f_cat')}</span><div class="pa-chips" data-pa-group="cat" role="group" aria-labelledby="pa-f-cat">{cat_btns}</div></div>
        <div class="pa-filter"><span class="pa-filter__k" id="pa-f-cost">{ui('f_cost')}</span><div class="pa-chips" data-pa-group="cost" role="group" aria-labelledby="pa-f-cost">{costs}</div></div>
        <div class="pa-filter"><span class="pa-filter__k" id="pa-f-ver">{ui('f_verify')}</span><div class="pa-chips" data-pa-group="verify" role="group" aria-labelledby="pa-f-ver">{verifies}</div></div>
        <div class="pa-filter"><span class="pa-filter__k" id="pa-f-sort">{ui('f_sort')}</span>
          <div class="pa-chips"><label class="pa-select-wrap" for="pa-sort-modal"><select class="pa-select" id="pa-sort-modal">{sorts}</select></label></div>
        </div>
      </div>
    </div>
    <p class="pa-modal__status" role="status" aria-live="polite"><b data-pa-count>0</b> {ui('search_hits')}</p>
    <ul class="pa-results" data-pa-results></ul>
    <div class="pa-modal__foot">
      <button class="pa-btn" type="button" data-pa-reset>{ui('reset')}</button>
      <span class="pa-grow"></span>
      <button class="pa-btn pa-btn--solid" type="button" data-pa-close>{ui('done')}</button>
    </div>
  </div>
</div>"""


def pa_submit_modal(lang: str) -> str:
    """投稿弹层：四个字段拼成一条 GitHub Issue 预填链接，由访客自己发布。"""
    return f"""<div class="pa-modal" id="pa-submit" role="dialog" aria-modal="true" aria-labelledby="pa-submit-t" aria-hidden="true" data-pa-issues="{SUBMIT_ISSUES_URL}">
  <div class="pa-modal__bg" data-pa-close></div>
  <div class="pa-modal__panel">
    <div class="pa-modal__head">
      <h2 id="pa-submit-t">{ui('submit_title')}</h2>
      <button class="pa-modal__close" type="button" data-pa-close {al(*U['close'])}>{icon('close')}</button>
    </div>
    <div class="pa-modal__body" data-pa-sub-form>
      <label class="pa-dlg__row"><span class="pa-dlg__label">{ui('submit_name')}</span>
        <input class="pa-dlg__input" id="pa-sub-name" type="text" autocomplete="off" maxlength="80" placeholder="{e(ui('submit_ph_name'))}"></label>
      <label class="pa-dlg__row"><span class="pa-dlg__label">{ui('submit_link')}</span>
        <input class="pa-dlg__input" id="pa-sub-link" type="url" autocomplete="off" maxlength="500" placeholder="{e(ui('submit_ph_link'))}"></label>
      <label class="pa-dlg__row"><span class="pa-dlg__label">{ui('submit_region')}</span>
        <input class="pa-dlg__input" id="pa-sub-region" type="text" autocomplete="off" maxlength="60" placeholder="{e(ui('submit_ph_region'))}"></label>
      <label class="pa-dlg__row"><span class="pa-dlg__label">{ui('submit_notes')}</span>
        <textarea class="pa-dlg__area" id="pa-sub-notes" rows="3" maxlength="800" placeholder="{e(ui('submit_ph_notes'))}"></textarea></label>
      <p class="pa-dlg__err" data-pa-sub-err role="alert" hidden></p>
      <p class="pa-dlg__hint">{ui('submit_hint')}</p>
      <div class="pa-modal__foot" style="padding:12px 0 6px;border:0">
        <span class="pa-grow"></span>
        <button class="pa-btn pa-btn--solid" type="button" data-pa-sub-send>{ui('submit_send')}</button>
      </div>
    </div>
    <div class="pa-dlg__done" data-pa-sub-done hidden>
      <p>{ui('submit_success')}</p>
      <button class="pa-btn" type="button" data-pa-sub-reset>{ui('submit_again')}</button>
    </div>
  </div>
</div>"""


# --------------------------------------------------------------------- cards
# 标点两侧的宽松空格全部收窄：「$10 / 月」→「$10/月」、「（Go 」→「（Go」
_VAL_TIGHT_RE = re.compile(r"\s*([/／·→;；])\s*")
_VAL_PAREN_TIGHT_RE = re.compile(r"\s*([（(])\s*")
_VAL_PAREN_END_RE = re.compile(r"\s+([）)])")
# 断点：符号留在上一块末尾（「$10/」「月；」），左括号自己开一块（「（Go ……」）
_VAL_BREAK_RE = re.compile(r"(?<=[/／·→;；])|(?=[（(])")


def _tight_value(text: str, lang: str = "zh") -> str:
    """收窄价值串里符号周围的松散空格（数据里人手写的「 $40 → $1,000 」）。

    英文只在「/」「·」「→」两侧收，括号与分号保留正常英文间距
    （「on Go ($10/month); Go Plus」不能变成「Go($10/month);Go」）；
    中文连括号、分号一起收，避免中文标点前后多出一整格空白。
    """
    t = " ".join((text or "").split())
    if lang == "en":
        t = re.sub(r"\s*([/·→])\s*", r"\1", t)
        return t.replace("·", "\u2009·\u2009")  # 「≈$13 · £10」留一道细缝，不糊成一个词
    t = _VAL_TIGHT_RE.sub(r"\1", t)
    t = _VAL_PAREN_TIGHT_RE.sub(r"\1", t)
    t = _VAL_PAREN_END_RE.sub(r"\1", t)
    return t.replace("·", "\u2009·\u2009")


def value_tokens(text: str, lang: str = "zh") -> str:
    """把价值串切成小块（块之间包着分隔符）。

    手机端气泡宽度不够时要能换行，但优先只在「/」「·」「→」「；」「（」这些
    断点折行——「AUD 10」这类单个金额不会被拆成两行；英文整句说明这类长块
    仍可在词间断行，气泡不会越过卡片右边被裁掉。
    """
    t = _tight_value(text, lang)
    if not t:
        return ""
    blocks = [b for b in _VAL_BREAK_RE.split(t) if b.strip()]
    # 分隔符后面跟着的短块并回前一块：「$10/月」「$40→$1,000」不被拆开
    merged: list[str] = []
    for b in blocks:
        if merged and merged[-1][-1:] in "/／·→;；" and (
            len(b) <= 8 or len(merged[-1]) + len(b) <= 14
        ):
            merged[-1] += b
        else:
            merged.append(b)
    out = []
    for b in merged:
        # 中文块内的空格全部焊成不换行空格：中文本来就能在字间断行，
        # 不焊住会把「Go Plus 实付」和后面的金额拆到两行；
        # 英文不焊，保留词间空格正常折行，不会把一长串英文啃成一整块。
        if lang == "zh":
            b = b.replace(" ", "\u00a0")
        out.append(f'<span class="dval-t">{e(b)}</span>')
    return "".join(out)


def caut_html(deal: dict, cls: str = "caution-tag") -> str:
    """可选的风控小徽标：条目带 caution_badge 时在卡片 / 详情页顶部渲染一枚紧凑胶囊。

    主要给第三方机器人、非官方渠道这类需要先提醒一句的条目用：
      "caution_badge": "⚠️谨慎使用第三方机器人"
      "caution_badge_en": "⚠️Caution: Third-party bot"
    没写这两个字段的条目完全不出任何元素，布局与以前一模一样。
    """
    zh = (deal.get("caution_badge") or "").strip()
    if not zh:
        return ""
    en = (deal.get("caution_badge_en") or "").strip() or zh
    return f'<span class="{cls}">{bi(e(zh), e(en))}</span>'


def detail_tags(deal: dict, en: dict) -> str:
    cat = deal.get("category", "")
    cat_zh = CAT_META.get(cat, {"label": cat})["label"]
    cat_en = CAT_EN.get(cat, (cat, ""))[0]
    cost = deal.get("cost", "")
    cost_cls = COST_CLASS.get(cost, "cost-invite")
    cost_en = COST_EN.get(cost, cost)
    if deal.get("verified"):
        check = f'<span class="dcheck ok">{icon3d("verified-shield", "vs-i")}{ui("verified")}</span>'
    else:
        check = f'<span class="dcheck wait">{ui("unverified")}</span>'
    v_zh, v_en = value_pair(deal, en)
    # 一行紧凑标签：分类、门槛、核验状态。实际价值另起一个气泡放在下面，
    # 不再自已占三层，省掉两行上下留白。
    return (
        '<div class="detail-tags">'
        f'<span class="dtag cat">{bi(e(cat_zh), e(cat_en))}</span>'
        f'<span class="dtag tag {cost_cls}">{bi(e(cost), e(cost_en))}</span>'
        f"{check}"
        "</div>"
        f'<div class="dval"><span class="dval-k">{ui("actual_value")}</span>'
        f"<strong>{value_tokens(bi(v_zh, v_en), CUR_LANG)}</strong></div>"
    )


# 「直达」按钮指向抓取来源（nodeseek / nodeloc / linux.do / Reddit 等原帖），
# 只有条目显式给了 source_url，或 source 里写了原帖链接时才切换；官网链接始终留在详情里。
_SRC_URL_RE = re.compile(r"https?://[^\s）)，,；;】]+")


def monogram_for(deal: dict, en: dict | None) -> str:
    """图标兜底的字母块。

    中文页取品牌首字（「币」「华」），英文页取英文标题的首个字母数字
    （标题带 [Global] 这类前缀时先剥掉），拿不到再退域名首字母——
    英文页不能出现中文字符。
    """
    if CUR_LANG == "en":
        _, title = title_parts((en or {}).get("title") or deal.get("title", ""))
        hit = re.search(r"[A-Za-z0-9]", title)
        if hit:
            return hit.group(0).upper()
        dom = (deal.get("domain") or "").strip()
        return dom[:1].upper() if dom else "?"
    return (deal.get("brand") or "?")[:1].upper()


def brand_name(deal: dict, en: dict | None = None, is_en: bool = False) -> str:
    """品牌名：英文页优先用 deals_en 里的 brand_en，别让 JSON-LD 的 seller 出现中文机构名。

    没有 brand_en 时把原文的半角 / 全角括号统一成英文写法（「Cloady（NeptoLab）」→
    「Cloady (NeptoLab)」）；中文页原样返回。
    """
    raw = str((en or {}).get("brand_en") or deal.get("brand") or "")
    if not is_en:
        return raw
    raw = str(ascii_punct(raw))
    return re.sub(r"\s*\(([^()]*)\)", r" (\1)", raw).strip()


def fav_html(deal: dict, size: int, en: dict | None = None) -> str:
    """站点图标：构建时已落地的用 <img>（WebP）；个别域名下载不到就直接给字母块，避免页面上出现 404。"""
    name = fav_name(deal.get("domain", ""))
    monogram = e(monogram_for(deal, en))
    if (FAV_DIR / f"{name}.webp").exists():
        return (
            f'<img src="/assets/fav/{name}.webp" width="{size}" height="{size}" alt="" '
            f'loading="lazy" decoding="async" data-fallback="{monogram}" '
            f'onerror="window.__favFallback&&window.__favFallback(this)">'
            f'<span class="pa-fav__fb" style="display:none" aria-hidden="true">{monogram}</span>'
        )
    return f'<span class="pa-fav__fb" style="display:grid" aria-hidden="true">{monogram}</span>'


def main_link_kind(deal: dict) -> tuple[str, str]:
    """卡片主按钮的去向与性质，返回 (kind, url)。

    kind = "source"：指向真正的来源原帖（source_url，或 source 里写的原帖链接），
    也包含「条目 url 本身就是第三方报道/论坛帖」的情况——那种页面点过去看到的
    是别人写的文章，不该冒充品牌官网。
    kind = "official"：确实只有官方活动页可点，按钮就老实写「官网」。
    """
    src = safe_url(deal.get("source_url"))
    if not src:
        m = _SRC_URL_RE.search(deal.get("source") or "")
        src = safe_url(m.group(0).rstrip("。.,；;") if m else "")
    official = safe_url(deal.get("url"))
    if src and official and src.rstrip("/") != official.rstrip("/"):
        return "source", src
    if not official:
        return "source", src
    host = (urllib.parse.urlparse(official).hostname or "").lower()
    dom = (deal.get("domain") or "").strip().lower()
    if dom and (host == dom or host.endswith("." + dom)):
        return "official", official
    return "source", official


def main_link(deal: dict) -> str:
    """卡片主按钮的去向：抓取来源优先，没有就回官网活动页。"""
    return main_link_kind(deal)[1]


def deal_affiliate(deal: dict) -> tuple[bool, str]:
    """推广 / 返佣条目的主链接：(是否推广条目, 实际跳转地址)。

    先查 data/affiliates.json 的注册表（scripts/affiliates.py）：总开关关闭、项目未启用、
    条目已归档、或项目走 secondary 策略（银行 / 加密，主按钮必须官方直链）时都返回 None，
    再把 `aff_url` / `affiliate` 两个旧字段当作手工兜底。两者都没有就是 (False, "")。
    跳转地址同样过 safe_url() 白名单，`javascript:` 这类值不会变成可点链接。
    """
    hit = affiliates.resolve(deal)
    if hit and hit["kind"] == "link":
        return True, safe_url(hit["href"])
    aff_url = safe_url(deal.get("aff_url"))
    if aff_url:
        return True, aff_url
    if deal.get("affiliate"):
        return True, safe_url(deal.get("url"))
    return False, ""


def aff_secondary_html(deal: dict, is_en: bool) -> str:
    """银行 / 加密条目的次级说明：邀请链接与邀请码，主按钮仍是官方直链。

    只在该项目已启用且拿到真实链接 / 码时出现；没有就返回空串，详情页结构与以前一致。
    链接一律 rel="sponsored noopener noreferrer"，并明确写出「主按钮仍是官方页面」。
    """
    hit = affiliates.resolve(deal)
    if not hit or hit["kind"] != "secondary":
        return ""
    prog = hit["program"]
    bits: list[str] = []
    if hit["href"]:
        bits.append(
            f'<a class="pa-d__invite-link" href="{e(copy_url(hit["href"]))}" target="_blank" '
            f'rel="sponsored noopener noreferrer">{ui("invite_link")}{icon("external")}</a>'
        )
    if hit["coupon"]:
        code = e(hit["coupon"])
        bits.append(
            f'<span class="pa-d__invite-code"><span>{ui("invite_code")}</span>'
            f'<button class="url-copy" type="button" data-copy="{code}" '
            f'aria-label="{e(ui("invite_copy_aria", c=hit["coupon"]))}">{code}</button></span>'
        )
    note = prog.get("disclosure_en" if is_en else "disclosure_zh") or ui("invite_note")
    return (
        f'<div class="pa-d__invite">'
        f'<p class="pa-d__invite-h">{icon("send")}<span>{ui("invite_head")}</span>'
        f'<span class="pa-aff">{e(ui("aff_badge"))}</span></p>'
        f'<p class="pa-d__invite-row">{" ".join(bits)}</p>'
        f'<p class="pa-d__invite-note">{e(note)} {e(ui("invite_official"))}</p>'
        f'</div>'
    )


def link_rel(aff: bool) -> str:
    """外链 rel：推广链接按广告披露要求标 sponsored，其他链接沿用 nofollow。"""
    return "sponsored noopener noreferrer" if aff else "noopener nofollow"


def official_link(deal: dict) -> str:
    return safe_url(deal.get("url"))


def url_copy_button(url: object, cls: str = "") -> str:
    """「官方活动链接」那一行的网址：点按复制，不再跳转。

    2026-11-23 Jun 要求：卡片上的网址只用来抄走，不再当作另一个跳转入口（要跳转用右上 /
    底部的官网 ↗、原文 ↗ 按钮）。所以这里是个 <button>：data-copy 里放纯 ASCII 的地址，
    可见文字是人能读的原始网址（中文路径已由 display_url 还原）。
    """
    shown = display_url(url)
    if not shown:
        return ""
    payload = copy_url(url)
    classes = "pa-dtl__copy pa-copy" + ((" " + cls) if cls else "")
    aria = al(*U["url_copy_aria"])
    return (
        f'<button class="{classes}" type="button" data-copy="{e(payload)}" {aria} '
        f'{tt(*U["url_copy_aria"])}><span class="uc-text">{e(shown)}{icon("copy", "uc-i")}</span>'
        f'</button>'
    )


def cf_excerpt(text: str, is_en: bool) -> str:
    """展开卡里的「优惠内容」只露开头：中文前 50 字、英文前约 120 字符（尽量落在词边界），
    超出补 ...；完整正文另存在 .cf-body 里，点一下弹浮层看全文。"""
    t = (text or "").strip()
    limit = 120 if is_en else 50
    if len(t) <= limit:
        return t
    cut = t[:limit]
    if is_en:
        sp = cut.rfind(" ")
        if sp >= int(limit * 0.6):
            cut = cut[:sp]
        cut = cut.rstrip(" ,.;:—-")
    return cut + "..."


def deal_row(deal: dict, en: dict, today, num: int = 0) -> str:
    """目录里的一条：编号 / 图标 / 标题 / 门槛 / 截止 / 价值 / 主按钮 / 展开。"""
    is_en = CUR_LANG == "en"
    deal_id = e(deal["id"])
    cost = deal.get("cost", "")
    cost_cls = PA_COST.get(cost, "pa-cost--invite")
    cost_label = (COST_EN.get(cost, cost) if is_en else cost)
    steps_src = (en.get("steps") or []) if is_en else deal.get("steps", [])
    steps = "".join(f"<li>{e(s)}</li>" for s in steps_src)
    if not steps:
        steps = f"<li>{e(ui('see_official'))}</li>"

    v_zh, v_en = value_pair(deal, en)
    v_now = v_en if is_en else v_zh
    badge = value_badge(v_now, CUR_LANG)
    value_cls = "pa-value is-gold" if (deal.get("value_num") or 0) >= 100 else "pa-value"

    raw_title = (en.get("title") or deal.get("title", "")) if is_en else deal.get("title", "")
    rtag, title_text = title_parts(raw_title)
    rtag_html = f'<span class="pa-rtag">{e(rtag)}</span>' if rtag else ""
    hl = (en.get("highlight") or deal.get("highlight") or "") if is_en else (deal.get("highlight") or "")
    regions = (en.get("regions") or deal.get("regions", "")) if is_en else deal.get("regions", "")
    region_text = strip_region_bracket(regions)

    aff, aff_link = deal_affiliate(deal)
    if aff and aff_link:
        link_kind, link = "official", aff_link
    else:
        link_kind, link = main_link_kind(deal)
    link = safe_url(link)
    if link_kind == "official":
        go_label, go_aria = ui("go_official_short"), al(*U["go_official_aria"])
    else:
        go_label, go_aria = ui("go_short"), al(*U["go_aria"])
    if link:
        go_html = (f'<a class="pa-go" href="{e(copy_url(link))}" target="_blank" rel="{link_rel(aff)}" '
                   f'{go_aria}><span>{go_label}</span>{icon("external")}</a>')
    else:
        go_html = f'<span class="pa-go">{go_label}</span>'

    official = safe_url(deal.get("url"))
    url_copy = url_copy_button(official) if official else e(display_url(deal.get("url", "")))
    period = period_block(deal)

    cf_text = (en.get("content") or deal["content"]) if is_en else deal["content"]
    cf_ex = cf_excerpt(cf_text, is_en)
    cf_body = e(cf_text)

    aff_html = (f'<span class="pa-aff" {tt(*U["aff_badge_full"])}>{ui("aff_badge")}</span>' if aff else "")
    caut = caut_html(deal, "pa-caution")
    hay = " ".join([title_text, hl or "", region_text or "", deal.get("brand") or "",
                    cost_label or "", en.get("brand_en") or ""]).lower()
    num_txt = f"{num:02d}" if num else ""

    tag_verified = (
        f'<span class="pa-tag is-ok">{icon("check")}{ui("verified")}</span>' if deal.get("verified")
        else f'<span class="pa-tag is-wait">{ui("unverified")}</span>'
    )
    cat_label = e(CAT_META.get(deal.get("category", ""), {"label": deal.get("category", "")})["label"]) if not is_en \
        else e(CAT_EN.get(deal.get("category", ""), (deal.get("category", ""), ""))[0])
    cat_tag = f'<span class="pa-tag is-cat">{cat_label}</span>'
    cost_tag = f'<span class="pa-tag">{e(cost_label)}</span>'

    return f"""<article class="pa-row" id="deal-{deal_id}" data-pa-row data-key="{deal_id}" data-cat="{e(deal.get('category'))}" data-cost="{e(cost)}"
  data-verified="{1 if deal.get('verified') else 0}" data-end="{e(deal.get('end', ''))}"
  data-added="{e(added_day(deal, today))}" data-added-at="{e(deal.get('added_at') or added_day(deal, today))}"
  data-val-exp="{value_expected(deal):g}" data-hay="{e(hay)}">
  <div class="pa-row__main">
    <span class="pa-row__n" aria-hidden="true">{num_txt}</span>
    <span class="pa-fav">{fav_html(deal, 22, en)}</span>
    <div class="pa-row__body">
      <h3 class="pa-row__title">{rtag_html}{e(title_text)}</h3>
      <p class="pa-row__sub"><span class="pa-cost {cost_cls}">{e(cost_label)}</span>{aff_html}{caut}{e(hl)}</p>
      <p class="pa-row__meta">{deadline_html(deal, today)}{f'<span class="pa-region">{e(region_text)}</span>' if region_text else ''}</p>
    </div>
    <span class="{value_cls}" title="{e(v_now)}">{e(badge)}</span>
    {go_html}
    <button class="pa-expand" type="button" id="pa-tg-{deal_id}" aria-expanded="false" aria-controls="pa-dt-{deal_id}" data-pa-expand {al(*U['detail_aria'])}><span data-pa-label>{ui('detail_open')}</span>{icon('chevron')}</button>
  </div>
  <div class="pa-dtl" id="pa-dt-{deal_id}"><div class="pa-dtl__inner"><template class="pa-tpl">
    <div class="pa-dtl__box">
      <div class="pa-dtl__tags">{cat_tag}{cost_tag}{tag_verified}</div>
      <div class="pa-dval"><span class="pa-dval__k">{ui('actual_value')}</span><strong>{value_tokens(v_now, CUR_LANG)}</strong></div>
      <div class="pa-dtl__grid">
        <div class="pa-dtl__field is-wide">
          <span class="pa-dtl__k">{ui('f_what')}</span>
          <button class="pa-dtl__what" type="button" data-pa-more aria-expanded="false" aria-controls="pa-what-{deal_id}" data-more="{e(ui('cf_full'))}" data-less="{e(ui('detail_close'))}">
            <span class="pa-dtl__ex">{e(cf_ex)}</span>
            <span class="pa-dtl__more"><span data-pa-morelabel>{ui('cf_full')}</span> ›</span>
          </button>
          <div class="pa-dtl__body" id="pa-what-{deal_id}" hidden>{cf_body}</div>
        </div>
        <div class="pa-dtl__field"><span class="pa-dtl__k">{ui('f_conditions')}</span><div class="pa-dtl__v">{e(en.get('conditions') or deal['conditions'] if is_en else deal['conditions'])}</div></div>
        <div class="pa-dtl__field"><span class="pa-dtl__k">{ui('f_regions')}</span><div class="pa-dtl__v">{e(regions)}</div></div>
        <div class="pa-dtl__field"><span class="pa-dtl__k">{ui('f_period')}</span><div class="pa-dtl__v">{period}</div></div>
        <div class="pa-dtl__field"><span class="pa-dtl__k">{ui('f_link')}</span><div class="pa-dtl__v">{url_copy}</div></div>
        <div class="pa-dtl__field is-wide"><span class="pa-dtl__k">{ui('f_steps')}</span><div class="pa-dtl__v"><ol>{steps}</ol></div></div>
      </div>
      <div class="pa-dtl__risk">{icon('warn')}<span>{e(en.get('risk') or deal['risk'] if is_en else deal['risk'])}</span></div>
      <div class="pa-dtl__foot">
        <a class="pa-dtl__link" href="/{deal_path(deal_id, CUR_LANG)}" {al(*upair('dp_permalink_aria', t=title_text))}>{ui('dp_permalink')} ↗</a>
        <span>{e(ui('f_source'))} · {e(en.get('source') or deal['source'] if is_en else deal['source'])}</span>
        <span>{e(ui('f_last_verified'))} · {e(en.get('last_verified') or deal['last_verified'] if is_en else deal['last_verified'])}</span>
        <span>{e(ui('f_added'))} · {e(added_day(deal, today))}</span>
      </div>
    </div>
  </template></div></div>
</article>"""


def feat_card(deal: dict, en: dict, today, num: int) -> str:
    """精选条：深色小卡，点一下跳到目录里那一条并展开。"""
    is_en = CUR_LANG == "en"
    deal_id = e(deal["id"])
    raw = (en.get("title") or deal.get("title", "")) if is_en else deal.get("title", "")
    rtag, title = title_parts(raw)
    v_now = value_pair(deal, en)[1 if is_en else 0]
    badge = value_badge(v_now, CUR_LANG)
    sd = short_deadline(deal, today)[1 if is_en else 0]
    end = parse_date(deal.get("end", ""))
    hot = " is-hot" if end and 0 <= (end - today).days <= EXPIRING_DAYS else ""
    tag = f'<span class="pa-rtag">{e(rtag)}</span>' if rtag else ""
    return f"""<li><a class="pa-feat" href="#deal-{deal_id}" data-pa-jump data-key="{deal_id}">
      <span class="pa-feat__no">Nº {num:02d}</span>
      <span class="pa-feat__top"><span class="pa-fav">{fav_html(deal, 20, en)}</span>{tag}</span>
      <span class="pa-feat__title">{e(title)}</span>
      <span class="pa-feat__meta"><span class="pa-feat__value">{e(badge)}</span><span class="pa-feat__due{hot}">{e(sd)}</span></span>
    </a></li>"""


def block_html(anchor: str, num: int, title: tuple[str, str], desc: tuple[str, str],
               deals: list[dict], en_map: dict, today, *, cat_slug: str | None = None,
               total: int | None = None, archive: bool = False) -> str:
    """一个分区：编号 + 标题 + 导语 + 条数 + 全部链接 + 条目行。"""
    is_en = CUR_LANG == "en"
    rows = "".join(deal_row(d, en_map.get(d["id"], {}), today, i) for i, d in enumerate(deals, start=1))
    if not rows:
        rows = f'<div class="pa-empty"><h2>{e(ui("mod_empty"))}</h2></div>'
    n = len(deals) if total is None else total
    if archive:
        more = (f'<a class="pa-block__more" href="/{e(archive_path(CUR_LANG))}" '
                f'{al(*upair("archive_see_all_aria", n=n))}>{e(ui("archive_see_all", n=n))}</a>')
    elif cat_slug:
        cat_name = (CAT_EN.get(cat_slug, (CAT_META[cat_slug]["label"], ""))[0] if is_en
                    else CAT_META[cat_slug]["label"])
        more = (f'<a class="pa-block__more" href="/{e(cat_path(cat_slug, CUR_LANG))}" '
                f'{al(*upair("see_all_aria", name=cat_name, n=n))}>{e(ui("see_all_n", n=n))} ↗</a>')
    else:
        more = ""
    return f"""
  <section class="pa-block" id="pa-cat-{e(anchor)}" data-pa-block="{e(anchor)}">
    <header class="pa-block__head">
      <span class="pa-block__no" aria-hidden="true">{num:02d}</span>
      <div>
        <h2 class="pa-block__title">{e(bi(*title))}</h2>
        <p class="pa-block__desc">{e(bi(*desc))}</p>
      </div>
      <div class="pa-block__aside">
        <span class="pa-block__count">{e(ui("archive_count" if archive else "cat_count", n=n))}</span>
        {more}
      </div>
    </header>
    <div class="pa-rows" data-pa-rows>{rows}</div>
  </section>"""


def compact_html(page: str) -> str:
    """去掉每行缩进和空行：生成物小一大截，源码可读性交给生成器。"""
    page = re.sub(r"\n[ \t]+", "\n", page)
    return re.sub(r"\n{2,}", "\n", page)


# ------------------------------------------------------- 单条独立详情页 /d/<id>/
# 每条优惠一份真实静态页（中文 /d/<id>/、英文 /en/d/<id>/），给外链、搜索结果
# 与站内「详情页」入口一个不会 404 的落脚点；已过期条目也照样生成，并在页顶
# 挂一条归档提示，这样当年发出去的链接永远能打开。
CAT_ICON = {"ai": "ai", "crypto": "crypto", "bank": "bank", "cloud": "cloud", "esim": "esim", "software": "software"}
DP_FAV_JS = (
    "<script>window.__favFallback=function(i){i.style.display='none';"
    "var f=i.nextElementSibling;if(f&&f.classList.contains('pa-fav__fb'))f.style.display='grid';};</script>"
)

DP_ICONS = (
    "external", "archive", "chevron",
    *[v for v in CAT_ICON.values() if v],
)


_PD_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}))?$")


def _pd_parts(value: str) -> dict | None:
    """把 '2026-09-21' / '2026-09-21 14:00' 拆成 年 / MM/DD / 时间；解析不了返回 None。"""
    m = _PD_RE.match((value or "").strip())
    if not m:
        return None
    y, mo, d, hh, mm = m.groups()
    return {"y": y, "md": f"{mo}/{d}", "t": f"{hh}:{mm}" if hh else ""}


def period_block(deal: dict) -> str:
    """活动期：开始 → 截止，等宽字体的短标记；缺一侧就写「待定 / 长期」。"""
    is_en = CUR_LANG == "en"
    tbd = "TBD" if is_en else "未公布"
    ongoing = "Ongoing" if is_en else "长期"
    to_txt = "to" if is_en else "至"
    s_, t_ = _pd_parts(deal.get("start") or ""), _pd_parts(deal.get("end") or "")

    def side(part: dict | None, empty: str) -> str:
        if not part:
            return f'<span class="pa-period__md">{e(empty)}</span>'
        bits = [f'<span class="pa-period__y">{e(part["y"])}</span>',
                f'<span class="pa-period__md">{e(part["md"])}</span>']
        if part["t"]:
            bits.append(f'<span class="pa-period__t">{e(part["t"])}</span>')
        return "".join(bits)

    return (f'<span class="pa-period">{side(s_, tbd)}'
            f'<span class="pa-period__to">{e(to_txt)}</span>{side(t_, ongoing)}</span>')


def dp_deadline(deal: dict, today) -> str:
    """详情页顶部的截止说明：「12月31日 截止 · 剩 41 天」这种一句话。"""
    end = parse_date(deal.get("end", ""))
    if not end:
        return ui("ongoing")
    day = bi(short_date(deal["end"]), short_date_en(end))
    left = (end - today).days
    if left < 0:
        return ui("dp_deadline_ended", d=day)
    if left == 0:
        return ui("ends_today")
    if left == 1:
        return ui("ends_tomorrow")
    if left <= 60:
        return ui("dp_deadline_left", d=day, n=left)
    return ui("dp_deadline_only", d=day)


def dp_period(deal: dict) -> str:
    """开始 → 截止：与展开卡同一套三列对称块。"""
    return period_block(deal)


# ---------------------------------------------------------------- 历史最高
# `is_ath` 只认数据里的明确标注；`value_hist` 是官网 / 归档里查到的历史高点
# （[{"date": "2025-08", "value_num": 300}]），有它就能把「历史最高」写成带日期的句子。
# 另一种「在册最高」由构建时算出来：同一品牌在站内有 ≥2 条在效条目、这条的可预期
# 价值最高且 ≥$100。它只陈述「本站收录范围内最高」，不冒充品牌的历史最高。
ATH_SITE: dict[str, dict] = {}


def build_ath_index(deals: list[dict]) -> dict[str, dict]:
    """算出「同品牌在册最高」的条目：只做事实陈述，不虚构任何历史高点。"""
    by_brand: dict[str, list[dict]] = {}
    for deal in deals:
        if deal.get("status") == "expired" or deal.get("is_ath"):
            continue
        brand = str(deal.get("brand") or "").strip()
        if brand:
            by_brand.setdefault(brand, []).append(deal)
    index: dict[str, dict] = {}
    for brand, items in by_brand.items():
        if len(items) < 2:
            continue
        top = max(items, key=lambda d: (value_expected(d), str(d.get("id"))))
        if value_expected(top) >= 100:
            index[top["id"]] = {"kind": "site", "brand": brand}
    return index


def ath_info(deal: dict, is_en: bool) -> tuple[str, str] | None:
    """(徽标文字, 说明) —— 没有可核实的标注就返回 None。"""
    if deal.get("is_ath"):
        label = U["ath_badge"][1 if is_en else 0]
        note = (deal.get("ath_note_en") if is_en else deal.get("ath_note")) or ""
        hist = deal.get("value_hist")
        if isinstance(hist, list) and hist:
            rows = [h for h in hist if isinstance(h, dict) and h.get("value_num")]
            if rows:
                top = max(rows, key=lambda h: float(h.get("value_num") or 0))
                amount = f"${float(top['value_num']):,.0f}"
                note = note or ui("ath_note_hist", v=amount, d=str(top.get("date") or ""))
        return label, note
    hit = ATH_SITE.get(str(deal.get("id")))
    if not hit:
        return None
    return U["ath_site_badge"][1 if is_en else 0], ui("ath_note_site")


def ath_tag_html(deal: dict, is_en: bool, cls: str = "pa-tag is-ath") -> str:
    info = ath_info(deal, is_en)
    if not info:
        return ""
    label, note = info
    title = f' title="{e(note)}"' if note else ""
    return f'<span class="{cls}"{title}>{e(label)}</span>'


def verdict_card(deal: dict, en: dict, is_en: bool, today) -> str:
    """详情页标题下的四行结论卡：能拿多少 / 谁能办 / 何时截止 / 最后核验。

    四行都是数据里已有的事实，不新增判断：价值取展示口径，门槛由 kyc_level +
    identity/residency 拼短句，截止取 end，核验取 last_verified。行是 <dt>/<dd>，
    读屏按「术语 — 说明」成对朗读。
    """
    value = value_pair(deal, en)[1 if is_en else 0]
    who = gate_fact(deal, is_en)
    region = region_brief(deal, en, is_en)
    if region:
        who = f"{who} · {region}" if who else region
    checked = str(deal.get("last_verified") or "").strip() or ui("unverified")
    ath = ath_info(deal, is_en)
    ath_html = ""
    if ath:
        ath_html = f'<span class="pa-vd__ath">{e(ath[0])}</span>'
        if ath[1]:
            ath_html += f'<span class="pa-vd__note">{e(ath[1])}</span>'
    rows = [
        (ui("verdict_value"), f'<b class="pa-vd__v">{e(_tight_value(value, CUR_LANG))}</b>' + ath_html),
        (ui("verdict_who"), e(who)),
        (ui("verdict_deadline"), e(dp_deadline(deal, today))),
        (ui("verdict_checked"), e(checked)),
    ]
    body = "".join(f'<div class="pa-vd__row"><dt>{e(k)}</dt><dd>{v}</dd></div>' for k, v in rows)
    return (
        f'<section class="pa-vd" aria-labelledby="pa-vd-h">'
        f'<h2 class="pa-sr" id="pa-vd-h">{ui("verdict_h")}</h2>'
        f'<dl class="pa-vd__grid">{body}</dl></section>'
    )


def dp_status(deal: dict) -> tuple[str, str]:
    """状态胶囊文案与配色：[进行中 / 即将截止 / 已结束]。"""
    state = deal.get("status")
    if state == "expired":
        return ui("dp_status_expired"), "expired"
    if state == "expiring_soon":
        return ui("dp_status_soon"), "soon"
    return ui("dp_status_active"), "active"


def render_deal_page(deal: dict, en: dict, lang: str, today, en_map: dict, related: list[dict],
                     alternatives: list[dict] | None = None) -> str:
    """一条优惠的独立页：要点表 + 全文 + 资格 + 步骤 + 风险 + 出处 + 同类内链。"""
    set_lang(lang)
    is_en = lang == "en"
    deal_id = deal["id"]
    cat = deal.get("category", "")
    cat_zh = CAT_META.get(cat, {"label": cat})["label"]
    cat_plain = CAT_EN.get(cat, (cat, ""))[0] if is_en else cat_zh
    cat_label = e(cat_plain)

    def pick(key: str, default: str = "") -> str:
        if is_en:
            return en.get(key) or deal.get(key) or default
        return deal.get(key) or default

    raw_title = pick("title")
    rtag, title_text = title_parts(raw_title)
    highlight = pick("highlight")
    content = pick("content")
    conditions = pick("conditions")
    risk = pick("risk")
    regions = pick("regions")
    source = pick("source")
    steps = (en.get("steps") or deal.get("steps") or []) if is_en else (deal.get("steps") or [])

    cost = deal.get("cost", "")
    cost_cls = PA_COST.get(cost, "pa-cost--invite")
    cost_label = COST_EN.get(cost, cost) if is_en else cost
    v_now = value_pair(deal, en)[1 if is_en else 0]
    st_label, st_cls = dp_status(deal)
    expired = deal.get("status") == "expired"

    official = official_link(deal)
    src = safe_url(deal.get("source_url"))
    if not src:
        hit = _SRC_URL_RE.search(deal.get("source") or "")
        src = safe_url(hit.group(0).rstrip("。.,；;") if hit else "")
    if src and official and src.rstrip("/") == official.rstrip("/"):
        src = ""

    aff, aff_link = deal_affiliate(deal)
    main_href = aff_link if (aff and aff_link) else official
    acts = []
    if main_href:
        acts.append(
            f'<a class="pa-d__btn" href="{e(copy_url(main_href))}" target="_blank" rel="{link_rel(aff)}">'
            f'{ui("dp_official")}{icon("external")}</a>'
        )
    if src:
        acts.append(
            f'<a class="pa-d__btn pa-d__btn--ghost" href="{e(copy_url(src))}" target="_blank" rel="noopener noreferrer">'
            f'{ui("dp_source_post")}{icon("external")}</a>'
        )
    if not acts:
        acts.append(f'<span class="pa-d__btn pa-d__btn--ghost">{ui("see_official")}</span>')

    url_copy_html = ""
    if official:
        url_copy_html = (
            f'<div class="pa-d__url"><span class="pa-d__url-k">{ui("f_link")}</span>'
            f'{url_copy_button(official)}</div>'
        )

    def sec(title: str, body: str, cls: str = "") -> str:
        return f'<section class="pa-d__sec{(" " + cls) if cls else ""}"><h2 class="pa-d__h2">{e(title)}</h2>{body}</section>'

    secs = []
    if highlight:
        secs.append(sec(ui("dp_highlight"), f'<p class="pa-d__lead">{e(highlight)}</p>'))
    if content:
        secs.append(sec(ui("dp_content"), f"<p>{e(content)}</p>"))
    if conditions:
        secs.append(sec(ui("f_conditions"), f"<p>{e(conditions)}</p>"))
    elig_entries = eligibility_entries(deal, is_en)
    if elig_entries:
        rows_html = []
        for label, value, badges in elig_entries:
            cell = f'<span class="pa-d__plats">{plat_badges(badges)}</span>' if badges else e(value)
            rows_html.append(f'<div class="pa-d__elig-row"><dt>{e(label)}</dt><dd>{cell}</dd></div>')
        secs.append(sec(ui("dp_eligibility"), f'<dl class="pa-d__elig">{"".join(rows_html)}</dl>'))
    steps_html = "".join(f"<li>{e(s)}</li>" for s in steps) or f"<li>{e(ui('see_official'))}</li>"
    secs.append(sec(ui("f_steps"), f'<ol class="pa-d__steps">{steps_html}</ol>'))

    meta_bits = [
        f'<span><i>{ui("f_source")}</i>{e(source)}</span>',
        f'<span><i>{ui("f_last_verified")}</i>{e(deal.get("last_verified") or ui("unverified"))}</span>',
        f'<span><i>{ui("f_added")}</i>{e(added_day(deal, today))}</span>',
    ]

    facts = [
        f'<li class="pa-d__fact"><dt>{ui("dp_facts_status")}</dt><dd><span class="pa-d__st pa-d__st--{st_cls}">{e(st_label)}</span></dd></li>',
        f'<li class="pa-d__fact"><dt>{ui("dp_facts_deadline")}</dt><dd>{e(dp_deadline(deal, today))}</dd></li>',
        f'<li class="pa-d__fact"><dt>{ui("dp_facts_period")}</dt><dd>{dp_period(deal)}</dd></li>',
        f'<li class="pa-d__fact"><dt>{ui("f_regions")}</dt><dd>{e(regions)}</dd></li>',
        f'<li class="pa-d__fact"><dt>{ui("dp_facts_cost")}</dt><dd><span class="pa-cost {cost_cls}">{e(cost_label)}</span></dd></li>',
        f'<li class="pa-d__fact"><dt>{ui("dp_facts_kyc")}</dt><dd>{e(kyc_fact(deal, is_en))}</dd></li>',
        f'<li class="pa-d__fact"><dt>{ui("dp_facts_value")}</dt><dd class="is-value">{e(_tight_value(v_now, CUR_LANG))}</dd></li>',
        f'<li class="pa-d__fact"><dt>{ui("dp_facts_check")}</dt><dd class="{"is-ok" if deal.get("verified") else ""}">'
        f'{ui("verified") if deal.get("verified") else ui("unverified")}</dd></li>',
    ]
    if deal.get("category") == "esim" and vowifi_fact(deal, is_en):
        facts.append(f'<li class="pa-d__fact"><dt>VoWiFi</dt><dd>{e(vowifi_fact(deal, is_en))}</dd></li>')
        for label, value in esim_comm_facts(deal, is_en):
            facts.append(f'<li class="pa-d__fact"><dt>{e(label)}</dt><dd>{e(value)}</dd></li>')

    rel_items = []
    for rel_deal in related:
        rel_en = en_map.get(rel_deal["id"], {})
        rel_raw = (rel_en.get("title") or rel_deal.get("title", "")) if is_en else rel_deal.get("title", "")
        rel_rtag, rel_title = title_parts(rel_raw)
        rel_v = (value_pair(rel_deal, rel_en)[1] if is_en else value_pair(rel_deal, rel_en)[0])
        rel_tag = f"<i>{e(rel_rtag)}</i>" if rel_rtag else ""
        rel_items.append(
            f'<li><a href="/{e(deal_path(rel_deal["id"], lang))}">'
            f'<span class="t">{rel_tag}{e(rel_title)}</span>'
            f'<span class="v">{e(value_badge(rel_v, lang))}</span></a></li>'
        )
    rel_html = ""
    if rel_items:
        rel_html = (
            f'<section class="pa-d__more" aria-label="{e(ui("dp_related_aria"))}">'
            f'<h2>{ui("dp_more")}</h2><ul>{"".join(rel_items)}</ul></section>'
        )

    aff_badge_html = f'<span class="pa-tag">{e(ui("aff_badge_full"))}</span>' if aff else ""
    aff_note_html = f'<p class="pa-d__aff">{e(ui("aff_note"))}</p>' if aff else ""
    # 银行 / 加密条目：邀请链接与邀请码只进这块次级说明，主按钮仍是官方直链。
    # （未启用任何推广项目时 affiliates.resolve() 返回 None，这块整段不渲染。）
    invite_html = aff_secondary_html(deal, is_en)
    verdict_html = verdict_card(deal, en, is_en, today)

    home = "/en/" if is_en else "/"
    cat_href = "/" + cat_path(cat, lang) if cat in CAT_META else home + "#pa-cat-" + cat
    other = "/d/" if is_en else "/en/d/"
    switch_href = other + deal_id + "/"
    switch_lang = "zh-CN" if is_en else "en"
    switch_aria = ui("dp_switch_aria_zh") if is_en else ui("dp_switch_aria")
    canon = deal_url(deal_id, lang)
    site_name = "nyl星图"
    seo_title = f"{title_text} · {site_name}"

    desc = seo_description(highlight, content, conditions, strip_region_bracket(regions))
    if not desc:
        desc = re.sub(r"\s+", " ", title_text).strip()

    og_image = OG_IMAGE_EN if is_en else OG_IMAGE

    ld = [
        {
            "@context": "https://schema.org",
            "@type": "WebPage",
            "@id": canon + "#webpage",
            "url": canon,
            "name": seo_title,
            "description": desc,
            "inLanguage": "en" if is_en else "zh-CN",
            "isPartOf": {"@type": "WebSite", "@id": SITE_WEB_ID},
            "breadcrumb": {"@id": canon + "#breadcrumb"},
            "mainEntity": {"@id": canon + "#offer"},
            "datePublished": added_day(deal, today),
            "dateModified": lastmod_of(deal, added_day(deal, today)),
            "primaryImageOfPage": {"@type": "ImageObject", "url": og_image},
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "@id": canon + "#breadcrumb",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": ui("dp_crumb_home"),
                 "item": SITE_URL + ("en/" if is_en else "")},
                {"@type": "ListItem", "position": 2, "name": cat_plain,
                 "item": cat_url(cat, lang) if cat in CAT_META else SITE_URL + ("en/" if is_en else "") + "#pa-cat-" + cat},
                {"@type": "ListItem", "position": 3, "name": title_text},
            ],
        },
        {
            "@context": "https://schema.org",
            "@type": "Offer",
            "@id": canon + "#offer",
            "name": title_text,
            "description": highlight or content or title_text,
            "url": copy_url(official) or canon,
            "category": cat_plain,
            "availability": "https://schema.org/Discontinued" if expired else "https://schema.org/InStock",
            "areaServed": strip_region_bracket(regions) or regions,
            "seller": {"@type": "Organization", "name": brand_name(deal, en, is_en) or site_name},
        },
    ]
    eligible_region, ineligible_region = geo_ld(deal)
    if eligible_region:
        ld[2]["eligibleRegion"] = eligible_region
    if ineligible_region:
        ld[2]["ineligibleRegion"] = ineligible_region
    if deal.get("end"):
        ld[2]["validThrough"] = str(deal["end"]) + "T23:59:59+08:00"
    howto_steps = [re.sub(r"\s+", " ", str(s)).strip() for s in steps if str(s).strip()]
    if howto_steps:
        ld.append({
            "@context": "https://schema.org",
            "@type": "HowTo",
            "name": title_text,
            "description": desc,
            "inLanguage": "en" if is_en else "zh-CN",
            "mainEntityOfPage": canon,
            "step": [{"@type": "HowToStep", "position": i, "text": text}
                     for i, text in enumerate(howto_steps, start=1)],
        })
    jsonld = json.dumps(ld, ensure_ascii=False, indent=2).replace("</", "<\\/")

    archive_html = ""
    if expired:
        end_zh, end_en = dp_end_pair(deal)
        archive_html = (
            f'<p class="pa-d__note">{icon("archive")}'
            f'<span>{e(ui("dp_archived", d=bi(end_zh, end_en)))}</span></p>'
        )

    alt_html = ""
    if expired and alternatives:
        alt_items = []
        for alt in alternatives:
            alt_en = en_map.get(alt["id"], {})
            a_raw = (alt_en.get("title") or alt.get("title", "")) if is_en else alt.get("title", "")
            a_rtag, a_title = title_parts(a_raw)
            a_val = value_pair(alt, alt_en)[1 if is_en else 0]
            a_dl = short_deadline(alt, today)[1 if is_en else 0]
            a_tag = f"<i>{e(a_rtag)}</i>" if a_rtag else ""
            alt_items.append(
                f'<li><a href="/{e(deal_path(alt["id"], lang))}">'
                f'<span class="t">{a_tag}{e(a_title)}</span>'
                f'<span class="m">{e(value_badge(a_val, lang))} · {e(a_dl)}</span></a></li>'
            )
        alt_html = (
            f'<section class="pa-d__alt" aria-label="{e(ui("alt_aria"))}">'
            f'<p class="pa-d__alt-head">{icon("archive")}<span>{e(ui("alt_head"))}</span></p>'
            f'<ul>{"".join(alt_items)}</ul>'
            f'<a class="pa-d__alt-more" href="{cat_href}">{ui("cat_open")} →</a></section>'
        )

    title_tag = f'<span class="pa-rtag">{e(rtag)}</span> ' if rtag else ""
    badges = (
        f'<span class="pa-tag is-cat">{cat_label}</span>'
        f'<span class="pa-d__st pa-d__st--{st_cls}">{e(st_label)}</span>'
        f'{ath_tag_html(deal, is_en)}{aff_badge_html}{caut_html(deal, "pa-tag")}'
    )
    icons = ("external", "archive", "chevron", "check", "copy", "warn", "search")

    return f"""{pa_head(lang=lang, title=seo_title, desc=desc, canonical=canon,
        alt_zh=deal_url(deal_id, "zh"), alt_en=deal_url(deal_id, "en"),
        keywords=cat, jsonld=jsonld, image=og_image, image_alt=f"{title_text} · {site_name}",
        og_title=seo_title, og_desc=desc, og_type="article", extra_css=True, today=today)}
<body class="pa-d">
<a class="pa-skip" href="#pa-main">{ui('skip_link')}</a>
{sprite_svg(icons)}
{vector_defs()}
{pa_header(lang, home, switch_href, switch_lang, switch_aria)}
<main id="pa-main" tabindex="-1">
  <div class="pa-d__wrap">
    <nav class="pa-crumbs" {al(*U['dp_crumb_aria'])}>
      <a href="{home}">{ui('dp_crumb_home')}</a><span class="pa-crumbs__sep" aria-hidden="true">/</span>
      <a href="{cat_href}">{cat_label}</a><span class="pa-crumbs__sep" aria-hidden="true">/</span>
      <span class="pa-crumbs__cur">{e(title_text)}</span>
    </nav>
    {archive_html}
    <article class="pa-d__card">
      <div class="pa-d__head">
        <span class="pa-d__fav">{fav_html(deal, 32, en)}</span>
        <div class="pa-d__hgroup">
          <h1 class="pa-d__title">{title_tag}{e(title_text)}</h1>
          <div class="pa-d__badges">{badges}</div>
        </div>
      </div>
      {verdict_html}
      <ul class="pa-d__facts">{''.join(facts)}</ul>
      <div class="pa-d__actions">{''.join(acts)}</div>
      {aff_note_html}
      {invite_html}
      {url_copy_html}
    </article>
    {alt_html}
    {''.join(secs)}
    <div class="pa-d__risk">{icon("warn")}<div><b>{e(ui("dp_risk"))}</b><span>{e(risk or ui("unverified"))}</span></div></div>
    <section class="pa-d__sec">
      <h2 class="pa-d__h2">{ui('dp_source_block')}</h2>
      <p class="pa-d__meta">{''.join(meta_bits)}</p>
    </section>
    {rel_html}
    <nav class="pa-d__nav" aria-label="{e(ui('legal_nav_aria'))}">
      <a href="{home}">{ui('dp_back')}</a>
      <a href="{cat_href}">{ui('dp_more_all')}</a>
      <a href="{switch_href}" hreflang="{switch_lang}">{ui('dp_switch')}</a>
    </nav>
  </div>
</main>
{pa_footer(lang, today)}
{DP_FAV_JS}
<script src="/assets/js/consent.js?v={asset_ver('assets/js/consent.js')}" defer></script>
</body>
</html>
"""


# SEO 描述：整句收尾，120–156 字。切句只认句末标点，整句放不下才退到逗号 / 分号边界，
# 绝不出现早先 `desc[:152] + "…"` 那种切在词中间的半句（Hark 复查数出 303 条）。
_DESC_MIN, _DESC_MAX = 120, 156
_DESC_ENDERS = "。！？…」』.!?"
_DESC_CLAUSE_MARKS = "，,；;、：:"
# 补句时最小增量：太短的分句残头（「ahamo。」）不加，凑不出 120 字宁可短一点也不写废话
_DESC_ADD_CLAUSE = 15
_DESC_ADD_WORD = 8


def _desc_chunks(parts: tuple[str, ...], is_en: bool) -> list[str]:
    """把全部素材切成一整句一句的候选块（句末标点留在句尾）。

    中文按「。！？；」断句（；在中文里本来就能结句）；英文只按「. ! ?」断，
    分号在英文里只是分句，切开再拼回去会变成「days. the bonus」这种小写开头。
    """
    split_re = re.compile(r"(?<=[.!?])\s+") if is_en else re.compile(r"(?<=[。！？；])\s*")
    out: list[str] = []
    for raw in parts:
        text = re.sub(r"\s+", " ", raw or "").strip()
        if not text:
            continue
        for sent in split_re.split(text):
            sent = sent.strip()
            if sent:
                out.append(sent)
    return out


def _desc_finish(text: str, end: str) -> str:
    """段末收口：去掉末尾的逗号顿号，「；」「：」这类不收句的标点换成句号。"""
    text = (text or "").strip()
    while text and text[-1] in " ，,、·":
        text = text[:-1]
    if text and text[-1] in "；;：:":
        text = text[:-1].rstrip(" ，,、·") + end
    return text


def _desc_join(prev: str, chunk: str, end: str, is_en: bool) -> str:
    """两句相接：中文句末标点直接接，英文句末标点补一个空格。"""
    if not prev:
        return chunk
    if prev[-1] in "。！？…":
        return prev + chunk
    if prev[-1] in "」』":
        return prev + end + (" " if is_en else "") + chunk
    if prev[-1] in ".!?":
        return prev + " " + chunk
    if prev[-1] in ";:":
        return prev + (" " if is_en else "") + chunk
    return prev + end + (" " if is_en else "") + chunk


def _desc_close(text: str, end: str) -> str:
    """补句末标点：按分句收尾时，最后一句末尾本来是没有标点的。"""
    return text if text and text[-1] in _DESC_ENDERS else text + end


_DESC_PAIRS = (("（", "）"), ("(", ")"), ("「", "」"), ("『", "』"), ("“", "”"))


def _desc_clause_cuts(text: str):
    """分句切点：逗号 / 分号 / 冒号 / 顿号，但跳过数字里的千分位逗号（$1,000 不能切成 $1）。"""
    for m in re.finditer(f"[{_DESC_CLAUSE_MARKS}]", text):
        i = m.start()
        # 千分位逗号（$1,000）与时刻冒号（23:59）都不是分句边界，切开数值就毁了
        if 0 < i < len(text) - 1 and text[i - 1].isdigit() and text[i + 1].isdigit():
            continue
        yield m


def _desc_balanced(text: str) -> bool:
    """括号 / 引号是否成对：切点不能落在「（……」中间，否则会出现「（历史最高。」这种残句。"""
    return all(text.count(a) == text.count(b) for a, b in _DESC_PAIRS)


# 收边时要去掉的尾巴：英文的连词 / 介词 / 冠词，中文的连词
_EN_TAIL_WORD_RE = re.compile(
    r"\s+(?:and|or|of|the|a|an|to|with|for|from|in|on|at|by|as|that|which|plus|but|so|if|when|than"
    r"|is|are|was|were|be|been|has|have|had|will|can|may|not)\s*$",
    re.I,
)
_ZH_TAIL_WORD_RE = re.compile(r"(?:以及|或者|并且|而且|还有|和|与|及|或|并)\s*$")


def _desc_soft_cut(text: str, room: int, end: str) -> str:
    """把一句话按词收短到 room 字以内：括号引号成对，末尾不留连词 / 介词 / 半截词。"""
    limit = min(room, len(text))
    head = text[:limit]

    def tidy(piece: str) -> str:
        piece = piece.rstrip(" ，,、·")
        for _ in range(3):           # 尾巴上可能叠着两三个虚词：「and the」「of a」
            trimmed = _EN_TAIL_WORD_RE.sub("", piece)
            trimmed = _ZH_TAIL_WORD_RE.sub("", trimmed)
            if trimmed == piece:
                break
            piece = trimmed.rstrip(" ，,、·")
        return piece

    # 从长到短找空格收口：落在括号引号成对的位置，绝不在英文词中间切开
    for m in reversed(list(re.finditer(r"\s", head))):
        cut = tidy(head[: m.start()])
        if _desc_balanced(cut):
            return _desc_finish(cut, end)
    # 连一个成对的空格都没有：去掉末尾没闭合的括号 / 引号（连同里面的内容）
    while head and not _desc_balanced(head):
        opens = [head.rfind(c) for c, _ in _DESC_PAIRS]
        if max(opens) < 0:
            break
        head = head[: max(opens)].rstrip(" ，,、·")
    return _desc_finish(tidy(head), end)


def _desc_fill(base: str, chunk: str, end: str, is_en: bool) -> tuple[str, bool]:
    """把 chunk 接到 base 后面：整句装得下就整句，装不下就用它最长的完整分句。

    返回 (接完的文本, 是否用了分句)；一点都接不上就原样返回 base。
    """
    cand = _desc_close(_desc_join(base, chunk, end, is_en), end)
    if len(cand) <= _DESC_MAX:
        return cand, False
    best = base
    for m in _desc_clause_cuts(chunk):
        head = chunk[: m.end()]
        if not _desc_balanced(head):
            continue
        cand = _desc_close(_desc_join(base, _desc_finish(head, end), end, is_en), end)
        if len(cand) > _DESC_MAX:
            break
        # 只加「有内容」的分句：像「ahamo。」这种两三个字的残头宁可不要
        if len(cand) - len(base) >= _DESC_ADD_CLAUSE and len(cand) > len(best):
            best = cand
    return best, best != base


# 描述收口方式计数：构建结束时打印——整句收口 / 用后续整句或完整分句补足 / 只能按词收边
_DESC_STATS = {"sentence": 0, "clause": 0, "word": 0}


def _desc_repair(text: str, end: str) -> str:
    """收口后兜底：去掉多余的右括号、截掉没闭合的左括号，保证句子不残。"""
    for left, right in _DESC_PAIRS:
        while text.count(right) > text.count(left):
            i = text.rfind(right)
            text = text[:i] + text[i + 1:]
    while text and not _desc_balanced(text):
        pos = max(text.rfind(c) for c, _ in _DESC_PAIRS)
        if pos < 0:
            break
        text = text[:pos].rstrip(" ，,、·")
    return _desc_close(_desc_finish(text, end), end)


def seo_description(*parts: str) -> str:
    """详情页 meta description：导语打头，补到 120–156 字并以句末标点收尾。

    1. 素材按句末标点切句，整句往描述里加，最后一整句使总长超过 156 字就停在那里；
    2. 不足 120 字就往后再补：整句装得下用整句，装不下用那一句最长的完整分句
       （括号、引号内部不切）；
    3. 仍然不到 120 字才按词收边（英文落在完整词上，末尾虚词去掉），绝不出省略号；
    4. 结尾一律是句末标点，中文的「；」「：」换成「。」。

    早先的做法是 `desc[:152].rstrip("，；") + "…"`，全站 303 页描述因此截在词中间
    （Hark 复查点名）。
    """
    is_en = CUR_LANG == "en"
    end = "." if is_en else "。"
    kept = [c for c in (_desc_finish(x, end) for x in _desc_chunks(parts, is_en)) if c]
    if not kept:
        return ""

    desc = ""
    used = 0
    for chunk in kept:
        cand = _desc_close(_desc_join(desc, chunk, end, is_en), end)
        if len(cand) > _DESC_MAX:
            break
        desc, used = cand, used + 1
    if used >= len(kept) or len(desc) >= _DESC_MAX:
        _DESC_STATS["sentence"] += 1
        return _desc_repair(desc or kept[0][: _DESC_MAX - 1], end)

    # 整句补到 120 字：能整句装下就整句，装不下用这一句最长的完整分句（括号引号内不切）
    idx = used
    clause_at = None
    while idx < len(kept) and len(desc) < _DESC_MIN:
        desc, used_clause = _desc_fill(desc, kept[idx], end, is_en)
        if used_clause and clause_at is None:
            clause_at = idx
        idx += 1
        if len(desc) >= _DESC_MIN:
            _DESC_STATS["clause" if used_clause else "sentence"] += 1
            return _desc_repair(desc, end)
    # 词边界补用哪一句：用过分句的话，从它的下一句起（避免把同一句的开头再写一遍）；
    # 一句都没用上就从第一句装不下的那句起
    idx = (clause_at + 1) if clause_at is not None else used

    # 还不到 120 字：按词收边补足。从第一句没能整句塞进去的那句起往后找，
    # 先要求「有内容」的增量，
    # 仍不到 120 字再放宽到任意增量（都落在完整词上，末尾虚词已去掉）
    word_used = False
    for min_add in (_DESC_ADD_WORD, 1):
        for j in range(max(idx, 0), len(kept)):
            if len(desc) >= _DESC_MIN:
                break
            room = _DESC_MAX - (len(desc) + len(end) + (1 if is_en else 0))
            if room < 8:
                break
            piece = _desc_soft_cut(kept[j], room, end)
            core = piece.strip(" 。.，,")
            if not core or core in desc:
                continue
            cand = _desc_close(_desc_join(desc, piece, end, is_en), end)
            if len(cand) - len(desc) >= min_add and len(cand) > len(desc):
                desc = cand
                word_used = True
        if len(desc) >= _DESC_MIN:
            break
    _DESC_STATS["word" if word_used else "sentence"] += 1
    return _desc_repair(desc, end)


# ------------------------------------------- 合规页面（/about/ /privacy/ /disclosure/）
# AdSense 审核要求的几个静态页：纯静态生成，面包屑 + canonical + hreflang + WebPage
# 结构化数据；页脚只加一行「关于 · 隐私 · 披露」文字链接，不写免责长句。


def legal_path(kind: str, lang: str) -> str:
    """合规页的相对路径：中文 /about/，英文 /en/about/。"""
    return ("en/" if lang == "en" else "") + kind + "/"


def legal_footer(lang: str) -> str:
    """页脚那一行极简文字链接（首页 / 分类页 / 详情页 / 合规页共用）。

    末尾的「Cookie 设置」沿用同一行小字，不额外占高度；它打开同意面板，
    面板本身是 position: fixed 的抽屉，打开前后都不推动页面（零 CLS）。
    """
    is_en = lang == "en"
    sep = '<span class="foot-legal-sep" aria-hidden="true">·</span>'
    links = sep.join(
        f'<a href="/{e(legal_path(kind, lang))}">{e(U[key][1] if is_en else U[key][0])}</a>'
        for kind, key in LEGAL_LINKS
    )
    cookie = (
        f'<button class="foot-cookie" type="button" data-consent-open '
        f'{al(*U["cookie_settings_aria"])}>{e(ui("cookie_settings"))}</button>'
    )
    return (
        f'<span class="foot-legal" {al(*U["legal_nav_aria"])}>'
        f'{links}{sep}{cookie}</span>'
    )


def disclosure_page_data(lang: str) -> dict:
    """披露页的正文由 data/affiliates.json 在构建时生成，不手写项目清单。

    · 总开关关闭（默认）：逐字说明「站内零推广参数」，并公开注册表里已核验但未启用的项目数；
    · 总开关打开：列出每个已启用项目的分区、佣金口径、Cookie、结算与挂链策略；
    · 无论开关如何，「编辑独立性」「纠错」等口径段落原样保留。
    """
    is_en = lang == "en"
    base = dict(LEGAL_PAGES["disclosure"][lang])
    active = affiliates.enabled()
    total = len(affiliates.programs())
    date = LEGAL_UPDATED
    if active:
        base["lead"] = (
            "主按钮一般指向官方活动页；部分分区使用含佣链接，逐条标「推广」并加 rel=sponsored。"
            "佣金不改变你的价格，也不影响收录标准。"
            if not is_en else
            "Primary buttons point at official offer pages; some sections use commissioned links, "
            "labelled “Ad” and marked rel=sponsored. Commission never changes your price or what gets listed."
        )
        base["desc"] = (
            "nyl星图的链接披露：哪些分区使用含佣链接、rel=sponsored 怎么标、编辑独立性口径，以及当前启用的全部合作项目。"
            if not is_en else
            "nyl星图 disclosure: which sections use commissioned links, how rel=sponsored is applied, "
            "editorial independence, and every programme currently enabled."
        )
    sections: list[tuple[str, list[str]]] = []
    for heading, paras in base["sections"]:
        if heading in ("推广与返佣链接（当前为无）", "Sponsored links (currently none)"):
            if active:
                heading = (f"推广与返佣链接（{len(active)} 个项目）" if not is_en
                           else f"Sponsored links ({len(active)} programmes)")
                paras = []
                for prog in active:
                    cats = [CAT_META.get(c, {}).get("label", c) if not is_en else CAT_EN.get(c, (c, ""))[0]
                            for c in (prog.get("categories") or [])]
                    cats_txt = " / ".join(cats)
                    policy = affiliates.policy_of(prog)
                    cookie = prog.get("cookie_days")
                    cookie_zh = f"Cookie {cookie} 天" if cookie else "Cookie 未公布"
                    cookie_en = f"cookie {cookie} days" if cookie else "cookie window not published"
                    if not is_en:
                        where = "主按钮含佣（已标「推广」）" if policy == "link" else "主按钮为官方直链，邀请链接 / 邀请码只进次级说明"
                        paras.append(
                            f"{prog.get('name')}（{cats_txt}）：{prog.get('commission') or '比例未公布'}"
                            f"；{cookie_zh}；{prog.get('payout') or '结算方式未公布'}。{where}。"
                        )
                    else:
                        where = ("commissioned primary link, labelled Ad" if policy == "link"
                                 else "official primary link; invite link or code only in a secondary note")
                        paras.append(
                            f"{prog.get('name')} ({cats_txt}): {prog.get('commission') or 'rate not published'}; "
                            f"{cookie_en}; {prog.get('payout') or 'payout not published'}. {where}."
                        )
                paras.append(
                    ("这份清单与 data/affiliates.json 在构建时同步生成：项目、佣金口径与启用状态都取自该文件；条目本身的价值与风险仍以官方条款为准。"
                     if not is_en else
                     "This list is generated from data/affiliates.json at build time: programmes, commission terms and status come from that file. Value and risk on each entry still follow the official terms.")
                )
            else:
                paras = [
                    (f"截至 {date}，站内没有生效的推广、返佣或邀请参数：全部链接都是官方活动页与条款页的直链，本站不从你的注册或下单里获得报酬。"
                     if not is_en else
                     f"As of {date}, no affiliate, referral or invite parameters are live: every link goes straight to an official offer or terms page, and we earn nothing from your registration or purchase."),
                    (f"注册表里已核实 {total} 个联盟项目的条款（佣金比例、Cookie 有效期、结算方式），但都还没拿到本站专属链接，因此一个也没有启用；拿到后由 data/affiliates.json 控制，构建时才会自动加「推广」标与 rel=sponsored。"
                     if not is_en else
                     f"The registry holds verified terms for {total} affiliate programmes (commission, cookie window, payout), but none has our own link yet, so none is enabled. When one is, data/affiliates.json drives it and the build adds the Ad label and rel=sponsored automatically."),
                ]
            sections.append((heading, paras))
            continue
        if heading in ("编辑独立性", "Editorial independence"):
            sections.append((heading, paras))
            sections.append((
                ("推广链接长什么样" if not is_en else "What a sponsored link looks like"),
                [(
                    "含佣条目的卡片与详情页会显示「推广」小标，链接属性为 rel=\"sponsored noopener noreferrer\"，按钮下方另有一行「这个按钮是推广链接……不增加你的费用」；银行与加密条目的主按钮永远不加任何参数。"
                    if not is_en else
                    "On a commissioned entry, the card and detail page carry an “Ad” tag, the link uses rel=\"sponsored noopener noreferrer\" and the button is followed by a line saying it is a sponsored link at no extra cost. Banking and crypto entries never put parameters on the primary button."
                )],
            ))
            continue
        sections.append((heading, paras))
    base["sections"] = sections
    return base


def render_legal_page(kind: str, lang: str, today) -> str:
    """合规页（关于 / 隐私 / 披露）：同一套编辑风排版，正文来自 i18n.LEGAL_PAGES。"""
    set_lang(lang)
    is_en = lang == "en"
    # 披露页的项目清单与「当前有没有推广」都由 affiliates.json 生成，其余合规页照旧。
    page = disclosure_page_data(lang) if kind == "disclosure" else LEGAL_PAGES[kind][lang]
    home = "/en/" if is_en else "/"
    canon = SITE_URL + legal_path(kind, lang)
    other_lang = "zh" if is_en else "en"
    switch_href = "/" + legal_path(kind, other_lang)
    switch_lang = "zh-CN" if is_en else "en"
    switch_aria = ui("page_switch_aria_zh") if is_en else ui("page_switch_aria")

    sections = "".join(
        f'<section class="pa-legal__sec"><h2>{e(heading)}</h2>'
        + "".join(f"<p>{e(para)}</p>" for para in paras)
        + "</section>"
        for heading, paras in page["sections"]
    )

    ld = json.dumps(
        [
            {
                "@context": "https://schema.org",
                "@type": "WebPage",
                "@id": canon + "#webpage",
                "url": canon,
                "name": page["title"],
                "description": page["desc"],
                "inLanguage": "en" if is_en else "zh-CN",
                "isPartOf": {"@type": "WebSite", "@id": SITE_WEB_ID},
                "breadcrumb": {"@id": canon + "#breadcrumb"},
                "dateModified": LEGAL_UPDATED,
            },
            {
                "@context": "https://schema.org",
                "@type": "BreadcrumbList",
                "@id": canon + "#breadcrumb",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": ui("dp_crumb_home"),
                     "item": SITE_URL + ("en/" if is_en else "")},
                    {"@type": "ListItem", "position": 2, "name": page["h1"], "item": canon},
                ],
            },
        ],
        ensure_ascii=False,
        indent=2,
    ).replace("</", "<\\/")

    nav_links = "".join(
        f'<a href="/{e(legal_path(k, lang))}">{e(ui(key))}</a>'
        for k, key in LEGAL_LINKS if k != kind
    )
    return f"""{pa_head(lang=lang, title=page["title"], desc=page["desc"], canonical=canon,
        alt_zh=SITE_URL + legal_path(kind, "zh"), alt_en=SITE_URL + legal_path(kind, "en"),
        keywords="legal", jsonld=ld, image=OG_IMAGE_EN if is_en else OG_IMAGE,
        image_alt=page["h1"], og_title=page["title"], og_desc=page["desc"],
        extra_css=True, today=today)}
<body class="pa-legal">
<a class="pa-skip" href="#pa-main">{ui('skip_link')}</a>
{sprite_svg(("chevron", "check"))}
{pa_header(lang, home, switch_href, switch_lang, switch_aria)}
<main id="pa-main" tabindex="-1">
  <div class="pa-legal__wrap">
    <nav class="pa-crumbs" {al(*U['dp_crumb_aria'])}>
      <a href="{home}">{ui('dp_crumb_home')}</a><span class="pa-crumbs__sep" aria-hidden="true">/</span>
      <span class="pa-crumbs__cur">{e(page["h1"])}</span>
    </nav>
    <article class="pa-legal__card">
      <h1 class="pa-legal__h1">{e(page["h1"])}</h1>
      <p class="pa-legal__lead">{e(page["lead"])}</p>
      <p class="pa-legal__stamp">{ui('legal_updated', d=LEGAL_UPDATED)}</p>
    </article>
    {sections}
    <nav class="pa-legal__nav" aria-label="{e(ui('legal_nav_aria'))}">
      <a href="{home}">{ui('dp_back')}</a>{nav_links}
    </nav>
  </div>
</main>
{pa_footer(lang, today)}
<script src="/assets/js/consent.js?v={asset_ver('assets/js/consent.js')}" defer></script>
</body>
</html>
"""


def write_legal_pages(today) -> int:
    """写 6 个合规页：/about/ /privacy/ /disclosure/ 与 /en/ 下的三份。"""
    count = 0
    for kind in LEGAL_PAGES:
        for lang, base in (("zh", ROOT), ("en", ROOT / "en")):
            out = base / kind / "index.html"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(
                compact_html(render_legal_page(kind, lang, today)), encoding="utf-8"
            )
            count += 1
    return count


def dp_end_pair(deal: dict) -> tuple[str, str]:
    end = parse_date(deal.get("end", ""))
    return short_date(deal.get("end")), short_date_en(end) if end else ""


def _region_key(deal: dict) -> str:
    """地区标签（[美区] / [英区] / [全球]…）：详情页「同地区」内链的依据。

    标题前的方括号与 regions 字段开头是同一个标签，优先用标题那个（更干净）。
    """
    rtag, _ = title_parts(deal.get("title", ""))
    if rtag:
        return rtag
    m = re.match(r"^\s*\[([^\]]{1,24})\]", str(deal.get("regions") or ""))
    return m.group(1) if m else ""


def related_deals(deal: dict, by_cat: dict[str, list[dict]], by_region: dict[str, list[dict]]) -> list[dict]:
    """详情页底部内链：同分类里相邻的 4 条 + 同地区 2 条，按条目 id 轮转。

    老版本按价值取同类前 4，结果 220 个页面里只有 30 个能从其他详情页拿到入链，
    前 5 页各被链 56–66 次。改成「相邻轮转」后每页都是 4 个邻居的前后条，
    再补 2 条同地区，入链分布拉平，也不再让少数页面吃掉全部站内权重。

    候选池先滤掉 `status == "expired"` 的条目：否则 20 个活跃页面的相关推荐里会
    混进已经结束的活动（Hark 复查点名 jio / mistral / gcp 三条被链了 12–14 次）。
    """
    limit = 6
    picks: list[dict] = []
    seen = {deal["id"]}

    def take(pool: list[dict], offsets: tuple[int, ...]) -> None:
        n = len(pool)
        if not n:
            return
        start = next((i for i, d in enumerate(pool) if d["id"] == deal["id"]), 0)
        for off in offsets:
            if len(picks) >= limit:
                return
            cand = pool[(start + off) % n]
            if cand["id"] in seen or cand.get("status") == "expired":
                continue
            seen.add(cand["id"])
            picks.append(cand)

    cat_list = by_cat.get(deal.get("category", ""), [])
    reg_list = by_region.get(_region_key(deal), [])
    take(cat_list, (1, 2, -1, -2))          # 同类里前后各两条
    take(reg_list, (1, -1))                 # 同地区按 id 轮转各一条
    take(cat_list, (3, 4, -3, -4, 5, 6, -5, -6))   # 同地区不足 2 条时，用同类更远的邻居补齐
    return picks


def alternative_deals(deal: dict, by_cat: dict[str, list[dict]], limit: int = 3) -> list[dict]:
    """已归档详情页顶上「替代优惠」的候选：同分类里当前仍在进行的条目。

    先按可预期到手价值取高价值，再用入库时间兜底：两次稳定排序保证同一份数据
    每次构建挑出同一组（静态页不能因为字典顺序不同而每天换一批推荐）。
    已过期 / 已归档的条目不进候选，否则又把人指向另一个已经结束的活动。
    """
    pool = [
        d
        for d in by_cat.get(deal.get("category", ""), [])
        if d["id"] != deal["id"] and d.get("status") != "expired"
    ]
    pool.sort(key=lambda d: str(d.get("added_at") or d.get("added") or ""), reverse=True)
    pool.sort(key=lambda d: value_expected(d), reverse=True)
    return pool[:limit]


def _write_if_changed(path: Path, text: str) -> bool:
    """内容没变就不落盘：省掉 1252 次无意义的写（慢盘上能省十几秒），
    也让「只改了数据里一条」的构建不会把每个文件的 mtime 都刷新一遍。"""
    try:
        if path.exists() and path.read_text(encoding="utf-8") == text:
            return False
    except (OSError, UnicodeDecodeError):
        pass
    path.write_text(text, encoding="utf-8")
    return True


def write_deal_pages(deals: list[dict], en_map: dict, today) -> int:
    """重建 d/ 与 en/d/：删掉已不存在条目的残留目录，再逐条写（内容没变的跳过）。"""
    wanted = {d["id"] for d in deals}
    for base in (DEALS_DIR, DEALS_DIR_EN):
        base.mkdir(parents=True, exist_ok=True)
        for child in base.iterdir():
            if child.is_dir() and child.name not in wanted:
                shutil.rmtree(child)

    # 内链的两个池子都按 id 排序：轮转相邻才稳定（与价值、入库时间无关）
    by_cat: dict[str, list[dict]] = {}
    by_region: dict[str, list[dict]] = {}
    for deal in sorted(deals, key=lambda d: d["id"]):
        by_cat.setdefault(deal.get("category", ""), []).append(deal)
        key = _region_key(deal)
        if key:
            by_region.setdefault(key, []).append(deal)

    jobs = [
        (deal, lang, base)
        for deal in deals
        for lang, base in (("zh", DEALS_DIR), ("en", DEALS_DIR_EN))
    ]

    def write(job: tuple[Path, str]) -> None:
        out, text = job
        out.parent.mkdir(parents=True, exist_ok=True)
        _write_if_changed(out, text)

    # 1252 个文件、每个一个目录：这些 syscall 在慢盘（CI 容器 / 网络盘）上是构建的
    # 主要耗时，8 路并发能压掉大半。**渲染必须串行**——render_deal_page 依赖模块级的
    # CUR_LANG（set_lang），多线程同时渲染会让英文页串进中文文案（实测会直接把
    # 「可见文字里有中文」的校验打挂）。所以这里分段：一段渲染好，再并发写这一段。
    total = 0
    with ThreadPoolExecutor(max_workers=PAGE_WORKERS) as pool:
        for start in range(0, len(jobs), PAGE_CHUNK):
            chunk = jobs[start:start + PAGE_CHUNK]
            rendered: list[tuple[Path, str]] = []
            for deal, lang, base in chunk:
                related = related_deals(deal, by_cat, by_region)
                alternatives = alternative_deals(deal, by_cat)
                en = en_map.get(deal["id"], {})
                rendered.append((
                    base / deal["id"] / "index.html",
                    compact_html(render_deal_page(deal, en, lang, today, en_map, related, alternatives)),
                ))
            for _ in pool.map(write, rendered):
                pass
            total += len(rendered)
    return total


# ---------------------------------------------------- 静态分类目录页 /category/<slug>/
# 12 个纯静态目录页（6 大分类 × 中英各一份）：给「AI 工具有哪些免费额度」这类
# 分类级搜索一个独立落地页，也给详情页面包屑一个比首页锚点更准的去处。
# 页面结构与详情页同源（同一个 .dp 窄容器、同一套 token），只是把单条内容换成列表。
CAT_PAGE_ICONS = ("external", "archive", "chevron", *CAT_ICON.values())


def cat_row(deal: dict, en: dict, lang: str, today, ended_label: bool = False) -> str:
    """目录页的一条：图标 + 标题 + 价值 / 门槛 / 截止 + 摘要 + 地区。"""
    is_en = lang == "en"
    raw = (en.get("title") or deal.get("title", "")) if is_en else deal.get("title", "")
    rtag, title = title_parts(raw)
    tag = f'<i>{e(rtag)}</i>' if rtag else ""
    value_now = value_pair(deal, en)[1 if is_en else 0]
    cost = deal.get("cost", "")
    cost_cls = PA_COST.get(cost, "pa-cost--invite")
    cost_label = (COST_EN.get(cost, cost) if is_en else cost)
    highlight = (en.get("highlight") or deal.get("highlight") or "") if is_en else (deal.get("highlight") or "")
    regions = (en.get("regions") or deal.get("regions", "")) if is_en else deal.get("regions", "")
    regions = strip_region_bracket(regions)
    dl = short_deadline(deal, today)[1 if is_en else 0]
    end = parse_date(deal.get("end", ""))
    if ended_label and end:
        dl = ("Ended " + short_date_en(end)) if is_en else (short_date(deal["end"]) + " 结束")
    hot = " is-hot" if end and 0 <= (end - today).days <= EXPIRING_DAYS else ""
    aff, _ = deal_affiliate(deal)
    aff_tag = f'<span class="pa-aff">{e(U["aff_badge"][1 if is_en else 0])}</span>' if aff else ""
    return (
        f'<li><a class="pa-cat__card" href="/{e(deal_path(deal["id"], lang))}" '
        f'aria-label="{e(title)} · {e(value_badge(value_now, lang))}">'
        f'<span class="pa-cat__row">{fav_html(deal, 24, en)}<span class="pa-cat__main">'
        f'<span class="pa-cat__t">{tag}{e(title)}</span>'
        f'<span class="pa-cat__sub"><b class="pa-cat__v" title="{e(value_now)}">{e(value_badge(value_now, lang))}</b>'
        f'<span class="pa-cost {cost_cls}">{e(cost_label)}</span>{aff_tag}{caut_html(deal)}'
        f'<span class="pa-cat__dl{hot}">{e(dl)}</span></span></span></span>'
        f'<span class="pa-cat__snip">{e(highlight)}</span>'
        f'<span class="pa-cat__region">{e(regions)}</span>'
        f"</a></li>"
    )


def is_global_deal(deal: dict) -> bool:
    """全球通用条目：regions 里写了“全球”，或标题以 [全球 开头。"""
    regions = str(deal.get("regions") or "")
    title = str(deal.get("title") or "").lstrip()
    return ("全球" in regions) or title.startswith("[全球")


# 需要本地身份 / 税号 / 高资产门槛才能开的银行类关键词（命中则放银行分区中后段）
BANK_LOCAL_ID_KEYS = (
    "SSN", "ITIN", "美国身份", "美国居民", "英国居民", "本地身份",
    "当地税号", "居民身份", "绿卡", "永居", "高额资产", "资产门槛", "年薪",
    "国籍", "公民", "国民",
)
BANK_LOCAL_ID_NEGATIONS = (
    "无需 SSN", "无需SSN", "不需要 SSN", "不需要SSN", "免 SSN", "免SSN",
    "不需 SSN", "不需SSN", "无需 ITIN", "无需ITIN", "不需要 ITIN", "不需要ITIN",
    "无需美国身份", "不需要美国身份", "无资产门槛", "无需资产",
)


def bank_needs_local_identity(deal: dict) -> bool:
    """US Bank 这类要 SSN / ITIN / 当地身份 / 高资产才开的优惠，普适性低，排到银行分区中部。"""
    text = " ".join(
        str(deal.get(k) or "") for k in ("title", "conditions", "highlight", "risk", "regions")
    )
    for neg in BANK_LOCAL_ID_NEGATIONS:
        text = text.replace(neg, "")
    return any(key in text for key in BANK_LOCAL_ID_KEYS)


def is_backlogged_deal(deal: dict) -> bool:
    """低通过率 / 长期积压的申请类条目：热度不高、几乎没人成功，排到同分类最后。"""
    text = " ".join(
        str(deal.get(k) or "")
        for k in ("title", "conditions", "risk", "highlight", "regions", "url", "source_url")
    ).lower()
    keys = (
        "eu.org", "nic.eu.org", "长期积压", "严重积压", "积压", "审批积压",
        "极难通过", "极难下号", "极低概率", "几乎不下号", "排队数月", "数月排队",
    )
    return any(key in text for key in keys)


# ------------------------------------------------------------ 打分与赞踩
# 一期静态分（Hark 五轮定稿 + 318 条实测）。分数只用于构建时排序，
# 不在页面上显示；详情页只展示由 kyc_level / vowifi 生成的事实标签。
VOTE_ITEMS: dict[str, list[int]] = {}
VOTE_TOTAL = 0

_COST_FACTOR = {
    "真正免费": 1.00,
    "免费试用": 0.85,
    "需要充值": 0.85,
    "需要邀请条件": 0.80,
    "需要交易量": 0.75,
}
_KYC_FACTOR = {"none": 1.00, "cn_ok": 0.95, "cn_ok_extra": 0.80, "foreign_only": 0.50}

# 赞踩的双重门槛：全站有效票数 / 单条票数（口径见 docs/scoring.md）
VOTE_SITE_GATE = 100
VOTE_ITEM_GATE = 10


def _value_points(v: float) -> float:
    if not v or v <= 0:
        return 0.0
    return 40.0 * min(1.0, math.log1p(v) / math.log1p(501))


def scope_factor(deal: dict) -> float:
    """A：权益在哪里用。只对 eSIM / 本地消费类生效，其余分类一律 1.0。

    全球 / 大陆漫游 / 中国大陆区 1.0；港台日韩新马 0.9；其他地区 0.8。
    只认 regions 开头的方括号地区标签，避免正文里的「不支持中国大陆漫游」误判。
    """
    if deal.get("category") != "esim":
        return 1.0
    regions = str(deal.get("regions") or "")
    tag = re.match(r"\[([^\]]+)\]", regions)
    tag = tag.group(1) if tag else regions
    if any(k in tag for k in ("全球", "多区", "中国")) or "大陆漫游" in regions:
        return 1.0
    if any(k in tag for k in ("香港", "澳门", "台湾", "台/", "日", "韩", "新加坡", "马来")):
        return 0.9
    return 0.8


def _days_since(value: str | None, today) -> int | None:
    """距今几天：date（YYYY-MM-DD）与带时分的 ISO 时间戳都认。

    added_at 存的是 "2026-11-21T09:12:00+08:00" 这种完整时间戳，parse_date() 只吃日期，
    以前直接拿它算 Fresh，解析失败 → 恒为 None → Fresh 永远是 0（公式里的新鲜度加成从没生效）。
    """
    d = parse_date(value)
    if d is None:
        text = str(value or "").strip()
        if len(text) > 10:
            try:
                d = datetime.fromisoformat(text).date()
            except ValueError:
                d = None
    return (today - d).days if d else None


def score_deal(deal: dict, today) -> dict:
    """计算一条优惠的静态分与各因子，返回 {S, ...} 供排序与 --explain 使用。"""
    v = value_expected(deal)
    base = 20.0 + _value_points(v) + (15.0 if deal.get("utility") else 0.0)
    a = scope_factor(deal)
    e = _COST_FACTOR.get(deal.get("cost"), 0.85)
    kyc = deal.get("kyc_level")
    g = _KYC_FACTOR.get(kyc, 0.90)
    if kyc not in _KYC_FACTOR:
        print(f"  ! {deal['id']} 未标 kyc_level，按 0.90 计", file=sys.stderr)
    h = 0.40 if is_backlogged_deal(deal) else 1.0
    t = 1.0 if deal.get("verified") is True else 0.85
    age_verified = _days_since(deal.get("last_verified"), today)
    if age_verified is None or age_verified <= 30:
        l = 1.0
    elif age_verified <= 60:
        l = 0.90
    else:
        l = 0.75
    r = 1.0
    end_days = _days_since(deal.get("end"), today)
    if (
        end_days is not None
        and -end_days >= 8
        and -end_days <= 30
        and e >= 0.85
        and g == 1.0
        and h == 1.0
    ):
        r = 1.10
    mult = max(0.2, a * e * g * h * t * l)
    # 赞踩：双重门槛（第七轮定稿）。全站先满 100 票，单条再满 10 票才算数——
    # 只有全站门槛时，一条 1 票的条目也能拿到 ±40 的量级，足以撬动整个分类排序；
    # 单条门槛挡住这种噪音，夹紧到 [-20, +12] 后单条最多只能动一档，翻不了盘。
    vote = 0.0
    up = down = 0
    if VOTE_TOTAL >= VOTE_SITE_GATE:
        up, down = VOTE_ITEMS.get(deal["id"], [0, 0])
        n = up + down
        if n >= VOTE_ITEM_GATE:
            vote = max(-20.0, min(12.0, 40.0 * (up - 0.7 * n) / (n + 10)))
    fresh = 0.0
    if deal.get("status") != "expired":
        added_age = _days_since(deal.get("added_at") or deal.get("added"), today)
        if added_age is not None and added_age < 60:
            fresh = 10.0 * (2 ** (-added_age / 7))
    return {
        "S": base * mult * r + vote + fresh,
        "base": base,
        "V": _value_points(v),
        "U": 15.0 if deal.get("utility") else 0.0,
        "A": a,
        "E": e,
        "G": g,
        "H": h,
        "T": t,
        "L": l,
        "R": r,
        "mult": mult,
        "vote": vote,
        "fresh": fresh,
    }


def provider_key(deal: dict) -> str:
    """多样性护栏用的服务商键：手工 provider 优先，否则按域名归一化。"""
    if deal.get("provider"):
        return str(deal["provider"]).strip().lower()
    domain = str(deal.get("domain") or "").strip().lower()
    domain = domain.removeprefix("www.")
    if domain:
        parts = domain.split(".")
        # co.uk / com.cn / com.au 这类二级公共后缀保留三段
        if len(parts) >= 3 and parts[-2] in {"co", "com", "org", "net", "gov", "edu", "ac"}:
            return ".".join(parts[-3:])
        return ".".join(parts[-2:])
    brand = re.sub(r"[^a-z0-9]+", "", str(deal.get("brand") or "").lower())
    return brand or deal["id"]


def diversity_guard(ordered: list[dict]) -> list[dict]:
    """每个分类前 10 条同一服务商最多 2 条，超出的顺延到第 11 位起。"""
    top: list[dict] = []
    deferred: list[dict] = []
    seen: Counter[str] = Counter()
    idx = 0
    while idx < len(ordered) and len(top) < 10:
        deal = ordered[idx]
        idx += 1
        key = provider_key(deal)
        if seen[key] >= 2:
            deferred.append(deal)
            continue
        seen[key] += 1
        top.append(deal)
    return top + deferred + ordered[idx:]


def kyc_fact(deal: dict, is_en: bool) -> str:
    """详情页事实标签：由 kyc_level 生成，带一句具体卡点。"""
    level = deal.get("kyc_level")
    labels = {
        "none": ("免 KYC", "No KYC"),
        "cn_ok": ("大陆证件可 KYC", "Mainland ID accepted"),
        "cn_ok_extra": ("大陆证件 + 海外条件", "Mainland ID + overseas requirement"),
        "foreign_only": ("需当地身份/居留", "Local ID or residence required"),
    }
    zh, en = labels.get(level, ("未标定", "Not labelled"))
    text = en if is_en else zh
    note = deal.get("kyc_note")
    if note and not is_en:
        text += f"（{note}）"
    return text


def kyc_short(deal: dict, is_en: bool) -> str:
    """KYC 一级门槛的短标签（不带 kyc_note 括号，供表格与结论卡用）。"""
    labels = {
        "none": ("免 KYC", "No KYC"),
        "cn_ok": ("大陆证件可 KYC", "Mainland ID accepted"),
        "cn_ok_extra": ("大陆证件 + 海外条件", "Mainland ID + overseas condition"),
        "foreign_only": ("需当地身份/居留", "Local ID or residence"),
    }
    zh, en = labels.get(deal.get("kyc_level"), ("未标定", "Not labelled"))
    return en if is_en else zh


def gate_fact(deal: dict, is_en: bool) -> str:
    """「谁能办」一句话：KYC 一级 + 身份资料 + 居住要求（+ 入金要求）。

    与详情页「参与资格」同一批字段，只是压成一行：先用 kyc_level，再把非默认的
    identity / residency / funding 接在后面；「无需身份资料 / 无居住要求」这类空值
    不占位（只留 KYC 一级就够读）。
    """
    from eligibility import FUNDING_LABELS, IDENTITY_LABELS, RESIDENCY_LABELS, DEFAULTS

    bits = [kyc_short(deal, is_en)]
    identity = deal.get("identity_requirement") or DEFAULTS["identity_requirement"]
    if identity not in ("email", "none", DEFAULTS["identity_requirement"]):
        zh, en = IDENTITY_LABELS.get(identity, (identity, identity))
        bits.append(en if is_en else zh)
    residency = deal.get("residency_requirement") or DEFAULTS["residency_requirement"]
    if residency not in ("none", DEFAULTS["residency_requirement"]):
        zh, en = RESIDENCY_LABELS.get(residency, (residency, residency))
        bits.append(en if is_en else zh)
    funding = deal.get("funding_requirement") or DEFAULTS["funding_requirement"]
    if funding not in ("none", DEFAULTS["funding_requirement"]):
        zh, en = FUNDING_LABELS.get(funding, (funding, funding))
        bits.append(en if is_en else zh)
    return " · ".join(x for x in bits if x)


def region_brief(deal: dict, en: dict, is_en: bool, limit: int = 34) -> str:
    """地区字段的短句：只取第一个分号前的地理范围，太长就收尾（结论卡用）。

    `regions` 里允许带一句开户 / 参与条件；结论卡只要「哪个区、限什么」，
    整段条件留给下面的「参与资格」与「活动说明」。
    """
    text = str(((en.get("regions") if is_en else deal.get("regions")) or "")).strip()
    if not text:
        return ""
    text = re.split(r"[；;]", text)[0].strip()
    if len(text) > limit:
        text = text[:limit].rstrip(" ，,、：:") + "…"
    return text


def deadline_brief(deal: dict, today, is_en: bool) -> str:
    """对比表用：具体的截止日 + 剩余天数（而不是只有「剩 N 天」）。"""
    end = parse_date(deal.get("end"))
    if not end:
        return ui("ongoing")
    day = short_date_en(end) if is_en else short_date(deal["end"])
    left = (end - today).days
    if left < 0:
        return ui("dp_deadline_ended", d=day)
    if left == 0:
        return ui("ends_today")
    if left == 1:
        return ui("ends_tomorrow")
    return f"{day}（{ui('dp_deadline_left', n=left)}）" if not is_en else f"{day} ({ui('dp_deadline_left', n=left)})"


def _yn3(value: object, is_en: bool) -> str:
    """三态：True / False / unknown（缺省也算 unknown）。"""
    if value is True:
        return "Yes" if is_en else "可"
    if value is False:
        return "No" if is_en else "不可"
    return "Unconfirmed" if is_en else "未确认"


def _kyc3(value: object, is_en: bool) -> str:
    """当地实名三态：需要 / 不需要 / 未确认。"""
    if value is True:
        return "Required" if is_en else "需要"
    if value is False:
        return "Not required" if is_en else "不需要"
    return "Unconfirmed" if is_en else "未确认"


def esim_comm_facts(deal: dict, is_en: bool) -> list[tuple[str, str]]:
    """eSIM 详情页的 8 项通信参数（号码 / 大陆漫游 / 大陆收短信 / 保号 /
    年成本 / 开通方式 / 当地实名，VoWiFi 另由 vowifi_fact 出）。

    字段由 2026-11-21 的官网与实测核对写入 data/deals.json；缺字段的条目
    直接不出行，不猜值。
    """
    if not deal.get("has_number"):
        return []
    rows: list[tuple[str, str]] = []
    prefix = deal.get("phone_number") or ""
    if is_en:
        # 英文页用 phone_number_en；数据里没给时只取号码本身的 ASCII 前缀
        # （「+44（英国本地号，10 位）」→「+44」），中文说明一律不印到英文页。
        prefix_en = (deal.get("phone_number_en") or "").strip()
        if not prefix_en:
            prefix_en = re.split(r"[^\x00-\x7f]+", prefix)[0].strip()
        rows.append(("Number", f"Real {prefix_en} number" if prefix_en else "Yes"))
    else:
        rows.append(("号码", f"{prefix} 真号" if prefix else "有"))
    rows.append(("大陆漫游" if not is_en else "Roam in China", _yn3(deal.get("cn_roaming"), is_en)))
    rows.append(("大陆收短信" if not is_en else "Free SMS in China", _yn3(deal.get("free_sms_roam"), is_en)))
    rows.append(("长期保号" if not is_en else "Keep number", _yn3(deal.get("long_term_keep"), is_en)))
    cost = deal.get("annual_keep_cost_en" if is_en else "annual_keep_cost")
    if cost:
        rows.append(("年保号成本" if not is_en else "Yearly cost", cost))
    mode = deal.get("online_activation")
    modes = {
        "cloud": ("云开（线上）", "Online"),
        "partial": ("部分线上", "Partly online"),
        "on_site": ("需到店", "In store"),
        "on_arrival": ("需落地", "On arrival"),
    }
    if mode in modes:
        rows.append(("开通方式" if not is_en else "Activation", modes[mode][1 if is_en else 0]))
    rows.append(("当地实名" if not is_en else "Local KYC", _kyc3(deal.get("local_kyc"), is_en)))
    euicc = deal.get("euicc_compat")
    euicc_labels = {
        "works": ("可写入", "Works"),
        "partial": ("写入不兼容", "Writes but fails"),
        "blocked": ("会被拒", "Blocked"),
        "whitelist": ("需 EID 白名单", "EID whitelist"),
        "unknown": ("未确认", "Unconfirmed"),
    }
    if euicc in euicc_labels:
        rows.append(("实体 eUICC" if not is_en else "3rd-party eUICC", euicc_labels[euicc][1 if is_en else 0]))
    return rows


def vowifi_fact(deal: dict, is_en: bool) -> str:
    level = deal.get("vowifi")
    labels = {
        "true": ("运营商支持 VoWiFi", "Carrier VoWiFi supported"),
        "false": ("不支持 VoWiFi", "No carrier VoWiFi"),
        "unknown": ("VoWiFi 未确认", "VoWiFi unconfirmed"),
    }
    if level not in labels:
        return ""
    text = labels[level][1 if is_en else 0]
    note = deal.get("vowifi_note_en" if is_en else "vowifi_note")
    if note:
        text += f" ({note})" if is_en else f"（{note}）"
    return text


SECT_KEYWORDS: dict[str, tuple[str, ...]] = {
    # 关键词一律小写比；命中任一即算该小节。结构化的判定（free / ending / euicc）在 sect_match 里。
    "student": ("学生", "校园", "学籍", "在读", "教师", "老师", "student", "school", "campus",
                "edu", "university", "scholarship"),
    "coding": ("编程", "代码", "cursor", "copilot", "devin", "claude code", "windsurf", "codeium",
               "coding", "智能体", "replit", "composer"),
    "deposit": ("充值", "入金", "邀请", "返佣", "年付", "邀请码", "referral", "deposit"),
    "signup": ("开户", "支票", "储蓄", "checking", "savings", "sign-up", "signup", "新户"),
    "ucard": ("u 卡", "u卡", "虚拟卡", "借记卡", "virtual card", "debit", "预付卡", "预付"),
    "remit": ("汇款", "转账", "remit", "sendwave", "wise", "taptap", "transfergo", "收款"),
    "always": ("永久免费", "always free", "always-free", "free tier", "免费套餐", "免费实例", "永久额度"),
    "credits": ("体验金", "试用金", "试用额度", "抵扣金", "credits", "trial credit", "赠金", "startup"),
    "hosting": ("vps", "主机", "黑五", "hosting", "服务器", "kvm", "独服", "年付", "bandwagon", "搬瓦工"),
    "domain": ("域名", "domain", "cdn", "对象存储", "object storage", "s3", "dns", "ssl", "证书"),
    "exchange": ("交易所", "exchange", "新人", "注册奖", "返佣", "binance", "okx", "bybit", "bitget",
                 "gate", "coinbase", "kraken", "htx", "mexc"),
    "airdrop": ("空投", "airdrop", "积分", "points", "任务", "quest", "testnet", "测试网", "快照"),
    "trading": ("交易赛", "模拟盘", "合约", "trading", "交易量", "比赛", "竞赛", "做市"),
    "developer": ("开发者", "developer", "github", "开源", "open source", "api", "sdk", "hackathon",
                  "devkit", "gitlab"),
    "subscription": ("订阅", "subscription", "年付", "黑五", "折扣", "优惠码", "coupon", "promo", " off"),
    "destinations": ("美国", "日本", "欧洲", "英国", "韩国", "泰国", "东南亚", "越南", "土耳其", "希腊",
                     "usa", "japan", "europe", "uk", "thailand"),
    "china": ("中国大陆", "大陆", "中国区", "中国内地", "mainland china"),
}


def _deal_text(deal: dict) -> str:
    return " ".join(
        str(deal.get(k) or "")
        for k in ("title", "brand", "highlight", "conditions", "content", "regions", "value")
    ).lower()


def sect_match(key: str, deal: dict, today) -> bool:
    """分类页 H2 小节归类。结构化字段优先（真的免费 / 将近截止 / eUICC 兼容），其余看关键词。"""
    if key == "free":
        return deal.get("cost") == "真正免费"
    if key == "ending":
        end = parse_date(deal.get("end", ""))
        return bool(end) and 0 <= (end - today).days <= 30
    if key == "euicc":
        return deal.get("euicc_compat") in ("works", "partial", "blocked", "whitelist")
    words = SECT_KEYWORDS.get(key)
    if not words:
        return False
    text = _deal_text(deal)
    return any(w in text for w in words)


def split_cat_sections(slug: str, deals: list[dict], today) -> list[tuple[dict, list[dict]]]:
    """按 CAT_SECTIONS 的顺序把条目分到各 H2 小节：一条只进第一个命中的小节，
    没命中的落到 "more"。空小节不渲染（不输出空 H2）。条目一条不丢：
    定义里没写 more 的分类，剩下的一律挂在最后一节。"""
    meta = CAT_SECTIONS.get(slug) or []
    if not meta:
        return []
    buckets: dict[str, list[dict]] = {str(m["key"]): [] for m in meta}
    rest: list[dict] = []
    for deal in deals:
        for m in meta:
            k = str(m["key"])
            if k == "more":
                continue
            if sect_match(k, deal, today):
                buckets[k].append(deal)
                break
        else:
            rest.append(deal)
    if "more" in buckets:
        buckets["more"] = rest
    elif rest:
        buckets[str(meta[-1]["key"])].extend(rest)
    return [(m, buckets[str(m["key"])]) for m in meta if buckets.get(str(m["key"]))]


def order_category_deals(deals: list[dict], slug: str, today=None) -> list[dict]:
    """分类列表排序：静态打分 S 降序（口径见 docs/scoring.md），再做服务商多样性护栏。

    一期静态分（318 条实测标定）：
      S = (20 + V + 15·U) × max(0.2, A × E × G × H × T × L) × R_t + Vote + Fresh
    排序键 (-round(S,1), -value_expected, -added_at, id)；每个分类前 10 条同一
    服务商最多 2 条，超出的顺延到第 11 位起。Vote 由快照提供，全站满 100 票且单条满
    10 票才生效（双重门槛，见 docs/scoring.md），所以现在恒为 0。
    """
    today = today or today_local()
    scored = [(score_deal(d, today), d) for d in deals]
    # 四段稳定排序，等价于元组键 (-S, -value_expected, -added_at, id)
    scored.sort(key=lambda pair: pair[1]["id"])
    scored.sort(
        key=lambda pair: str(pair[1].get("added_at") or pair[1].get("added") or ""),
        reverse=True,
    )
    scored.sort(key=lambda pair: value_expected(pair[1]), reverse=True)
    scored.sort(key=lambda pair: round(pair[0]["S"], 1), reverse=True)
    return diversity_guard([d for _, d in scored])


def render_category_page(
    slug: str, cat_deals: list[dict], expired_n: int, en_map: dict, today, lang: str
) -> str:
    """一个分区的目录页：刊头 + 按子主题分节的全部在效条目 + 常见问题 + 其他分区。"""
    set_lang(lang)
    is_en = lang == "en"
    pick = 1 if is_en else 0
    meta = CATEGORY_PAGE[slug]
    h1 = meta["h1"][pick]
    seo_title = meta["title"][pick]
    lead = meta["lead"][pick]
    desc = meta["desc"][pick]

    site_name = "nyl星图"
    home = "/en/" if is_en else "/"
    canon = cat_url(slug, lang)
    other_lang = "zh" if is_en else "en"
    switch_href = "/" + cat_path(slug, other_lang)
    switch_lang = "zh-CN" if is_en else "en"
    switch_aria = ui("cat_switch_aria_zh") if is_en else ui("cat_switch_aria")

    lastmod = max((lastmod_of(d, today.isoformat()) for d in cat_deals), default=today.isoformat())

    sections_html = []
    for sec, sec_deals in (split_cat_sections(slug, cat_deals, today) if cat_deals else []):
        sec_rows = "".join(cat_row(d, en_map.get(d["id"], {}), lang, today) for d in sec_deals)
        sections_html.append(
            '<section class="pa-cat__sec">'
            f'<h2 class="pa-cat__h2">{e(sec["h2"][pick])}<span class="pa-cat__n" aria-hidden="true">{len(sec_deals)}</span></h2>'
            f'<p class="pa-cat__h2lead">{e(sec["lead"][pick])}</p>'
            f'<ul class="pa-cat__list">{sec_rows}</ul></section>'
        )
    if not sections_html:
        sections_html.append(f'<p class="pa-cat__empty">{ui("cat_empty")}</p>')

    faq_nodes = []
    faq_html = ""
    faqs = CAT_FAQ.get(slug) or []
    if faqs:
        dt_dd = "".join(f'<dt>{e(item["q"][pick])}</dt><dd>{e(item["a"][pick])}</dd>' for item in faqs)
        faq_html = f'<section class="pa-cat__faq"><h2>{ui("cat_faq_h2")}</h2><dl>{dt_dd}</dl></section>'
        faq_nodes.append({
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "@id": canon + "#faq",
            "url": canon,
            "inLanguage": "en" if is_en else "zh-CN",
            "isPartOf": {"@type": "WebSite", "@id": SITE_WEB_ID},
            "mainEntity": [
                {"@type": "Question", "name": item["q"][pick],
                 "acceptedAnswer": {"@type": "Answer", "text": item["a"][pick]}}
                for item in faqs
            ],
        })

    latest_html = ""
    newest = sorted(cat_deals, key=lambda d: str(d.get("added_at") or d.get("added") or ""), reverse=True)[:3]
    if newest:
        lis = []
        for d in newest:
            raw_t = (en_map.get(d["id"], {}).get("title") or d.get("title", "")) if is_en else d.get("title", "")
            _, t_text = title_parts(raw_t)
            lis.append(
                f'<li><a href="/{e(deal_path(d["id"], lang))}">'
                f'<span>{e(t_text)}</span><span class="d">{e(added_day(d, today))}</span></a></li>'
            )
        latest_html = (
            f'<section class="pa-cat__latest"><h2>{ui("cat_latest_h2")}</h2>'
            f'<p class="pa-cat__h2lead">{ui("cat_latest_note")}</p>'
            f'<ul>{"".join(lis)}</ul></section>'
        )

    chips = []
    for other_slug, other_meta in CAT_META.items():
        if other_slug == slug:
            continue
        label = CAT_EN.get(other_slug, (other_meta["label"], ""))[0] if is_en else other_meta["label"]
        chips.append(f'<a class="pa-cat__chip" href="/{e(cat_path(other_slug, lang))}"><span>{e(label)}</span></a>')

    archive_line = ""
    if expired_n:
        archive_line = (
            f'<p class="pa-cat__arch">{icon("archive")}<span>{ui("cat_archive_note", n=expired_n)}</span>'
            f'<a href="/{e(archive_path(lang))}">{ui("cat_archive_link")}</a></p>'
        )

    items = []
    for i, deal in enumerate(cat_deals, start=1):
        en = en_map.get(deal["id"], {})
        name = (en.get("title") or deal.get("title", "")) if is_en else deal.get("title", "")
        _, name = title_parts(name)
        items.append({"@type": "ListItem", "position": i, "name": name, "url": deal_url(deal["id"], lang)})

    ld = json.dumps(
        [
            {
                "@context": "https://schema.org",
                "@type": "CollectionPage",
                "@id": canon + "#webpage",
                "url": canon,
                "name": seo_title,
                "description": desc,
                "inLanguage": "en" if is_en else "zh-CN",
                "isPartOf": {"@type": "WebSite", "@id": SITE_WEB_ID},
                "breadcrumb": {"@id": canon + "#breadcrumb"},
                "mainEntity": {"@id": canon + "#itemlist"},
                "dateModified": lastmod,
            },
            {
                "@context": "https://schema.org",
                "@type": "BreadcrumbList",
                "@id": canon + "#breadcrumb",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": ui("dp_crumb_home"),
                     "item": SITE_URL + ("en/" if is_en else "")},
                    {"@type": "ListItem", "position": 2, "name": h1, "item": canon},
                ],
            },
            {
                "@context": "https://schema.org",
                "@type": "ItemList",
                "@id": canon + "#itemlist",
                "name": h1,
                "numberOfItems": len(cat_deals),
                "itemListElement": items,
            },
            *faq_nodes,
        ],
        ensure_ascii=False,
        indent=2,
    ).replace("</", "<\\/")

    icons = ("archive", "chevron", "check", "external", "copy", "warn", "search")
    return f"""{pa_head(lang=lang, title=seo_title, desc=desc, canonical=canon,
        alt_zh=cat_url(slug, "zh"), alt_en=cat_url(slug, "en"), keywords=slug, jsonld=ld,
        image=OG_IMAGE_EN if is_en else OG_IMAGE, image_alt=h1, og_title=seo_title,
        og_desc=desc, extra_css=True, today=today)}
<body class="pa-cat">
<a class="pa-skip" href="#pa-main">{ui('skip_link')}</a>
{sprite_svg(icons)}
{pa_header(lang, home, switch_href, switch_lang, switch_aria)}
<main id="pa-main" tabindex="-1">
  <div class="pa-cat__wrap">
    <nav class="pa-crumbs" {al(*U['dp_crumb_aria'])}>
      <a href="{home}">{ui('dp_crumb_home')}</a><span class="pa-crumbs__sep" aria-hidden="true">/</span>
      <span class="pa-crumbs__cur">{e(h1)}</span>
    </nav>
    <header class="pa-cat__head">
      <p class="pa-cat__kicker">{ui('cat_kicker')}</p>
      <h1 class="pa-cat__h1">{e(h1)}</h1>
      <p class="pa-cat__meta"><span>{ui('cat_count', n=len(cat_deals))}</span><span aria-hidden="true">·</span><span>{ui('cat_sort_note')}</span><span aria-hidden="true">·</span><a class="pa-cat__cmp" href="/{e(compare_path(lang))}#cmp-{e(slug)}">{ui('cat_compare_link')} →</a></p>
      <p class="pa-cat__lead">{e(lead)}</p>
    </header>
    {''.join(sections_html)}
    {archive_line}
    {faq_html}
    {latest_html}
    <nav class="pa-cat__sw" aria-label="{e(ui('cat_aria'))}">
      <h2>{ui('cat_other')}</h2>
      <div class="pa-cat__chips">{''.join(chips)}</div>
      <a class="pa-cat__home" href="{home}">{ui('cat_all_home')} →</a>
    </nav>
  </div>
</main>
{pa_footer(lang, today)}
{DP_FAV_JS}
<script src="/assets/js/consent.js?v={asset_ver('assets/js/consent.js')}" defer></script>
</body>
</html>
"""


def write_category_pages(deals: list[dict], en_map: dict, today) -> int:
    """重建 category/ 与 en/category/：先整目录删掉，再按 6 个分类各写中英两份。"""
    for base in (CATEGORY_DIR, CATEGORY_DIR_EN):
        if base.exists():
            shutil.rmtree(base)
        base.mkdir(parents=True, exist_ok=True)

    count = 0
    for slug in CAT_META:
        cat_deals = [d for d in deals if d.get("category") == slug and d.get("status") != "expired"]
        # 高价值在前；同一价值档里新收录的在前；AI 分类再让全球通用排在地区分服之前
        cat_deals = order_category_deals(cat_deals, slug, today)
        expired_n = len([d for d in deals if d.get("category") == slug and d.get("status") == "expired"])
        for lang, base in (("zh", CATEGORY_DIR), ("en", CATEGORY_DIR_EN)):
            out = base / slug / "index.html"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(
                compact_html(render_category_page(slug, cat_deals, expired_n, en_map, today, lang)),
                encoding="utf-8",
            )
            count += 1
    return count


# ------------------------------------------------- 归档列表页 /archive/ 与 /en/archive/
# 全部已结束条目一页列完（按截止时间倒序），给首页归档区、分类页「查看归档」
# 以及「已结束活动档案」这类搜索一个真正的落地页，而不是只回首页锚点。
# 版式与分类页完全一致：同一个 .dp/.cat 壳、同一套 style.min.css + detail.min.css、
# 同一种不可展开的 cat-list / cat-card（点卡片直接进 /d/<id>/ 详情页）。
def render_archive_page(archived: list[dict], en_map: dict, today, lang: str) -> str:
    """归档页：全部已结束条目，按截止日倒序，点一条进它的独立页。"""
    set_lang(lang)
    is_en = lang == "en"
    pick = 1 if is_en else 0
    n = len(archived)
    seo_title = U["archive_title"][pick]
    h1 = U["archive_h1"][pick]
    lead = U["archive_lead"][pick].format(n=n)
    desc = U["archive_desc"][pick]

    home = "/en/" if is_en else "/"
    canon = archive_url(lang)
    other_lang = "zh" if is_en else "en"
    switch_href = "/" + archive_path(other_lang)
    switch_lang = "zh-CN" if is_en else "en"
    switch_aria = ui("archive_switch_aria_zh") if is_en else ui("archive_switch_aria")
    lastmod = max((lastmod_of(d, today.isoformat()) for d in archived), default=today.isoformat())

    rows = "".join(cat_row(d, en_map.get(d["id"], {}), lang, today, ended_label=True) for d in archived)
    if not rows:
        rows = f'<li class="pa-cat__empty">{ui("cat_empty")}</li>'

    chips = []
    for slug, meta in CAT_META.items():
        label = CAT_EN.get(slug, (meta["label"], ""))[0] if is_en else meta["label"]
        chips.append(f'<a class="pa-cat__chip" href="/{e(cat_path(slug, lang))}"><span>{e(label)}</span></a>')

    items = []
    for i, deal in enumerate(archived, start=1):
        en = en_map.get(deal["id"], {})
        name = (en.get("title") or deal.get("title", "")) if is_en else deal.get("title", "")
        _, name = title_parts(name)
        items.append({"@type": "ListItem", "position": i, "name": name, "url": deal_url(deal["id"], lang)})

    ld = json.dumps(
        [
            {
                "@context": "https://schema.org",
                "@type": "CollectionPage",
                "@id": canon + "#webpage",
                "url": canon,
                "name": seo_title,
                "description": desc,
                "inLanguage": "en" if is_en else "zh-CN",
                "isPartOf": {"@type": "WebSite", "@id": SITE_WEB_ID},
                "breadcrumb": {"@id": canon + "#breadcrumb"},
                "mainEntity": {"@id": canon + "#itemlist"},
                "dateModified": lastmod,
            },
            {
                "@context": "https://schema.org",
                "@type": "BreadcrumbList",
                "@id": canon + "#breadcrumb",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": ui("dp_crumb_home"),
                     "item": SITE_URL + ("en/" if is_en else "")},
                    {"@type": "ListItem", "position": 2, "name": h1, "item": canon},
                ],
            },
            {
                "@context": "https://schema.org",
                "@type": "ItemList",
                "@id": canon + "#itemlist",
                "name": h1,
                "numberOfItems": n,
                "itemListElement": items,
            },
        ],
        ensure_ascii=False,
        indent=2,
    ).replace("</", "<\\/")

    icons = ("archive", "chevron", "check", "external", "copy", "warn", "search")
    return f"""{pa_head(lang=lang, title=seo_title, desc=desc, canonical=canon,
        alt_zh=archive_url("zh"), alt_en=archive_url("en"), keywords="legal", jsonld=ld,
        image=OG_IMAGE_EN if is_en else OG_IMAGE, image_alt=h1, og_title=seo_title,
        og_desc=desc, extra_css=True, today=today)}
<body class="pa-arch">
<a class="pa-skip" href="#pa-main">{ui('skip_link')}</a>
{sprite_svg(icons)}
{pa_header(lang, home, switch_href, switch_lang, switch_aria)}
<main id="pa-main" tabindex="-1">
  <div class="pa-cat__wrap">
    <nav class="pa-crumbs" {al(*U['dp_crumb_aria'])}>
      <a href="{home}">{ui('dp_crumb_home')}</a><span class="pa-crumbs__sep" aria-hidden="true">/</span>
      <span class="pa-crumbs__cur">{e(h1)}</span>
    </nav>
    <header class="pa-cat__head">
      <p class="pa-cat__kicker">{ui('archive_kicker')}</p>
      <h1 class="pa-cat__h1">{e(h1)}</h1>
      <p class="pa-cat__meta"><span>{ui('archive_count', n=n)}</span><span aria-hidden="true">·</span><span>{ui('archive_sort_note')}</span></p>
      <p class="pa-cat__lead">{e(lead)}</p>
    </header>
    <section class="pa-cat__sec">
      <ul class="pa-cat__list">{rows}</ul>
    </section>
    <nav class="pa-cat__sw" aria-label="{e(ui('cat_aria'))}">
      <h2>{ui('cat_other')}</h2>
      <div class="pa-cat__chips">{''.join(chips)}</div>
      <a class="pa-cat__home" href="{home}">{ui('archive_home_link')} →</a>
    </nav>
  </div>
</main>
{pa_footer(lang, today)}
{DP_FAV_JS}
<script src="/assets/js/consent.js?v={asset_ver('assets/js/consent.js')}" defer></script>
</body>
</html>
"""


def write_archive_pages(deals: list[dict], en_map: dict, today) -> int:
    """重建 archive/ 与 en/archive/：全部已结束条目，按截止时间倒序（无截止日用收录时间）。"""
    archived = [d for d in deals if d.get("status") == "expired"]
    archived.sort(key=lambda d: (d.get("end") or d.get("added_at") or d.get("added") or ""), reverse=True)
    count = 0
    for lang, base in (("zh", ARCHIVE_DIR), ("en", ARCHIVE_DIR_EN)):
        out = base / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            compact_html(render_archive_page(archived, en_map, today, lang)),
            encoding="utf-8",
        )
        count += 1
    return count


# ---------------------------------------------------------------- 场景专辑
# 每条专辑只靠 deals.json 的既有字段筛（规则 = collection_match），不手工点名条目。
# 数据变了专辑跟着变，页面上的「N 条」永远等于列表长度。
COLLECTION_DIR = ROOT / "collections"
COLLECTION_DIR_EN = ROOT / "en" / "collections"
COMPARE_DIR = ROOT / "compare"
COMPARE_DIR_EN = ROOT / "en" / "compare"
COMPARE_ROWS = 12          # 每个分区对比表取可预期价值最高的前 12 条
FEED_ITEMS = 50            # 订阅源条数


def _deal_blob(deal: dict) -> str:
    return " ".join(str(deal.get(k) or "") for k in ("title", "content", "conditions", "highlight", "url", "source"))


def collection_match(slug: str, deal: dict, today) -> bool:
    """专辑筛选：只认真实字段，不做人工白名单。已归档条目一律不进专辑。"""
    if deal.get("status") == "expired":
        return False
    cat = deal.get("category")
    cost = deal.get("cost")
    val = value_expected(deal)
    if slug == "free-zero":
        return (
            cost == "真正免费"
            and deal.get("kyc_level") == "none"
            and deal.get("funding_requirement") in (None, "none")
            and deal.get("residency_requirement") in (None, "none")
            and deal.get("phone_requirement") in (None, "none")
            and deal.get("identity_requirement") in (None, "none", "email")
        )
    if slug == "china-ok":
        return deal.get("kyc_level") in ("cn_ok", "cn_ok_extra")
    if slug == "high-value":
        return val >= 100
    if slug == "closing-30d":
        end = parse_date(deal.get("end"))
        return bool(end) and 0 <= (end - today).days <= CLOSING_WINDOW_DAYS
    if slug == "esim-free":
        return cat == "esim" and cost in ("真正免费", "免费试用")
    if slug == "cloud-always-free":
        return cat == "cloud" and cost == "真正免费"
    if slug == "ai-credits":
        return cat == "ai" and cost in ("真正免费", "免费试用") and val > 0
    if slug == "student":
        blob = _deal_blob(deal).lower()
        return (
            deal.get("identity_requirement") == "student"
            or "学生" in blob or "教育" in blob
            or "edu" in blob or "student" in blob
        )
    if slug == "no-card":
        return cost == "真正免费" and deal.get("funding_requirement") in (None, "none")
    if slug == "crypto-signup":
        return cat == "crypto" and val > 0
    if slug == "bank-bonus":
        return cat == "bank" and cost == "需要充值" and val >= 100
    if slug == "new-week":
        added = parse_date(added_date(deal))
        return bool(added) and 0 <= (today - added).days <= 7
    return False


def collection_deals(slug: str, deals: list[dict], today) -> list[dict]:
    """专辑里的条目与排序：默认按可预期价值，截止专辑按日期，新收录按入库时间。"""
    pool = [d for d in deals if collection_match(slug, d, today)]
    if slug == "closing-30d":
        pool.sort(key=lambda d: (str(d.get("end") or ""), -value_expected(d)))
    elif slug == "new-week":
        pool.sort(key=lambda d: str(d.get("added_at") or d.get("added") or ""), reverse=True)
    else:
        pool.sort(key=lambda d: (-value_expected(d), str(d.get("added_at") or ""), str(d.get("id"))))
    return pool


def collection_sort_note(slug: str) -> str:
    if slug == "closing-30d":
        return ui("coll_sort_end")
    if slug == "new-week":
        return ui("coll_sort_new")
    return ui("coll_sort_value")


def render_collection_page(slug: str, items: list[dict], en_map: dict, today, lang: str) -> str:
    """一个场景专辑：刊头 + 全部符合条件的条目 + 其他专辑入口 + 对比页入口。"""
    set_lang(lang)
    is_en = lang == "en"
    pick = 1 if is_en else 0
    meta = COLLECTION_BY_SLUG[slug]
    h1 = meta["h1"][pick]
    seo_title = meta["title"][pick]
    lead = meta["lead"][pick]
    desc = meta["desc"][pick]
    home = "/en/" if is_en else "/"
    canon = collection_url(slug, lang)
    other_lang = "zh" if is_en else "en"
    switch_href = "/" + collection_path(slug, other_lang)
    switch_lang = "zh-CN" if is_en else "en"
    switch_aria = ui("coll_switch_aria_zh") if is_en else ui("coll_switch_aria")

    rows = "".join(cat_row(d, en_map.get(d["id"], {}), lang, today) for d in items)
    if not rows:
        rows = f'<p class="pa-cat__empty">{ui("cat_empty")}</p>'

    chips = []
    for other in COLLECTIONS:
        if other["slug"] == slug:
            continue
        chips.append(
            f'<a class="pa-cat__chip" href="/{e(collection_path(other["slug"], lang))}">'
            f'<span>{e(other["short"][pick])}</span></a>'
        )

    items_ld = []
    for i, deal in enumerate(items, start=1):
        en = en_map.get(deal["id"], {})
        name = (en.get("title") or deal.get("title", "")) if is_en else deal.get("title", "")
        _, name = title_parts(name)
        items_ld.append({"@type": "ListItem", "position": i, "name": name,
                         "url": deal_url(deal["id"], lang)})
    lastmod = max((lastmod_of(d, today.isoformat()) for d in items), default=today.isoformat())
    ld = json.dumps([
        {"@context": "https://schema.org", "@type": "CollectionPage",
         "@id": canon + "#webpage", "url": canon, "name": seo_title, "description": desc,
         "inLanguage": "en" if is_en else "zh-CN", "isPartOf": {"@type": "WebSite", "@id": SITE_WEB_ID},
         "breadcrumb": {"@id": canon + "#breadcrumb"}, "mainEntity": {"@id": canon + "#itemlist"},
         "dateModified": lastmod},
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "@id": canon + "#breadcrumb",
         "itemListElement": [
             {"@type": "ListItem", "position": 1, "name": ui("dp_crumb_home"),
              "item": SITE_URL + ("en/" if is_en else "")},
             {"@type": "ListItem", "position": 2, "name": ui("home_coll_kicker"),
              "item": collections_url(lang)},
             {"@type": "ListItem", "position": 3, "name": h1, "item": canon},
         ]},
        {"@context": "https://schema.org", "@type": "ItemList", "@id": canon + "#itemlist",
         "name": h1, "numberOfItems": len(items), "itemListElement": items_ld},
    ], ensure_ascii=False, indent=2).replace("</", "<\\/")

    icons = ("archive", "chevron", "check", "external", "copy", "warn", "search")
    return f"""{pa_head(lang=lang, title=seo_title, desc=desc, canonical=canon,
        alt_zh=collection_url(slug, "zh"), alt_en=collection_url(slug, "en"),
        keywords="legal", jsonld=ld, image=OG_IMAGE_EN if is_en else OG_IMAGE,
        image_alt=h1, og_title=seo_title, og_desc=desc, extra_css=True, today=today)}
<body class="pa-cat">
<a class="pa-skip" href="#pa-main">{ui('skip_link')}</a>
{sprite_svg(icons)}
{pa_header(lang, home, switch_href, switch_lang, switch_aria)}
<main id="pa-main" tabindex="-1">
  <div class="pa-cat__wrap">
    <nav class="pa-crumbs" {al(*U['dp_crumb_aria'])}>
      <a href="{home}">{ui('dp_crumb_home')}</a><span class="pa-crumbs__sep" aria-hidden="true">/</span>
      <a href="/{e(collections_path(lang))}">{ui('home_coll_kicker')}</a><span class="pa-crumbs__sep" aria-hidden="true">/</span>
      <span class="pa-crumbs__cur">{e(h1)}</span>
    </nav>
    <header class="pa-cat__head">
      <p class="pa-cat__kicker">{ui('coll_kicker')}</p>
      <h1 class="pa-cat__h1">{e(h1)}</h1>
      <p class="pa-cat__meta"><span>{ui('coll_count', n=len(items))}</span><span aria-hidden="true">·</span><span>{e(collection_sort_note(slug))}</span></p>
      <p class="pa-cat__lead">{e(lead)}</p>
    </header>
    <section class="pa-cat__sec">
      <h2 class="pa-sr">{ui('coll_deals_in', n=len(items))}</h2>
      <ul class="pa-cat__list">{rows}</ul>
    </section>
    <nav class="pa-cat__sw" aria-label="{e(ui('cat_aria'))}">
      <h2>{ui('coll_other')}</h2>
      <div class="pa-cat__chips">{''.join(chips)}</div>
      <a class="pa-cat__home" href="/{e(compare_path(lang))}">{ui('coll_compare')} →</a>
      <a class="pa-cat__home" href="/{e(collections_path(lang))}">{ui('home_coll_all')} →</a>
      <a class="pa-cat__home" href="{home}">{ui('coll_home')} →</a>
    </nav>
  </div>
</main>
{pa_footer(lang, today)}
{DP_FAV_JS}
<script src="/assets/js/consent.js?v={asset_ver('assets/js/consent.js')}" defer></script>
</body>
</html>
"""


def render_collections_index(counts: dict[str, int], today, lang: str) -> str:
    """专辑索引：十二张卡片，每张写清筛选口径与本专辑条数。"""
    set_lang(lang)
    is_en = lang == "en"
    pick = 1 if is_en else 0
    home = "/en/" if is_en else "/"
    canon = collections_url(lang)
    other_lang = "zh" if is_en else "en"
    switch_href = "/" + collections_path(other_lang)
    switch_lang = "zh-CN" if is_en else "en"
    switch_aria = ui("coll_switch_aria_zh") if is_en else ui("coll_switch_aria")
    h1 = ui("coll_index_h1")
    seo_title = ui("coll_index_title")
    lead = ui("coll_index_lead")
    desc = ui("coll_index_desc")

    cards = []
    for item in COLLECTIONS:
        slug = item["slug"]
        n = counts.get(slug, 0)
        cards.append(
            f'<li class="pa-colls__item"><a class="pa-colls__card" href="/{e(collection_path(slug, lang))}">'
            f'<span class="pa-colls__t">{e(item["h1"][pick])}</span>'
            f'<span class="pa-colls__d">{e(item["lead"][pick])}</span>'
            f'<span class="pa-colls__n">{ui("coll_count", n=n)}</span></a></li>'
        )
    items_ld = [{"@type": "ListItem", "position": i, "name": item["h1"][pick],
                 "url": collection_url(item["slug"], lang)} for i, item in enumerate(COLLECTIONS, start=1)]
    ld = json.dumps([
        {"@context": "https://schema.org", "@type": "CollectionPage", "@id": canon + "#webpage",
         "url": canon, "name": seo_title, "description": desc,
         "inLanguage": "en" if is_en else "zh-CN", "isPartOf": {"@type": "WebSite", "@id": SITE_WEB_ID},
         "breadcrumb": {"@id": canon + "#breadcrumb"}, "mainEntity": {"@id": canon + "#itemlist"},
         "dateModified": today.isoformat()},
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "@id": canon + "#breadcrumb",
         "itemListElement": [
             {"@type": "ListItem", "position": 1, "name": ui("dp_crumb_home"),
              "item": SITE_URL + ("en/" if is_en else "")},
             {"@type": "ListItem", "position": 2, "name": h1, "item": canon},
         ]},
        {"@context": "https://schema.org", "@type": "ItemList", "@id": canon + "#itemlist",
         "name": h1, "numberOfItems": len(COLLECTIONS), "itemListElement": items_ld},
    ], ensure_ascii=False, indent=2).replace("</", "<\\/")

    return f"""{pa_head(lang=lang, title=seo_title, desc=desc, canonical=canon,
        alt_zh=collections_url("zh"), alt_en=collections_url("en"), keywords="legal",
        jsonld=ld, image=OG_IMAGE_EN if is_en else OG_IMAGE, image_alt=h1,
        og_title=seo_title, og_desc=desc, extra_css=True, today=today)}
<body class="pa-cat">
<a class="pa-skip" href="#pa-main">{ui('skip_link')}</a>
{sprite_svg(("archive", "chevron", "check", "external", "copy", "warn", "search"))}
{pa_header(lang, home, switch_href, switch_lang, switch_aria)}
<main id="pa-main" tabindex="-1">
  <div class="pa-cat__wrap">
    <nav class="pa-crumbs" {al(*U['dp_crumb_aria'])}>
      <a href="{home}">{ui('dp_crumb_home')}</a><span class="pa-crumbs__sep" aria-hidden="true">/</span>
      <span class="pa-crumbs__cur">{ui('home_coll_kicker')}</span>
    </nav>
    <header class="pa-cat__head">
      <p class="pa-cat__kicker">{ui('coll_index_kicker')}</p>
      <h1 class="pa-cat__h1">{e(h1)}</h1>
      <p class="pa-cat__meta"><span>{ui('coll_count', n=len(COLLECTIONS))}</span><span aria-hidden="true">·</span><span>{ui('coll_sort_value')}</span></p>
      <p class="pa-cat__lead">{e(lead)}</p>
    </header>
    <ul class="pa-colls__grid">{''.join(cards)}</ul>
    <nav class="pa-cat__sw" aria-label="{e(ui('cat_aria'))}">
      <h2>{ui('cmp_kicker')}</h2>
      <a class="pa-cat__home" href="/{e(compare_path(lang))}">{ui('coll_compare')} →</a>
      <a class="pa-cat__home" href="{home}">{ui('coll_home')} →</a>
    </nav>
  </div>
</main>
{pa_footer(lang, today)}
{DP_FAV_JS}
<script src="/assets/js/consent.js?v={asset_ver('assets/js/consent.js')}" defer></script>
</body>
</html>
"""


def write_collection_pages(deals: list[dict], en_map: dict, today) -> int:
    """写 /collections/、/collections/<slug>/ 与 /en/ 下的对应页；返回页数。"""
    counts = {item["slug"]: len(collection_deals(item["slug"], deals, today)) for item in COLLECTIONS}
    count = 0
    for base in (COLLECTION_DIR, COLLECTION_DIR_EN):
        if base.exists():
            shutil.rmtree(base)
        base.mkdir(parents=True, exist_ok=True)
    for lang, base in (("zh", COLLECTION_DIR), ("en", COLLECTION_DIR_EN)):
        index = base / "index.html"
        index.write_text(compact_html(render_collections_index(counts, today, lang)), encoding="utf-8")
        count += 1
        for item in COLLECTIONS:
            slug = item["slug"]
            items = collection_deals(slug, deals, today)
            out = base / slug / "index.html"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(compact_html(render_collection_page(slug, items, en_map, today, lang)),
                           encoding="utf-8")
            count += 1
    return count


# ---------------------------------------------------------------- 分区横向对比
def compare_rows(slug: str, deals: list[dict], today) -> list[dict]:
    pool = [d for d in deals if d.get("category") == slug and d.get("status") != "expired"]
    pool.sort(key=lambda d: (-value_expected(d), str(d.get("end") or "9999"), str(d.get("id"))))
    return pool[:COMPARE_ROWS]


def render_compare_page(deals: list[dict], en_map: dict, today, lang: str) -> str:
    """六个分区同屏的横向对比表：<table> + thead + th scope，读屏按行朗读。"""
    set_lang(lang)
    is_en = lang == "en"
    pick = 1 if is_en else 0
    home = "/en/" if is_en else "/"
    canon = compare_url(lang)
    other_lang = "zh" if is_en else "en"
    switch_href = "/" + compare_path(other_lang)
    switch_lang = "zh-CN" if is_en else "en"
    switch_aria = ui("coll_switch_aria_zh") if is_en else ui("coll_switch_aria")
    h1 = ui("cmp_h1")
    seo_title = ui("cmp_title")
    lead = ui("cmp_lead", n=COMPARE_ROWS)
    desc = ui("cmp_desc")

    jump = "".join(
        f'<a class="pa-cat__chip" href="#cmp-{slug}">{e(CAT_META[slug]["label"] if not is_en else CAT_EN[slug][0])}</a>'
        for slug in CAT_META
    )
    sections = []
    all_items = []
    pos = 0
    for slug in CAT_META:
        rows = compare_rows(slug, deals, today)
        label = CAT_META[slug]["label"] if not is_en else CAT_EN[slug][0]
        body = []
        for deal in rows:
            en = en_map.get(deal["id"], {})
            raw = (en.get("title") or deal.get("title", "")) if is_en else deal.get("title", "")
            rtag, name = title_parts(raw)
            val = value_pair(deal, en)[1 if is_en else 0]
            gate = gate_fact(deal, is_en)
            region = region_brief(deal, en, is_en, limit=42)
            end = deadline_brief(deal, today, is_en)
            kind, href = main_link_kind(deal)
            href = href or official_link(deal)
            link_text = ui("cmp_link_text_src") if kind == "source" else ui("cmp_link_text")
            pos += 1
            all_items.append({"@type": "ListItem", "position": pos, "name": name,
                              "url": deal_url(deal["id"], lang)})
            name_cell = (
                f'<th scope="row"><a href="/{e(deal_path(deal["id"], lang))}">'
                f'{f"<i>{e(rtag)}</i>" if rtag else ""}{e(name)}</a></th>'
            )
            link_cell = (
                f'<a href="{e(copy_url(href))}" target="_blank" rel="noopener nofollow" '
                f'aria-label="{e(ui("cmp_link_aria", t=name))}">{link_text}{icon("external")}</a>'
                if href else ""
            )
            body.append(
                f'<tr>{name_cell}<td class="is-value">{e(_tight_value(val, CUR_LANG))}</td>'
                f'<td>{e(gate)}</td><td>{e(region)}</td><td>{e(end)}</td>'
                f'<td class="pa-cmp__link">{link_cell}</td></tr>'
            )
        if body:
            table = (
                f'<div class="pa-cmp__scroll"><table class="pa-cmp">'
                f'<caption class="pa-sr">{e(ui("cmp_caption", c=label, n=len(rows), d=today.isoformat()))}</caption>'
                '<colgroup><col class="c-1"><col class="c-2"><col class="c-3">'
                '<col class="c-4"><col class="c-5"><col class="c-6"></colgroup>'
                '<thead><tr>'
                f'<th scope="col">{ui("cmp_col_item")}</th>'
                f'<th scope="col">{ui("cmp_col_value")}</th>'
                f'<th scope="col">{ui("cmp_col_gate")}</th>'
                f'<th scope="col">{ui("cmp_col_region")}</th>'
                f'<th scope="col">{ui("cmp_col_end")}</th>'
                f'<th scope="col">{ui("cmp_col_link")}</th>'
                '</tr></thead><tbody>' + "".join(body) + '</tbody></table></div>'
            )
        else:
            table = f'<p class="pa-cat__empty">{ui("cmp_empty")}</p>'
        sections.append(
            f'<section class="pa-cat__sec pa-cmp__sec" id="cmp-{slug}">'
            f'<h2 class="pa-cat__h2">{e(label)}<span class="pa-cat__n" aria-hidden="true">{len(rows)}</span></h2>'
            f'<p class="pa-cat__h2lead"><a href="/{e(cat_path(slug, lang))}">{ui("dp_more_all")} →</a></p>'
            f'{table}</section>'
        )

    ld = json.dumps([
        {"@context": "https://schema.org", "@type": "CollectionPage", "@id": canon + "#webpage",
         "url": canon, "name": seo_title, "description": desc,
         "inLanguage": "en" if is_en else "zh-CN", "isPartOf": {"@type": "WebSite", "@id": SITE_WEB_ID},
         "breadcrumb": {"@id": canon + "#breadcrumb"}, "mainEntity": {"@id": canon + "#itemlist"},
         "dateModified": today.isoformat()},
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "@id": canon + "#breadcrumb",
         "itemListElement": [
             {"@type": "ListItem", "position": 1, "name": ui("dp_crumb_home"),
              "item": SITE_URL + ("en/" if is_en else "")},
             {"@type": "ListItem", "position": 2, "name": h1, "item": canon},
         ]},
        {"@context": "https://schema.org", "@type": "ItemList", "@id": canon + "#itemlist",
         "name": h1, "numberOfItems": len(all_items), "itemListElement": all_items},
    ], ensure_ascii=False, indent=2).replace("</", "<\\/")

    return f"""{pa_head(lang=lang, title=seo_title, desc=desc, canonical=canon,
        alt_zh=compare_url("zh"), alt_en=compare_url("en"), keywords="legal", jsonld=ld,
        image=OG_IMAGE_EN if is_en else OG_IMAGE, image_alt=h1, og_title=seo_title,
        og_desc=desc, extra_css=True, today=today)}
<body class="pa-cat">
<a class="pa-skip" href="#pa-main">{ui('skip_link')}</a>
{sprite_svg(("archive", "chevron", "check", "external", "copy", "warn", "search"))}
{pa_header(lang, home, switch_href, switch_lang, switch_aria)}
<main id="pa-main" tabindex="-1">
  <div class="pa-cat__wrap">
    <nav class="pa-crumbs" {al(*U['dp_crumb_aria'])}>
      <a href="{home}">{ui('dp_crumb_home')}</a><span class="pa-crumbs__sep" aria-hidden="true">/</span>
      <span class="pa-crumbs__cur">{e(h1)}</span>
    </nav>
    <header class="pa-cat__head">
      <p class="pa-cat__kicker">{ui('cmp_kicker')}</p>
      <h1 class="pa-cat__h1">{e(h1)}</h1>
      <p class="pa-cat__meta"><span>{ui('cmp_jump')}</span><span aria-hidden="true">·</span><span>{e(today.isoformat())}</span></p>
      <p class="pa-cat__lead">{e(lead)}</p>
    </header>
    <nav class="pa-cat__sw" aria-label="{e(ui('cmp_jump'))}"><div class="pa-cat__chips">{jump}</div></nav>
    {''.join(sections)}
    <section class="pa-cat__faq"><h2>{ui('cmp_method')}</h2><p>{e(ui('cmp_method_note'))}</p></section>
    <nav class="pa-cat__sw" aria-label="{e(ui('cat_aria'))}">
      <h2>{ui('coll_other')}</h2>
      <a class="pa-cat__home" href="/{e(collections_path(lang))}">{ui('home_coll_all')} →</a>
      <a class="pa-cat__home" href="{home}">{ui('coll_home')} →</a>
    </nav>
  </div>
</main>
{pa_footer(lang, today)}
{DP_FAV_JS}
<script src="/assets/js/consent.js?v={asset_ver('assets/js/consent.js')}" defer></script>
</body>
</html>
"""


def write_compare_pages(deals: list[dict], en_map: dict, today) -> int:
    count = 0
    for lang, base in (("zh", COMPARE_DIR), ("en", COMPARE_DIR_EN)):
        out = base / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(compact_html(render_compare_page(deals, en_map, today, lang)), encoding="utf-8")
        count += 1
    return count


# ---------------------------------------------------------------- 订阅源
def _feed_stamp(deal: dict, fallback) -> datetime:
    raw = str(deal.get("added_at") or "")
    try:
        stamp = datetime.fromisoformat(raw)
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=TZ)
        return stamp
    except ValueError:
        return datetime(fallback.year, fallback.month, fallback.day, tzinfo=TZ)


def _feed_items(deals: list[dict], en_map: dict, today, lang: str) -> list[dict]:
    is_en = lang == "en"
    pool = [d for d in deals if d.get("status") != "expired"]
    pool.sort(key=lambda d: str(d.get("added_at") or d.get("added") or ""), reverse=True)
    out = []
    for deal in pool[:FEED_ITEMS]:
        en = en_map.get(deal["id"], {})
        raw = (en.get("title") or deal.get("title", "")) if is_en else deal.get("title", "")
        _, name = title_parts(raw)
        summary = ((en.get("highlight") or deal.get("highlight") or "") if is_en
                   else (deal.get("highlight") or "")) or ""
        value = value_pair(deal, en)[1 if is_en else 0]
        text = summary.strip() or name
        if value and value not in text:
            text = f"{text} · {value}" if text else value
        out.append({
            "id": deal["id"],
            "url": deal_url(deal["id"], lang),
            "title": name,
            "text": text,
            "stamp": _feed_stamp(deal, today),
            "category": (CAT_EN.get(deal.get("category"), (deal.get("category"), ""))[0]
                         if is_en else CAT_META.get(deal.get("category"), {}).get("label", "")),
        })
    return out


def write_feeds(deals: list[dict], en_map: dict, today) -> int:
    """写 /feed.xml、/feed.json 与 /en/ 下两份；字段只取数据里已有的事实。"""
    from email.utils import format_datetime
    from xml.sax.saxutils import escape as xesc

    for lang, base in (("zh", ROOT), ("en", ROOT / "en")):
        items = _feed_items(deals, en_map, today, lang)
        home = SITE_URL + ("en/" if lang == "en" else "")
        self_url = SITE_URL + ("en/" if lang == "en" else "") + "feed.xml"
        title = U["feed_title"][1 if lang == "en" else 0]
        desc = U["feed_desc"][1 if lang == "en" else 0]
        updated = max((i["stamp"] for i in items), default=datetime(today.year, today.month, today.day, tzinfo=TZ))

        rss = [
            '<?xml version="1.0" encoding="UTF-8"?>\n',
            '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n',
            "  <channel>\n",
            f"    <title>{xesc(title)}</title>\n",
            f"    <link>{home}</link>\n",
            f"    <description>{xesc(desc)}</description>\n",
            f"    <language>{'en' if lang == 'en' else 'zh-cn'}</language>\n",
            f'    <atom:link href="{self_url}" rel="self" type="application/rss+xml"/>\n',
            f"    <lastBuildDate>{format_datetime(updated)}</lastBuildDate>\n",
        ]
        for item in items:
            rss.append(
                "    <item>\n"
                f"      <title>{xesc(item['title'])}</title>\n"
                f"      <link>{item['url']}</link>\n"
                f"      <guid isPermaLink=\"true\">{item['url']}</guid>\n"
                f"      <pubDate>{format_datetime(item['stamp'])}</pubDate>\n"
                f"      <category>{xesc(item['category'])}</category>\n"
                f"      <description>{xesc(item['text'])}</description>\n"
                "    </item>\n"
            )
        rss.append("  </channel>\n</rss>\n")
        (base / "feed.xml").write_text("".join(rss), encoding="utf-8")

        feed = {
            "version": "https://jsonfeed.org/version/1.1",
            "title": title,
            "home_page_url": home,
            "feed_url": SITE_URL + ("en/" if lang == "en" else "") + "feed.json",
            "description": desc,
            "language": "en" if lang == "en" else "zh-CN",
            "items": [
                {
                    "id": item["url"],
                    "url": item["url"],
                    "title": item["title"],
                    "content_text": item["text"],
                    "date_published": item["stamp"].isoformat(),
                    "tags": [item["category"]] if item["category"] else [],
                }
                for item in items
            ],
        }
        (base / "feed.json").write_text(json.dumps(feed, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 4


# 英文页里的中文兜底扫描：CJK 汉字 + 日文假名 + 全角标点（英文页里一律不许出现）
_EN_CJK_RE = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
_EN_FW_RE = re.compile(r"[\uff00-\uffef\u3000-\u303f]")

# 英文页里唯一放行的两个词：
#   · 品牌名 nyl星图 —— 中英两版共用同一个写法（用户 2026-12-01 定的站名），不是漏翻；
#   · 语言切换徽标「中文」—— 那是给英文用户回中文站的入口。
_EN_ALLOWED = ("nyl星图", "中文")


def _blank_allowed(text: str) -> str:
    """扫描前把放行词抹掉，位置对不上无所谓（只用于报错片段）。"""
    for token in _EN_ALLOWED:
        text = text.replace(token, "")
    return text


def _json_strings(node: object, path: str = "") -> list[tuple[str, str]]:
    """把一段 JSON-LD 里的所有字符串连同它的路径摊平，方便定位到具体字段。"""
    out: list[tuple[str, str]] = []
    if isinstance(node, dict):
        for key, value in node.items():
            out += _json_strings(value, f"{path}.{key}" if path else key)
    elif isinstance(node, list):
        for i, value in enumerate(node):
            out += _json_strings(value, f"{path}[{i}]")
    elif isinstance(node, str):
        out.append((path, node))
    return out


def check_en_pages(paths: list[Path]) -> None:
    """英文产物里不能再留中日文或全角标点：命中就列出位置并拒绝发布。

    deals_en.json 漏翻一个字段、或某条只写了中文的 risk / steps，/en/d/<id>/ 就会
    把中文原文直接漏到英文页上（上一轮 Hark 复查点名了 8 页）。JSON-LD 里的机构名
    （seller.name）和英文页里的「（ ）」这类全角标点也是同一类漏网，所以这里连
    ld+json 一起解析、按字段路径报错。
    白名单只有两个：站名「nyl星图」（中英共用同一写法，是专有名词不是漏翻）和
    语言切换徽标「中文」（给英文用户回中文站的入口，必须保留）。
    """
    hits: list[str] = []
    for path in paths:
        rel = path.relative_to(ROOT)
        text = path.read_text(encoding="utf-8")

        # 1) JSON-LD：解析后逐字段扫（不可见，但结构化数据里出现中文同样算漏翻）
        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, re.S):
            try:
                parsed = json.loads(block.replace("<\\/", "</"))
            except json.JSONDecodeError:
                continue
            for field, value in _json_strings(parsed):
                value = _blank_allowed(value)
                for needle, kind in ((_EN_CJK_RE, "中文"), (_EN_FW_RE, "全角标点")):
                    m = needle.search(value)
                    if m:
                        hits.append(f"{rel}：JSON-LD {field} 里有{kind}「{value[max(0, m.start() - 12): m.start() + 12]}」")

        # 2) 可见正文：去掉注释 / script / svg / data-* 之后扫描
        body = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
        body = re.sub(r"<script\b.*?</script>|<svg\b.*?</svg>", " ", body, flags=re.S)
        body = re.sub(r"\sdata-[a-zA-Z0-9-]+=\"[^\"]*\"", " ", body)
        body = _blank_allowed(body)
        # 「官方活动链接」按钮里的网址不是待翻译文案：工行那类中文页面地址，按 Jun 的要求
        # 解码后显示成原字（不再是 %E7%89%A1… 乱码），网址里带汉字是链接本身的事实。
        # 只摘掉这一个按钮的文本，其余可见正文仍是零容忍。
        body = re.sub(r'<button class="[^"]*(?:url-copy|pa-copy)[^"]*"[^>]*>.*?</button>', " ", body, flags=re.S)
        for needle, kind in ((_EN_CJK_RE, "中文 / 日文"), (_EN_FW_RE, "全角标点")):
            for m in needle.finditer(body):
                snippet = re.sub(r"\s+", " ", body[max(0, m.start() - 30): m.start() + 30]).strip()
                hits.append(f"{rel}：可见文字里有{kind}…{snippet}…")
    if hits:
        print("英文页里还有中文 / 全角标点残留，已停止构建：", file=sys.stderr)
        for line in hits[:20]:
            print("  · " + line, file=sys.stderr)
        raise SystemExit(1)


def validate(deals: list[dict], en_map: dict) -> None:
    """构建前的数据体检：有硬伤就直接报错退出，宁愿不发布。

    重点是把可注入 / 可跺页面的值挡在渲染之前：
      · url / source_url 必须是 http(s)（javascript: / data: 一律拒绝）
      · id 唯一、必填字段齐全
      · end / start 是 YYYY-MM-DD，且 end 不早于 start
      · category / cost 在枚举范围内
      · deals_en 里的 id 能在 deals 里找到（单向：允许英文翻译暂缺）
    """
    errors: list[str] = []
    seen: set[str] = set()
    required = ("id", "title", "url", "category", "cost", "regions", "content", "conditions", "risk", "source")
    for i, deal in enumerate(deals):
        tag = deal.get("id") or f"#{i}"
        for key in required:
            if not str(deal.get(key) or "").strip():
                errors.append(f"{tag}: 缺字段 {key}")
        if tag in seen:
            errors.append(f"{tag}: id 重复")
        seen.add(tag)
        for key in ("url", "source_url", "aff_url"):
            raw = str(deal.get(key) or "").strip()
            if raw and not safe_url(raw):
                errors.append(f"{tag}: {key} 不是 http(s) 链接（{raw[:40]}）")
        start = parse_date(deal.get("start", ""))
        end = parse_date(deal.get("end", ""))
        if deal.get("start") and not start:
            errors.append(f"{tag}: start 日期格式不对（{deal.get('start')}）")
        if deal.get("end") and not end:
            errors.append(f"{tag}: end 日期格式不对（{deal.get('end')}）")
        if start and end and end < start:
            errors.append(f"{tag}: end 早于 start")
        if deal.get("category") not in CAT_META:
            errors.append(f"{tag}: category 不在枚举内（{deal.get('category')}）")
        if deal.get("cost") not in COST_CLASS:
            errors.append(f"{tag}: cost 不在枚举内（{deal.get('cost')}）")
    for key in en_map:
        if key not in seen:
            errors.append(f"deals_en: 多出未对应的 id {key}")
    # 英文卡片的价值胶囊：手机端只有 109px，超过 18 个字符就被省略号截断。
    # 只查还在进行中的条目：归档条目的 value_num 会被 maintain_deals 归零（不进排行榜），
    # 折算前缀随之消失，胶囊自然变长；它们只在归档页出现，不拦构建。
    for deal in deals:
        if deal.get("status") == "expired":
            continue
        badge = value_badge(value_pair(deal, en_map.get(deal["id"], {}))[1], "en")
        if len(badge) > _EN_BADGE_BUDGET:
            errors.append(
                f"{deal['id']}: 英文价值徽标 {len(badge)} 字符，超出手机端 {_EN_BADGE_BUDGET} 字符预算（{badge}）"
            )
    # 参与资格：Bank / eSIM 必填 geo_restriction（标定脚本每次都写），漏填不阻断构建，
    # 但要报出来——否则新条目会悄悄少掉详情页的「参与资格」区块（见 docs/eligibility-fields.md）
    missing_elig = [
        d["id"] for d in deals
        if d.get("category") in ("bank", "esim") and not d.get("geo_restriction")
    ]
    if missing_elig:
        print(
            f"  ! 参与资格字段未填 {len(missing_elig)} 条（Bank/eSIM 应全量标定）："
            + ", ".join(missing_elig[:8]) + ("…" if len(missing_elig) > 8 else ""),
            file=sys.stderr,
        )

    if errors:
        print("数据体检未通过，已停止构建：", file=sys.stderr)
        for line in errors[:40]:
            print("  · " + line, file=sys.stderr)
        raise SystemExit(1)


def check_descriptions(deals: list[dict], en_map: dict) -> None:
    """详情页 meta description 体检：120–156 字、不以省略号收尾、括号引号成对。

    描述是按数据拼出来的，新条目一多就可能又拼出半句；这里在构建时全量跑一遍，
    不过就不发布（Hark 复查的那 303 条硬切就是这么被钉住的）。
    """
    bad: list[str] = []
    _DESC_STATS.update({"sentence": 0, "clause": 0, "word": 0})
    for lang in ("zh", "en"):
        set_lang(lang)
        for deal in deals:
            en = en_map.get(deal["id"], {}) if lang == "en" else {}
            pick = (
                (lambda key: en.get(key) or deal.get(key) or "")
                if lang == "en"
                else (lambda key: deal.get(key) or "")
            )
            desc = seo_description(
                pick("highlight"), pick("content"), pick("conditions"),
                strip_region_bracket(pick("regions")),
            )
            problems = []
            if not (_DESC_MIN <= len(desc) <= _DESC_MAX):
                problems.append(f"{len(desc)} 字")
            if desc.endswith("…"):
                problems.append("以省略号结尾")
            if desc[-1:] in "；：;:，,":
                problems.append("以分隔标点结尾")
            if not _desc_balanced(desc):
                problems.append("括号引号不成对")
            if problems:
                bad.append(f"{lang} {deal['id']}：{"、".join(problems)} → …{desc[-24:]}")
    set_lang("zh")
    _DESC_STATS.update({"sentence": 0, "clause": 0, "word": 0})
    if bad:
        print(f"meta description 体检未通过（{len(bad)} 页），已停止构建：", file=sys.stderr)
        for line in bad[:20]:
            print("  · " + line, file=sys.stderr)
        raise SystemExit(1)


def main() -> None:
    # 静态资源先压好再排版页面：模板里的 ?v= 要取到刚写出来的 style.min.css /
    # detail.min.css / app.min.js 的内容哈希，才谈得上「改一处就换一次缓存」。
    build_assets()
    deals = json.loads(DATA.read_text(encoding="utf-8"))
    meta = json.loads(META.read_text(encoding="utf-8")) if META.exists() else {}
    today = today_local()

    for deal in deals:
        deal["status"] = compute_status(deal, today)

    # 数据体检：外链协议、必填字段、日期、枚举；不通过直接拒绝构建。
    validate(deals, load_en())
    # 联盟注册表体检：项目 id / 域名 / 策略与分区自洽；已启用却缺链接的必须拦住
    aff_errors = affiliates.validate()
    if aff_errors:
        print("联盟注册表体检未通过，已停止构建：", file=sys.stderr)
        for line in aff_errors[:20]:
            print("  · " + line, file=sys.stderr)
        raise SystemExit(1)
    # 「同品牌在册最高」只在构建时算一次：详情页与结论卡共用这张表
    ATH_SITE.update(build_ath_index(deals))
    # 描述体检：452 个详情页的 meta description 必须 120–156 字、整句收尾
    check_descriptions(deals, load_en())

    # 图标：构建时落地到 assets/fav/，页面不再请求 google.com（并发 + 总预算，见 warm_favicons）
    missing = warm_favicons(deals)

    active = [d for d in deals if d["status"] != "expired"]
    expired = [d for d in deals if d["status"] == "expired"]
    # 入库时在 deals.json 里的位置（仅用作同一时刻入库的条目之间的稳定次序）
    idx_of = {d["id"]: i for i, d in enumerate(deals)}

    # 手动追加条目、只跑 build_site 的路径也要有入库时间：缺的补上并回写数据文件
    if ensure_added_at(deals):
        # 与 maintain_deals.py / label_*.py 保持一致用 indent=1：否则一旦补写 added_at，
        # 整个数据文件会从头格式化一遍，diff 里全是无关的空格改动。
        DATA.write_text(json.dumps(deals, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"已为缺入库时间的条目补写 added_at 并回写 {DATA.name}")

    # 新收录：最近 48 小时按「入库先后」倒序。
    # 不能用 value_expected / 文件下标当次序：added 只精确到日期，同一天上百条并列，
    # 一加价值键就会退化成第二个「高价值榜」（大额银行奖把当天新条目全压下去）；
    # 而 deals.json 每次维护都按价值重排过，下标本身就是价值序。
    # 真正的入库时间写在 added_at，主次序只认它；只有同一批次（时间戳相同）内
    # 才按价值高低排，让同一批里更值钱的先出现。
    # 筛选与排序都只认入库日期（added_at 的日期部分，与卡片展示的 added 同一天）：
    # 只看 added 会漏掉只有 added_at 的条目，只看 added_at 又会把回填成今天的老条目放进来。
    # 真正的「最近 48 小时」：拿 added_at 的时间戳和当前时刻比，而不是拿日期比。
    # 原来用 added >= today-2（按日期）实际把今天、昨天、前天三个自然日都算了进来
    # （最多 72 小时），与板子上写的「最近 48 小时」对不上。
    now = now_local()
    cutoff = now - timedelta(hours=TODAY_WINDOW_DAYS * 24)

    def added_stamp(deal: dict) -> datetime | None:
        """入库时刻（带时区）；只有日期时按北京零点算。"""
        raw = str(deal.get("added_at") or "")
        try:
            stamp = datetime.fromisoformat(raw)
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=TZ)
            return stamp
        except ValueError:
            day = parse_date(added_date(deal))
            return datetime(day.year, day.month, day.day, tzinfo=TZ) if day else None

    fresh_pool = [d for d in active if (stamp := added_stamp(d)) and stamp >= cutoff]
    fresh_pool.sort(key=lambda d: (-value_expected(d), idx_of.get(d["id"], 0)))
    fresh_pool.sort(key=lambda d: d.get("added_at") or d.get("added") or "", reverse=True)

    # 「最新收录」10 格的来源去重：同一个论坛 / 站点在里面最多出现两次。
    # 很多条目是从社区原帖收录的，首页反复出现同一家论坛，对方会以为被盯着抓、
    # 转头屏蔽我们的抓取；分类分区仍是全量收录，这里只约束首页这 10 格。
    def fresh_source_domain(deal: dict) -> str:
        """条目来源域名：优先 source_url（社区原帖），否则 url；归一化常见前缀与社交站。"""
        from urllib.parse import urlsplit

        raw = (deal.get("source_url") or deal.get("url") or "").strip()
        host = ""
        try:
            host = (urlsplit(raw).hostname or "").lower()
        except ValueError:
            host = ""
        for prefix in ("www.", "m.", "old.", "amp.", "mobile."):
            if host.startswith(prefix):
                host = host[len(prefix):]
        if host in ("twitter.com", "x.com"):
            host = "x.com"
        if host == "reddit.com" or host.endswith(".reddit.com"):
            host = "reddit.com"
        return host or f"unknown:{deal.get('id', '')}"

    def pick_fresh(pool: list[dict], filler: list[dict], slots: int = FRESH_SLOTS) -> list[dict]:
        """两轮挑选：先每域名 1 条，再从剩余里补，同一域名最多 2 条，最后才兜底。

        同时硬性约束同一分类在 10 格里最多 FRESH_PER_CATEGORY 条。原来只限域名，
        同一天批量收录一批免费面板（全是 cloud）就能把「最新收录」整板占满，
        读者看不到其他类的新条目；分类分区仍是全量收录，这里只约束首页这 10 格。
        挑选次序仍是入库时间倒序：够格的条目先到先得，被拦住的是超配额的那几条。
        """
        chosen: list[dict] = []
        picked: set[str] = set()
        counts: dict[str, int] = {}
        cat_counts: dict[str, int] = {}

        def category_of(deal: dict) -> str:
            return deal.get("category") or "other"

        def has_room(deal: dict) -> bool:
            return cat_counts.get(category_of(deal), 0) < FRESH_PER_CATEGORY

        def take(deal: dict) -> None:
            domain = fresh_source_domain(deal)
            chosen.append(deal)
            picked.add(deal["id"])
            counts[domain] = counts.get(domain, 0) + 1
            cat = category_of(deal)
            cat_counts[cat] = cat_counts.get(cat, 0) + 1

        for deal in pool:
            if len(chosen) >= slots:
                break
            domain = fresh_source_domain(deal)
            if counts.get(domain) or not has_room(deal):
                continue
            take(deal)

        for deal in pool:
            if len(chosen) >= slots:
                break
            if deal["id"] in picked or not has_room(deal):
                continue
            domain = fresh_source_domain(deal)
            if counts.get(domain, 0) >= 2:
                continue
            take(deal)

        # 兜底：48 小时内条目不够凑满时，从全量在效条目里按时间倒序补，
        # 分类上限同样生效，域名上限同样生效。
        for deal in filler:
            if len(chosen) >= slots:
                break
            if deal["id"] in picked or not has_room(deal):
                continue
            domain = fresh_source_domain(deal)
            if counts.get(domain, 0) >= 2:
                continue
            take(deal)

        # 再兜底：只放开域名上限（分类仍是硬约束），保证板子凑满 10 格。
        for deal in filler:
            if len(chosen) >= slots:
                break
            if deal["id"] in picked or not has_room(deal):
                continue
            take(deal)

        chosen.sort(key=lambda d: d.get("added_at") or d.get("added") or "", reverse=True)
        return chosen

    active_by_time = sorted(
        active, key=lambda d: d.get("added_at") or d.get("added") or "", reverse=True
    )
    fresh = pick_fresh(fresh_pool, active_by_time)
    if len(fresh) < FRESH_SLOTS:
        cats = {d.get("category") or "other" for d in active}
        print(
            f"注意：在效条目只覆盖 {len(cats)} 个分类，最新收录仅凑到 {len(fresh)} 条"
            f"（分类上限 {FRESH_PER_CATEGORY} 条/类）",
            file=sys.stderr,
        )
    # 今天没有新条目时也保证板子不空（同样走两轮去重）
    if not fresh:
        fresh = pick_fresh(active_by_time, active_by_time)

    # 高价值榜：按可预期到手金额（不是上限）排
    leaderboard = sorted(active, key=lambda d: (value_expected(d), d.get("value_num") or 0), reverse=True)[:10]

    # 本期精选：新收录的前 4 条 + 高价值的前 4 条，去重后最多 8 条
    featured: list[dict] = []
    _seen: set[str] = set()
    for _deal in (*fresh[:4], *leaderboard[:4]):
        if _deal["id"] not in _seen:
            featured.append(_deal)
            _seen.add(_deal["id"])
    featured = featured[:8]

    # 「即将截止」分两层，两个口径各管各的，别混：
    #   · closing_pool —— EXPIRING_DAYS（7 天）内到期。顶栏胶囊的计数与 meta.json
    #     的 expiring_soon 仍旧只认它，口径不变。
    #   · closing —— 热榜面板实际展示的 CLOSING_SLOTS 条：7 天内的按到期日升序排在前面，
    #     不足 10 条时用 8～30 天（CLOSING_WINDOW_DAYS）内到期的按到期日升序补足。
    #     这样桌面右侧板不会只剩三四行留白，同时排在前面的永远是最该先处理的。
    closing_pool = sorted(
        [
            d
            for d in active
            if parse_date(d.get("end", "")) and 0 <= (parse_date(d["end"]) - today).days <= EXPIRING_DAYS
        ],
        key=lambda d: parse_date(d["end"]),
    )
    closing_fill = sorted(
        [
            d
            for d in active
            if parse_date(d.get("end", ""))
            and EXPIRING_DAYS < (parse_date(d["end"]) - today).days <= CLOSING_WINDOW_DAYS
        ],
        key=lambda d: parse_date(d["end"]),
    )
    closing = (closing_pool + closing_fill)[:CLOSING_SLOTS]
    # tab 上的小徽标按「面板实际展示的这批条目」算，不按池子算：
    # 全部落在 EXPIRING_DAYS 天内 → 7天；只要用到 8～30 天窗口补足 → 30天。
    closing_used_window = any(
        (parse_date(d["end"]) - today).days > EXPIRING_DAYS for d in closing
    )

    # 抽奖 / 随机 / 阶梯：上限很高但到手看运气，按上限金额排
    lottery = sorted(
        [d for d in active if is_high_cap(d)],
        key=lambda d: (d.get("value_num") or 0, value_expected(d)),
        reverse=True,
    )[:8]

    by_cat = {
        k: order_category_deals([d for d in active if d["category"] == k], k, today)
        for k in CAT_META
    }

    # 首页只内联「四个聚合分区用到的卡 + 每个分类按 S 前 HOME_CAT_CARDS 条」：
    #   · 聚合分区用的是跳转卡，点下去要滚到 #deal-<id>，所以它用到的条目必须有一张真卡在页上；
    #   · 其余按 S 分排好序取前 25 条，剩下的全部交给分类目录页。
    # 并入的聚合条目按它原本的 S 名次插回去，不堆到末尾，分类内仍是「好条目在前」。
    agg_ids = {d["id"] for d in featured}
    home_by_cat: dict[str, list[dict]] = {}
    for slug, ordered in by_cat.items():
        pos = {d["id"]: i for i, d in enumerate(ordered)}
        keep = ordered[:HOME_CAT_CARDS]
        keep_ids = {d["id"] for d in keep}
        merged = keep + [d for d in ordered if d["id"] in agg_ids and d["id"] not in keep_ids]
        if len(merged) > len(keep):
            merged.sort(key=lambda d: pos[d["id"]])
        home_by_cat[slug] = merged
    # 内联条目的 id：搜索索引只给「没内联的」条目出轻量结果行，避免同一张卡两处出现
    inline_ids = {d["id"] for lst in home_by_cat.values() for d in lst}
    # 归档区没有独立页面，超过上限就只列最近的 24 条（当前全站只有 4 条过期条目）
    archive_all = sorted(expired, key=lambda d: d.get("end") or "", reverse=True)
    archive_inline = archive_all[:HOME_ARCHIVE_CARDS]

    last_updated = meta.get("last_updated_human") or now_local().strftime("%Y-%m-%d %H:%M")
    beijing_time = last_updated if re.match(r"^\d{4}-\d{2}-\d{2}", last_updated) else now_local().strftime("%Y-%m-%d %H:%M")
    # 手机首屏只放一行：更新时间的短写法（11-19 03:20）免得挤占卡片宽度
    beijing_short = beijing_time[5:] if re.match(r"^\d{4}-\d{2}-\d{2}", beijing_time) else beijing_time
    counts = {
        # 三个胶囊对应详情页上的三种状态，相加正好等于全站条目数：
        #   active（进行中）+ expiring_soon（7 天内到期）+ expired（已归档）。
        # 以前 active 用的是「未过期」全量（含 expiring_soon），219+8+3=228 与 220 对不上。
        "active": len([d for d in active if d["status"] == "active"]),
        "expiring": len(closing_pool),
        "expired": len(expired),
        "total": len(deals),
    }

    en_map = load_en()
    missing_en = [d["id"] for d in deals if d["id"] not in en_map]
    # 内部回测表：每次构建都落一份，给「改了公式前后前 20 名怎么变」留底
    score_rows = write_score_explain(deals, en_map, today)

    def render_page(lang: str) -> tuple[str, str, bytes]:
        """整页渲染：刊头 + 检索台 + 精选 + 六个分区目录 + 归档；只出当前页面的语言。"""
        set_lang(lang)
        is_en = lang == "en"
        home = "/en/" if is_en else "/"
        switch_href = "/" if is_en else "/en/"
        switch_lang = "zh-CN" if is_en else "en"
        switch_aria = U["lang_switch_aria"][1] if is_en else U["lang_switch_aria"][0]
        canonical = SITE_URL + ("en/" if is_en else "")
        site_name = "nyl星图"

        title = EN_TITLE if is_en else "nyl星图 · 全球优惠田野指南｜AI 额度、VPS、eSIM 与开户奖励"
        desc = EN_DESC if is_en else ZH_DESC
        og_title = "nyl星图 · A field guide to global perks" if is_en else "nyl星图 · 把全球优惠摊成一张星图"
        og_desc = EN_OG_DESC if is_en else "六类分区、人工核验的全球优惠：AI 额度、加密奖励、开户与汇款、主机与云、eSIM、软件。价值、门槛、区服与截止日，一条一行看清。"

        # 搜索索引：只存当前语言；首页已内联的条目不出结果行，标题直接从 DOM 取。
        def _clean(value: object) -> str:
            return re.sub(r"\s+", " ", str(value or "")).strip()

        search_t: dict[str, str] = {}
        search_h: dict[str, str] = {}
        search_p: dict[str, list] = {}
        for deal in deals:
            slug = deal.get("category", "")
            en = en_map.get(deal["id"], {})
            if is_en:
                title_i = en.get("title") or deal.get("title", "")
                words = (
                    en.get("brand_en") or deal.get("brand", ""),
                    en.get("regions") or deal.get("regions", ""),
                    COST_EN.get(deal.get("cost", ""), ""),
                    (en.get("highlight") or "")[:SEARCH_HIGHLIGHT_CHARS],
                )
                cost_label = COST_EN.get(deal.get("cost", ""), deal.get("cost", ""))
            else:
                title_i = deal.get("title", "")
                words = (
                    deal.get("brand", ""),
                    deal.get("regions", ""),
                    deal.get("cost", ""),
                    (deal.get("highlight") or "")[:SEARCH_HIGHLIGHT_CHARS],
                )
                cost_label = deal.get("cost", "")
            search_h[deal["id"]] = _clean(" ".join(str(w) for w in words))
            if deal["id"] in inline_ids or deal.get("status") == "expired":
                continue
            search_t[deal["id"]] = _clean(title_i)
            v_zh, v_en = value_pair(deal, en)
            fav = fav_name(deal.get("domain", ""))
            search_p[deal["id"]] = [
                slug,
                cost_label,
                1 if deal.get("verified") else 0,
                str(deal.get("added_at") or added_day(deal, today)),
                str(deal.get("end") or ""),
                f"{value_expected(deal):g}",
                fav if (FAV_DIR / f"{fav}.webp").exists() else "",
                monogram_for(deal, en),
                value_badge(v_en if is_en else v_zh, "en" if is_en else "zh"),
                short_deadline(deal, today)[1 if is_en else 0],
            ]
        search_c = {
            slug: (CAT_EN.get(slug, ('', ''))[0] if is_en else meta['label'])
            for slug, meta in CAT_META.items()
        }
        search_json = json.dumps(
            {"t": search_t, "h": search_h, "c": search_c, "p": search_p},
            ensure_ascii=False, separators=(",", ":"),
        )
        index_name = "search-index.en.json" if is_en else "search-index.zh.json"
        index_bytes = search_json.encode("utf-8")
        index_url = f"/data/{index_name}?v={hashlib.sha1(index_bytes).hexdigest()[:8]}"

        # 首页结构化数据：中文根域声明 WebSite，两页各自一份 CollectionPage + ItemList
        item_list = []
        for i, deal in enumerate(leaderboard, start=1):
            en = en_map.get(deal["id"], {})
            name = (en.get("title") or deal.get("title", "")) if is_en else deal.get("title", "")
            desc_text = ((en.get("highlight") or deal.get("highlight") or "") if is_en
                         else (deal.get("highlight") or ""))
            item = {"@type": "ListItem", "position": i, "name": name, "url": deal_url(deal["id"], lang)}
            if desc_text:
                item["description"] = desc_text
            item_list.append(item)

        ld_nodes: list[dict] = []
        if not is_en:
            ld_nodes.append({
                "@context": "https://schema.org",
                "@type": "WebSite",
                "@id": SITE_WEB_ID,
                "name": SITE_WEB_NAME,
                "alternateName": SITE_WEB_ALT,
                "url": SITE_URL,
                "inLanguage": ["zh-CN", "en"],
                "potentialAction": {
                    "@type": "SearchAction",
                    "target": SITE_URL + "?q={search_term_string}",
                    "query-input": "required name=search_term_string",
                },
            })
        ld_nodes.append({
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "@id": canonical + "#webpage",
            "url": canonical,
            "name": og_title,
            "description": desc,
            "inLanguage": "en" if is_en else "zh-CN",
            "isPartOf": {"@type": "WebSite", "@id": SITE_WEB_ID},
        })
        ld_nodes.append({
            "@context": "https://schema.org",
            "@type": "ItemList",
            "name": "Top value offers" if is_en else "高价值优惠",
            "itemListElement": item_list,
        })
        jsonld = json.dumps(ld_nodes, ensure_ascii=False, indent=2).replace("</", "<\\/")

        # 场景专辑的条数：首页只出入口，不内联条目，所以这里只算个数。
        coll_counts = {c["slug"]: len(collection_deals(c["slug"], deals, today)) for c in COLLECTIONS}

        # 刊头
        date_label = today.strftime("%Y.%m.%d")
        hero = f"""
  <section class="pa-hero">
    <div class="pa-hero__grid">
      <div>
        <p class="pa-eyebrow">{e(ui('hero_eyebrow', d=date_label, n=len(deals)))}</p>
        <h1 class="pa-h1">{ui('hero_h1').replace('<br>', '<br>')}</h1>
        <p class="pa-hero__lead">{ui('hero_lead')}</p>
        <dl class="pa-stats">
          <div class="pa-stat"><dt>{e(ui('stat_active'))}</dt><dd>{counts['active']}</dd></div>
          <div class="pa-stat"><dt>{e(ui('stat_expiring'))}</dt><dd>{counts['expiring']}</dd></div>
          <div class="pa-stat"><dt>{e(ui('stat_archived'))}</dt><dd>{counts['expired']}</dd></div>
        </dl>
      </div>
      <div class="pa-console" role="search" data-pa-console>
        <div class="pa-console__head">
          <p class="pa-console__title">{ui('console_title')}</p>
          <p class="pa-console__hint">{ui('console_hint')}</p>
        </div>
        <form class="pa-form" action="#pa-catalog" method="get">
          <div class="pa-field">{icon('search')}<input class="pa-input" id="pa-q" data-pa-q type="search" {al(*U['search_field_aria'])} placeholder="{e(ui('search_ph'))}" autocomplete="off" spellcheck="false"></div>
          <button class="pa-form__btn" type="submit">{ui('search_btn')}</button>
        </form>
        <div class="pa-chips" role="group" aria-label="{e(ui('f_cat'))}">
          <button class="pa-chip" type="button" aria-pressed="true" data-pa-cat="all">{ui('all')}</button>
          {''.join(f'<button class="pa-chip" type="button" aria-pressed="false" data-pa-cat="{slug}">{e(ui("cat_" + slug))}<b>{len(by_cat[slug])}</b></button>' for slug in CAT_META)}
        </div>
        <div class="pa-console__row">
          <span class="pa-select-k">{e(ui('f_sort'))}</span>
          <select class="pa-select" id="pa-sort">
            <option value="value">{e(ui('sort_value'))}</option>
            <option value="new">{e(ui('sort_new'))}</option>
            <option value="end">{e(ui('sort_end'))}</option>
          </select>
          <label class="pa-toggle"><input type="checkbox" id="pa-free"><span class="pa-toggle__box" aria-hidden="true"></span><span>{ui('free_only')}</span></label>
        </div>
        <p class="pa-console__status" data-pa-status role="status" aria-live="polite">{e(ui('console_status', n=sum(len(v) for v in home_by_cat.values()) + len(archive_inline)))}</p>
      </div>
    </div>
  </section>
  <section class="pa-featured" id="pa-featured" aria-labelledby="pa-featured-h">
    <div class="pa-head">
      <div>
        <p class="pa-kicker">{ui('featured_kicker')}</p>
        <h2 class="pa-h2" id="pa-featured-h">{ui('featured_h2')}</h2>
      </div>
      <p class="pa-head__note">{ui('featured_note')}</p>
    </div>
    <ol class="pa-feat-list" aria-label="{e(ui('featured_aria'))}">
      {''.join(feat_card(d, en_map.get(d['id'], {}), today, i) for i, d in enumerate(featured, start=1))}
    </ol>
  </section>
  <section class="pa-colls" aria-labelledby="pa-colls-h">
    <div class="pa-head">
      <div>
        <p class="pa-kicker">{ui('home_coll_kicker')}</p>
        <h2 class="pa-h2" id="pa-colls-h">{ui('home_coll_h2')}</h2>
      </div>
      <p class="pa-head__note">{ui('home_coll_note')}</p>
    </div>
    <ul class="pa-colls__grid pa-colls__grid--home" aria-label="{e(ui('home_coll_aria'))}">
      {''.join(f'<li><a class="pa-colls__chip" href="/{e(collection_path(c["slug"], lang))}"><span class="n" aria-hidden="true">{i:02d}</span><span class="t">{e(c["short"][1 if is_en else 0])}</span><span class="c"><span class="pa-sr">{e(ui("coll_count", n=coll_counts.get(c["slug"], 0)))}</span><span aria-hidden="true">{coll_counts.get(c["slug"], 0)}</span></span></a></li>' for i, c in enumerate(COLLECTIONS, start=1))}
    </ul>
    <p class="pa-colls__more"><a href="/{e(collections_path(lang))}">{ui('home_coll_all')} →</a><span aria-hidden="true"> · </span><a href="/{e(compare_path(lang))}">{ui('home_cmp_link')} →</a><span class="pa-colls__morenote">{ui('home_cmp_note')}</span></p>
  </section>
  <nav class="pa-index" aria-label="{e(ui('nav_aria'))}">
    <div class="pa-index__in">
      {''.join(f'<a href="#pa-cat-{slug}"><span class="pa-index__n">{i:02d}</span>{e(ui("nav_" + slug))}</a>' for i, slug in enumerate(CAT_META, start=1))}
      <a href="#pa-cat-archive"><span class="pa-index__n">{len(CAT_META) + 1:02d}</span>{e(ui('nav_archive'))}</a>
    </div>
  </nav>"""

        bodies = []
        for i, slug in enumerate(CAT_META, start=1):
            bodies.append(block_html(
                slug, i, U["mod_" + slug], U["mod_" + slug + "_desc"],
                home_by_cat[slug], en_map, today,
                cat_slug=slug, total=len(by_cat[slug]),
            ))
        bodies.append(block_html(
            "archive", len(CAT_META) + 1, U["mod_archive"], U["mod_archive_desc"],
            archive_inline, en_map, today, total=len(archive_all), archive=True,
        ))

        page = f"""{pa_head(lang=lang, title=title, desc=desc, canonical=canonical,
            alt_zh=SITE_URL, alt_en=SITE_URL + "en/", keywords="home", jsonld=jsonld,
            image=OG_IMAGE_EN if is_en else OG_IMAGE,
            image_alt=og_title, og_title=og_title, og_desc=og_desc, today=today)}
<body class="pa-home">
<a class="pa-skip" href="#pa-main">{ui('skip_link')}</a>
{sprite_svg(("search", "external", "chevron", "send", "menu", "close", "copy", "warn", "archive", "check", "arrow-up"))}
{vector_defs()}
{pa_header(lang, home, switch_href, switch_lang, switch_aria, search=True, submit_modal=True)}
<main id="pa-main" tabindex="-1">
  <div class="pa-wrap">
    {hero}
    <div class="pa-catalog" id="pa-catalog">
      {''.join(bodies)}
    </div>
    <div class="pa-empty" data-pa-empty hidden><h2>{e(ui('mod_empty'))}</h2><p>{e(ui('search_ph'))}</p></div>
  </div>
</main>
{pa_footer(lang, today, updated=beijing_time)}
{pa_search_modal(lang, index_url)}
{pa_submit_modal(lang)}
<button class="pa-top-btn" type="button" data-pa-top {al(*U['foot_top'])}>{icon('arrow-up')}</button>
<script src="/assets/js/app.min.js?v={asset_ver('assets/js/app.min.js')}" defer></script>
<script src="/assets/js/consent.js?v={asset_ver('assets/js/consent.js')}" defer></script>
</body>
</html>
"""
        return compact_html(page), index_name, index_bytes

    for lang in ("zh", "en"):
        page_html, index_name, index_bytes = render_page(lang)
        target = OUT if lang == "zh" else EN_OUT
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(page_html, encoding="utf-8")
        # 搜索索引：首页只留地址，真正的数据落在这里（要提交，GitHub Pages 才发得出去）
        (ROOT / "data" / index_name).write_bytes(index_bytes)

    # 单条独立页：每条一份中文 /d/<id>/、一份英文 /en/d/<id>/（含已归档条目）
    set_lang("zh")
    pages = write_deal_pages(deals, en_map, today)
    # 6 个合规页：/about/ /privacy/ /disclosure/ 与 /en/ 下的三份
    legal_pages = write_legal_pages(today)
    # 6 大类 × 中英 = 12 个静态目录页
    cat_pages = write_category_pages(deals, en_map, today)
    # 归档列表页：/archive/ 与 /en/archive/ 列出全部已结束条目
    arch_pages = write_archive_pages(deals, en_map, today)
    # 场景专辑：/collections/ 索引 + 12 个专辑，中英各一套
    coll_pages = write_collection_pages(deals, en_map, today)
    # 分区横向对比：/compare/ 与 /en/compare/
    cmp_pages = write_compare_pages(deals, en_map, today)
    # 订阅源：/feed.xml、/feed.json 与 /en/ 下两份
    feed_files = write_feeds(deals, en_map, today)
    # 英文产物冒烟：任何中日文残留都要在这里拦住，不带上线
    check_en_pages(
        [EN_OUT]
        + sorted(DEALS_DIR_EN.glob("*/index.html"))
        + sorted(CATEGORY_DIR_EN.glob("*/index.html"))
        + [ARCHIVE_DIR_EN / "index.html"]
        + sorted(COLLECTION_DIR_EN.glob("*/index.html"))
        + [COLLECTION_DIR_EN / "index.html", COMPARE_DIR_EN / "index.html"]
        + [ROOT / "en" / kind / "index.html" for kind in LEGAL_PAGES]
    )
    # 结构化数据体检：每一段 ld+json 必须是合法 JSON，Offer / HowTo 字段齐全
    schema_errors = check_jsonld(ROOT, expected_howto(deals, en_map))
    if schema_errors:
        print("JSON-LD 体检未通过，已停止构建：", file=sys.stderr)
        for line in schema_errors[:20]:
            print("  · " + line, file=sys.stderr)
        raise SystemExit(1)
    # sitemap 与详情页同时生成，保证「数据里有几条」与「站点上有几页」永远对得上
    write_sitemap(deals, today)
    print(f"index.html + en/index.html written · {len(active)} active / {len(expired)} expired / {len(fresh)} fresh")
    print(f"  单条详情页：{pages} 个（d/ 与 en/d/ 各 {pages // 2} 个）· sitemap.xml 索引 + {len(sitemap_shards())} 分片 + sitemap-plain.xml 已同步")
    print(f"  分类目录页：{cat_pages} 个（category/ 与 en/category/ 各 {cat_pages // 2} 个）")
    print(f"  归档列表页：{arch_pages} 个（/archive/ 与 /en/archive/，共 {len([d for d in deals if d.get('status') == 'expired'])} 条已结束）")
    print(f"  场景专辑：{coll_pages} 页（索引 + {len(COLLECTIONS)} 个专辑，中英各一套）")
    print(f"  横向对比：{cmp_pages} 页（/compare/ 与 /en/compare/，每区前 {COMPARE_ROWS} 条）")
    print(f"  订阅源：{feed_files} 个（feed.xml / feed.json × 中英）")
    print(f"  合规页：{legal_pages} 个（about / privacy / disclosure 中英各一份）")
    _enabled = affiliates.enabled()
    print(
        "  联盟：总开关" + ("开" if affiliates.load().get("active") else "关")
        + f"，注册表 {len(affiliates.programs())} 个项目，已启用 {len(_enabled)}"
    )
    print(
        "  meta description：整句收口 {sentence} 页 · 完整分句收口 {clause} 页 · "
        "英文按词收边补足 {word} 页；零省略号、零半词".format(**_DESC_STATS)
    )
    print(f"  内部回测表：reports/score_explain.csv（{score_rows} 行，不进站点 / sitemap）")
    print(f"  英文条目：{len(deals) - len(missing_en)}/{len(deals)} 条有翻译")
    if missing_en:
        print(f"  ! 缺少英文翻译 {len(missing_en)} 条：{', '.join(missing_en[:12])}{' …' if len(missing_en) > 12 else ''}")
    src_hits = [d for d in deals if main_link_kind(d)[0] == "source"]
    print(
        f"  主按钮：{len(src_hits)} 条指向抓取来源原帖（「原文」），"
        f"{len(deals) - len(src_hits)} 条只有官方活动页（「官网」）"
    )
    if missing:
        print(f"  ! 图标缺失 {len(missing)} 个（回退字母块）：{', '.join(missing)}")
    else:
        print("  图标：全部域名就绪（assets/fav/）")
    if "--explain" in sys.argv:
        explain_scoring(deals, today)



def write_score_explain(deals: list[dict], en_map: dict, today) -> int:
    """构建时输出内部回测表 `reports/score_explain.csv`（每次构建都重写）。

    列：id、标题、分类、V、U、A、E、G、H、T、L、R_t、Vote、Fresh、S、分类内名次。
    改公式后拿两版的前 20 名直接对比，就是回测；分数本身不在页面上显示。
    只落在 `reports/` 下：不进 sitemap、没有任何页面链接、也不进仓库
    （.gitignore 忽略 + robots.txt 屏蔽，双保险）。
    """
    SCORE_REPORT.parent.mkdir(parents=True, exist_ok=True)
    active = [d for d in deals if d.get("status") != "expired"]
    rows: list[list[str]] = []
    for slug in CAT_META:
        ordered = order_category_deals([d for d in active if d.get("category") == slug], slug, today)
        for rank, deal in enumerate(ordered, 1):
            sc = score_deal(deal, today)
            en = en_map.get(deal["id"], {})
            title = str(deal.get("title") or en.get("title") or "")
            rows.append(
                [deal["id"], title, slug]
                + [f"{sc[k]:.3f}" for k in ("V", "U", "A", "E", "G", "H", "T", "L", "R", "vote", "fresh")]
                + [f"{sc['S']:.2f}", str(rank)]
            )
    with SCORE_REPORT.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            ["id", "title", "category", "V", "U", "A", "E", "G", "H", "T", "L",
             "R_t", "Vote", "Fresh", "S", "rank_in_category"]
        )
        writer.writerows(rows)
    return len(rows)


def explain_scoring(deals: list[dict], today) -> None:
    """--explain：按分类打印前 12 名及全部因子，并写 build/score_debug.csv。"""
    out_dir = ROOT / "build"
    out_dir.mkdir(exist_ok=True)
    cols = ["category", "rank", "id", "S", "base", "V", "U", "A", "E", "G", "H", "T", "L", "R", "mult", "vote", "fresh", "value_expected"]
    rows = [",".join(cols)]
    active = [d for d in deals if d.get("status") != "expired"]
    print(f"\n== 打分解释（Vote 全站 {VOTE_TOTAL} 票，满 100 票才生效）==")
    for slug in CAT_META:
        ordered = order_category_deals([d for d in active if d.get("category") == slug], slug, today)
        print(f"\n-- {slug}（{len(ordered)} 条）")
        for i, deal in enumerate(ordered, 1):
            sc = score_deal(deal, today)
            rows.append(
                ",".join(
                    [slug, str(i), deal["id"]]
                    + [f"{sc[k]:.3f}" for k in ("S", "base", "V", "U", "A", "E", "G", "H", "T", "L", "R", "mult", "vote", "fresh")]
                    + [f"{value_expected(deal):g}"]
                )
            )
            if i <= 12:
                print(
                    f"  {i:2d}. {sc['S']:5.1f} | base {sc['base']:5.1f} ×{sc['mult']:.3f} ×R{sc['R']:.2f}"
                    f" +f{sc['fresh']:.1f} | G{sc['G']:.2f} E{sc['E']:.2f} A{sc['A']:.1f} | {deal['title'][:66]}"
                )
    (out_dir / "score_debug.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print(f"\n  明细已写入 build/score_debug.csv（{len(rows) - 1} 行）")


if __name__ == "__main__":
    main()
