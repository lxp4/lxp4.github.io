#!/usr/bin/env python3
"""nyl星图 — 全站界面文案与合规页正文。

一条文案维护成 (中文, English)；构建时按页面语言只取一侧，页面里不留双语。
键名按用途分组：顶栏 / 刊头 / 检索台 / 精选 / 分区 / 条目 / 弹层 / 详情页 /
分类页 / 归档 / 页脚。改文案只动这里，模板里不写死句子。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EN_DATA = ROOT / "data" / "deals_en.json"

U: dict[str, tuple[str, str]] = {
    # ---- 品牌 / 顶栏 -------------------------------------------------------
    "brand": ("nyl星图", "nyl星图"),
    "brand_sub": ("全球优惠田野指南", "A field guide to global perks"),
    "brand_aria": ("回到 nyl星图首页", "Back to the nyl星图 home page"),
    "skip_link": ("跳到主要内容", "Skip to content"),
    "nav_aria": ("分区导航", "Section navigation"),
    "nav_featured": ("本期精选", "This edition"),
    "nav_ai": ("AI", "AI"),
    "nav_crypto": ("加密", "Crypto"),
    "nav_bank": ("银行", "Banking"),
    "nav_cloud": ("主机", "Hosting"),
    "nav_esim": ("eSIM", "eSIM"),
    "nav_software": ("软件", "Apps"),
    "nav_archive": ("归档", "Archive"),
    "nav_submit": ("投稿", "Submit"),
    "nav_submit_aria": ("投稿一条优惠：在新标签页里开一条 GitHub Issue", "Submit a deal: open a GitHub issue in a new tab"),
    "menu": ("菜单", "Menu"),
    "search_open": ("搜全库", "Search"),
    "search_open_aria": ("搜索全部优惠条目", "Search every offer"),
    "lang_switch": ("EN", "中文"),
    "lang_switch_aria": ("切换到英文版", "Switch to the Chinese edition"),

    # ---- 刊头 -------------------------------------------------------------
    "hero_eyebrow": ("第 {d} 期 · 在册 {n} 条", "Edition {d} · {n} entries"),
    "hero_h1": ("把全球优惠<br>摊成一张星图", "A map of every <br>global perk"),
    "hero_lead": (
        "只收能追溯到官方条款的优惠：先读条款，再写卡片。价值、门槛、区服与截止日各占一行；"
        "点开就是领取步骤与需要当心的坑。",
        "Only offers whose terms trace back to an official page: read the terms first, then write the card. "
        "Value, gate, region and deadline each get a line; open one for the steps and the caveats.",
    ),
    "stat_active": ("进行中", "Live"),
    "stat_active_hint": ("其中 {n} 条在 {d} 天内截止", "{n} of them close within {d} days"),
    "stat_expiring": ("7 天内截止", "Closing in 7 days"),
    "stat_archived": ("已归档", "Archived"),
    "stat_total": ("在册总数", "Total entries"),
    "updated": ("最后构建 {t}（北京时间）", "Last built {t} (UTC+8)"),
    "updated_short": ("{t} 更新", "updated {t}"),

    # ---- 检索台 -----------------------------------------------------------
    "console_title": ("检索台", "The index desk"),
    "console_hint": ("即时筛选本页", "Filters this page live"),
    "search_ph": ("品牌、地区或关键词，例如「免费 VPS」", "Brand, country or keyword — try “free VPS”"),
    "search_field_aria": ("筛选当前页面的优惠条目", "Filter the offers on this page"),
    "search_modal_aria": ("搜索全部优惠条目", "Search every offer"),
    "search_btn": ("筛选", "Filter"),
    "f_cat": ("分区", "Section"),
    "all": ("全部", "All"),
    "cat_ai": ("AI", "AI"),
    "cat_crypto": ("加密", "Crypto"),
    "cat_bank": ("银行", "Banking"),
    "cat_cloud": ("主机", "Hosting"),
    "cat_esim": ("eSIM", "eSIM"),
    "cat_software": ("软件", "Apps"),
    "f_sort": ("排序", "Sort"),
    "sort_value": ("价值优先", "By value"),
    "sort_new": ("最新收录", "Newest"),
    "sort_end": ("最先截止", "Ending first"),
    "f_free": ("门槛", "Gate"),
    "free_only": ("只看真正免费", "Free only"),
    "console_status": ("本页 {n} 条", "{n} entries on this page"),
    "search_hits": ("条命中", "matches"),
    "cost_free": ("真正免费", "Free"),
    "cost_trial": ("免费试用", "Free trial"),

    # ---- 精选 -------------------------------------------------------------
    "featured_kicker": ("编辑精选", "Editor’s picks"),
    "featured_h2": ("这一期先看这几条", "Start with these"),
    "featured_note": (
        "按可预期到手价值挑选，不用抽奖上限充数；点一条跳到目录里的完整细节。",
        "Picked by realistic value, not headline ceilings. A card jumps to the full entry in the index.",
    ),
    "featured_aria": ("本期精选条目", "This edition’s picks"),
    "sec_more": ("这一期", "This edition"),
    "see_more": ("还有 {m} 条", "{m} more"),
    "see_all": ("全部 {n} 条 · {name}", "All {n} · {name}"),
    "see_all_n": ("全部 {n} 条", "All {n}"),
    "see_all_aria": ("查看{name}的全部 {n} 条", "See all {n} in {name}"),

    # ---- 分区标题与导语 ---------------------------------------------------
    "mod_ai": ("AI 与模型额度", "AI & model credits"),
    "mod_ai_desc": (
        "注册、学生认证与创业计划给出的 token、credits 和免费额度；是否绑卡、会不会自动转按量，写在卡片里。",
        "Tokens, credits and free tiers from sign-ups, student checks and startup programmes — with a note on card requirements and auto-billing.",
    ),
    "mod_crypto": ("加密空投与交易奖励", "Crypto airdrops & trading rewards"),
    "mod_crypto_desc": (
        "交易所、钱包与链上任务的新手奖励；金额、交易量、锁仓与提现条件逐条列出。",
        "New-user rewards from exchanges, wallets and on-chain quests, with amount, volume, lock-up and withdrawal terms spelled out.",
    ),
    "mod_bank": ("银行、卡与跨境汇款", "Banks, cards & transfers"),
    "mod_bank_desc": (
        "开户奖励、刷卡返现与汇款免手续费；居民身份、税号与最低存款这些硬门槛放在明面上。",
        "Account bonuses, card cashback and fee-free transfers — with residency, tax-ID and minimum-deposit gates in plain sight.",
    ),
    "mod_cloud": ("主机与云资源", "Hosting & cloud"),
    "mod_cloud_desc": (
        "免费实例、试用额度与黑五特价；CPU、内存、流量、端口与续期规则一眼看清。",
        "Free instances, trial credits and Black Friday pricing, with CPU, RAM, transfer, ports and renewal rules visible at a glance.",
    ),
    "mod_esim": ("eSIM 与漫游流量", "eSIM & roaming data"),
    "mod_esim_desc": (
        "免费试用卡、旅行套餐与本地号码；覆盖地区、有效期和是否带号码分开标注。",
        "Trial cards, travel plans and local numbers, with coverage, validity and whether a number is included noted separately.",
    ),
    "mod_software": ("软件与数字服务", "Software & digital services"),
    "mod_software_desc": (
        "学生包、订阅折扣与终身授权；平台、设备数和续费价格写在同一行。",
        "Student packs, subscription discounts and lifetime licences, with platforms, device limits and renewal prices on one line.",
    ),
    "mod_archive": ("已经结束的活动", "Closed offers"),
    "mod_archive_desc": (
        "过了截止日就移到这里：链接、条款和最后核验日期都保留，方便对照价格、判断它会不会再来。",
        "Past the deadline they move here — links, terms and last check dates kept so you can compare prices and judge a return.",
    ),
    "mod_empty": ("这个分区暂时没有符合条件的条目。换个筛选试试。", "Nothing here matches the filter. Try another."),

    # ---- 条目与折叠详情 ---------------------------------------------------
    "detail_open": ("详情", "Details"),
    "detail_close": ("收起", "Close"),
    "detail_aria": ("展开这条优惠的完整信息", "Expand the full details of this offer"),
    "actual_value": ("可预期价值", "Realistic value"),
    "verified": ("已核验", "Checked"),
    "unverified": ("待核实", "Unchecked"),
    "f_what": ("优惠内容", "What you get"),
    "f_conditions": ("参与条件", "Requirements"),
    "f_regions": ("可用地区", "Regions"),
    "f_period": ("活动期", "Run"),
    "f_steps": ("领取步骤", "Steps"),
    "f_link": ("官方链接", "Official link"),
    "f_source": ("来源", "Source"),
    "f_last_verified": ("最后核验", "Last checked"),
    "f_added": ("收录", "Added"),
    "cf_full": ("展开全文", "Read all"),
    "cf_foot": ("官方页面原文", "From the official page"),
    "go_full": ("原文", "Source"),
    "go_short": ("原文", "Source"),
    "go_aria": ("打开来源原帖（新标签页）", "Open the source post (new tab)"),
    "go_official_full": ("官网", "Official"),
    "go_official_short": ("官网", "Official"),
    "go_official_aria": ("打开官方活动页（新标签页）", "Open the official page (new tab)"),
    "see_official": ("打开官方页面", "Open the official page"),
    "url_copy_aria": ("复制官方链接", "Copy the official link"),
    "copy_done": ("已复制链接", "Link copied"),
    "copy_manual": ("请手动复制", "Copy it manually"),
    "dp_permalink": ("独立页面", "Permalink"),
    "dp_permalink_aria": ("打开「{t}」的独立页面", "Open the standalone page for {t}"),
    "ongoing": ("长期有效", "Ongoing"),
    "ends_today": ("今天截止", "Ends today"),
    "ends_tomorrow": ("明天截止", "Ends tomorrow"),
    "ended_word": ("已结束", "Ended"),
    "pd_to": ("至", "to"),
    "pd_ongoing": ("长期", "Open-ended"),
    "pd_tbd": ("待定", "TBD"),
    "aff_badge": ("推广", "Ad"),
    "aff_badge_full": ("推广链接", "Sponsored link"),
    "aff_note": (
        "这个按钮是推广链接，我们可能获得佣金；是否收录、怎么写不受佣金影响。",
        "This button is a sponsored link and we may earn a commission. Listing and wording are not affected.",
    ),

    # ---- 搜索弹层 ---------------------------------------------------------
    "modal_title": ("全库检索", "Search the atlas"),
    "modal_aria": ("搜索全部优惠条目", "Search every offer"),
    "close": ("关闭", "Close"),
    "f_time": ("收录时间", "Added"),
    "time_all": ("不限", "Any time"),
    "time_24h": ("24 小时", "24 hours"),
    "time_48h": ("48 小时", "48 hours"),
    "time_7d": ("7 天", "7 days"),
    "time_past": ("已截止", "Closed"),
    "f_cost": ("花费", "Cost"),
    "f_verify": ("核验", "Checked"),
    "reset": ("清除条件", "Reset"),
    "done": ("完成", "Done"),

    # ---- 投稿弹层 ---------------------------------------------------------
    "submit_title": ("投稿与纠错", "Submit or correct"),
    "submit_aria": ("投稿一条优惠，或反馈写错的地方", "Submit an offer or report a mistake"),
    "submit_name": ("名称", "Name"),
    "submit_ph_name": ("品牌或活动名", "Brand or offer"),
    "submit_link": ("链接", "Link"),
    "submit_ph_link": ("https://…", "https://…"),
    "submit_region": ("区服", "Region"),
    "submit_notes": ("备注", "Notes"),
    "submit_ph_region": ("美区 / 英区 / 全球", "US / UK / Global"),
    "submit_ph_notes": ("补充：金额、门槛、你踩过的坑", "Notes: amount, requirements, pitfalls"),
    "submit_hint": (
        "提交后会在 GitHub Issue 里生成一份草稿，你确认发布后才公开；请不要填写私人信息。",
        "This opens a prefilled GitHub issue that you publish yourself. Do not include personal details.",
    ),
    "submit_send": ("生成 Issue", "Open issue"),
    "submit_need_name": ("请填写名称。", "Add a name."),
    "submit_need_link": ("请填写链接。", "Add a link."),
    "submit_success": ("已在新标签页打开 GitHub Issue，确认发布即送达。", "The GitHub issue is open in a new tab — publish it to send."),
    "submit_again": ("再投一条", "Submit another"),
    "submit_failed": ("没能打开，请直接到仓库开 Issue。", "Could not open it — file an issue directly."),

    # ---- 详情页 -----------------------------------------------------------
    "dp_back": ("回到目录", "Back to the index"),
    "dp_back_aria": ("返回 nyl星图首页", "Back to the nyl星图 home page"),
    "dp_crumb_aria": ("面包屑", "Breadcrumb"),
    "dp_crumb_home": ("首页", "Home"),
    "dp_switch": ("English", "中文"),
    "dp_switch_aria": ("读这一条的英文版", "Read this entry in English"),
    "dp_switch_aria_zh": ("读这一条的中文版", "Read this entry in Chinese"),
    "page_switch_aria": ("读这一页的英文版", "Read this page in English"),
    "page_switch_aria_zh": ("读这一页的中文版", "Read this page in Chinese"),
    "dp_status_active": ("进行中", "Live"),
    "dp_status_soon": ("即将截止", "Closing soon"),
    "dp_status_expired": ("已结束", "Closed"),
    "dp_archived": ("已于 {d} 结束；页面保留作对照。", "Closed on {d}; kept for reference."),
    "dp_facts_status": ("状态", "Status"),
    "dp_facts_deadline": ("截止", "Deadline"),
    "dp_facts_period": ("活动期", "Run"),
    "dp_facts_check": ("核验", "Checked"),
    "dp_facts_cost": ("花费", "Cost"),
    "dp_facts_value": ("价值", "Value"),
    "dp_facts_kyc": ("KYC", "KYC"),
    "dp_highlight": ("一句话", "In one line"),
    "dp_content": ("活动说明", "What it is"),
    "dp_risk": ("需要当心", "Watch out"),
    "dp_eligibility": ("参与资格", "Eligibility"),
    "dp_source_block": ("出处与时间", "Source & dates"),
    "dp_official": ("打开官方页面", "Open the official page"),
    "dp_source_post": ("打开原帖", "Open the source post"),
    "dp_more": ("同一分区还能看", "More in this section"),
    "dp_more_all": ("整个分区", "The whole section"),
    "dp_related_aria": ("同分区的其他条目", "Other entries in this section"),
    "dp_link_aria": ("打开外部链接", "Open an external link"),
    "dp_deadline_left": ("剩 {n} 天", "{n} days left"),
    "dp_deadline_only": ("截止 {d}", "Ends {d}"),
    "dp_deadline_ended": ("{d} 已结束", "Ended {d}"),
    "alt_head": ("这一条结束了，可以看这些还在的", "This one closed — try these live offers"),
    "alt_aria": ("替代推荐", "Alternatives"),

    # ---- 分类页 -----------------------------------------------------------
    "cat_kicker": ("分区目录", "Section index"),
    "cat_count": ("{n} 条在册", "{n} entries"),
    "cat_sort_note": ("按综合分排序", "Ordered by our score"),
    "cat_compare_link": ("这个分区的对比表", "Comparison table for this section"),
    "cat_other": ("其他分区", "Other sections"),
    "cat_aria": ("分区导航", "Section navigation"),
    "cat_all_home": ("回总目录", "Back to the index"),
    "cat_empty": ("这个分区暂时没有在效条目。", "No live entries in this section yet."),
    "cat_archive_note": ("另有 {n} 条已经结束。", "{n} more have closed."),
    "cat_archive_link": ("看归档", "See the archive"),
    "cat_open": ("进入分区", "Open the section"),
    "cat_switch_aria": ("读这一页的英文版", "Read this page in English"),
    "cat_switch_aria_zh": ("读这一页的中文版", "Read this page in Chinese"),
    "cat_faq_h2": ("常见问题", "Common questions"),
    "cat_latest_h2": ("最新收录", "Recently added"),
    "cat_latest_note": ("这个分区最近入库的三条。", "The three newest entries here."),

    # ---- 归档页 -----------------------------------------------------------
    "archive_title": ("已结束的优惠 · nyl星图", "Closed offers · nyl星图"),
    "archive_desc": (
        "nyl星图的已结束活动档案：保留链接、条款与最后核验日期，用来对照价格、判断活动是否会再来。",
        "The closed-offer archive: links, terms and last check dates kept for price comparison and for judging whether an offer returns.",
    ),
    "archive_h1": ("已结束", "Closed"),
    "archive_lead": (
        "这里留着 {n} 条过了截止日的活动。它们不再能领，但链接与条款还在，可以对照价格、看看有没有替代。",
        "{n} offers are past their deadline. They can no longer be claimed, but links and terms remain for comparison and alternatives.",
    ),
    "archive_count": ("{n} 条", "{n} entries"),
    "archive_sort_note": ("按截止日倒序", "Newest deadline first"),
    "archive_aria": ("归档导航", "Archive navigation"),
    "archive_switch_aria": ("读这一页的英文版", "Read this page in English"),
    "archive_switch_aria_zh": ("读这一页的中文版", "Read this page in Chinese"),
    "archive_home_link": ("回总目录", "Back to the index"),
    "archive_see_all": ("全部 {n} 条归档", "All {n} closed"),
    "archive_see_all_aria": ("查看全部 {n} 条已结束的优惠", "See all {n} closed offers"),
    "archive_kicker": ("档案", "Archive"),

    # ---- 页脚与合规 -------------------------------------------------------
    "foot_brand": ("© {y} nyl星图", "© {y} nyl星图"),
    "foot_updated": ("数据截至 {t}", "Data as of {t}"),
    "foot_top": ("回到顶部", "Back to top"),
    "foot_statement": (
        "一个人工核验的优惠目录：只收能追到官方条款的活动，过期不删、移入归档。没有账号、没有追踪脚本。",
        "A hand-checked directory: only offers whose terms can be traced, never deleted when they end. No accounts, no tracking scripts.",
    ),
    "foot_h_sections": ("分区", "Sections"),
    "foot_h_site": ("站点", "Site"),
    "foot_h_about": ("说明", "About"),
    "foot_index": ("总目录", "Full index"),
    "foot_archive": ("已结束", "Closed"),
    "foot_submit": ("投稿与纠错", "Submit & corrections"),
    "legal_about": ("关于", "About"),
    "legal_privacy": ("隐私", "Privacy"),
    "legal_disclosure": ("披露", "Disclosure"),
    "legal_aria": ("站点说明", "Site information"),
    "legal_updated": ("本页更新于 {d}", "Page updated {d}"),
    "legal_nav_aria": ("页面内导航", "On this page"),
    "cookie_settings": ("Cookie 设置", "Cookie settings"),
    "cookie_settings_aria": ("打开 Cookie 同意设置", "Open cookie settings"),

    # ---- 专辑 / 对比 / 订阅源 ---------------------------------------------
    "nav_collections": ("专辑", "Collections"),
    "nav_compare": ("对比", "Compare"),
    "foot_h_feeds": ("订阅", "Feeds"),
    "foot_rss": ("RSS 订阅", "RSS feed"),
    "foot_json": ("JSON Feed", "JSON Feed"),
    "home_coll_kicker": ("场景专辑", "Collections"),
    "home_coll_h2": ("按处境挑，不按品牌挑", "Pick by your situation, not by brand"),
    "home_coll_note": (
        "十二个入口：零门槛、中国可办、高价值、即将截止、免费 eSIM 与永久免费云……",
        "Twelve ways in: no strings, mainland-friendly, high value, closing soon, free eSIM, always-free cloud and more.",
    ),
    "home_coll_all": ("全部专辑", "All collections"),
    "home_coll_aria": ("场景专辑入口", "Collection shortcuts"),
    "home_cmp_link": ("分区横向对比表", "Comparison tables"),
    "home_cmp_note": ("六个分区同屏比价值、门槛与截止", "Compare value, gate and deadline across all six sections"),

    # ---- 详情页结论卡 -----------------------------------------------------
    "verdict_h": ("四行结论", "At a glance"),
    "verdict_value": ("能拿多少", "What you get"),
    "verdict_who": ("谁能办", "Who can apply"),
    "verdict_deadline": ("何时截止", "Deadline"),
    "verdict_checked": ("最后核验", "Last checked"),
    "verdict_who_none": ("无需 KYC，地区不限", "No KYC, no region limit"),
    "ath_badge": ("历史最高", "All-time high"),
    "ath_site_badge": ("同品牌在册最高", "Brand high, listed"),
    "ath_note_site": (
        "在本站收录的同品牌条目里，这一条的额度最高（按可预期价值）。",
        "Highest expected value among this brand's entries listed here.",
    ),
    "ath_note_hist": ("历史最高 {v}（{d}）", "All-time high {v} ({d})"),
    "invite_head": ("邀请链接与邀请码", "Invite link and code"),
    "invite_link": ("用本站邀请链接", "Use our invite link"),
    "invite_code": ("邀请码", "Invite code"),
    "invite_copy_aria": ("复制邀请码 {c}", "Copy invite code {c}"),
    "invite_note": (
        "通过邀请链接或邀请码注册，双方可能获得奖励，本站可能获得推荐奖励；你的费用不变。",
        "Registering through the invite link or code may reward both sides and we may receive a referral reward; your cost is unchanged.",
    ),
    "invite_official": (
        "上方的官方按钮不经过任何邀请参数，两边都用同一条条款。",
        "The official button above carries no invite parameters; both paths use the same terms.",
    ),

    # ---- 专辑页 -----------------------------------------------------------
    "coll_kicker": ("场景专辑", "Collection"),
    "coll_count": ("{n} 条在册", "{n} entries"),
    "coll_sort_value": ("按可预期价值排序", "Ordered by expected value"),
    "coll_sort_end": ("按截止时间从近到远", "Soonest deadline first"),
    "coll_sort_new": ("按收录时间倒序", "Newest first"),
    "coll_other": ("其他专辑", "Other collections"),
    "coll_home": ("回总目录", "Back to the index"),
    "coll_compare": ("看分区横向对比表", "See the comparison tables"),
    "coll_index_h1": ("场景专辑：按你的处境挑", "Collections: pick by your situation"),
    "coll_index_title": ("场景专辑：零门槛、中国可办、高价值与即将截止 · nyl星图",
                         "Collections: free, China-friendly, high value and closing soon · nyl星图"),
    "coll_index_lead": (
        "同一个库，换十二种问法：不绑卡能拿什么、大陆证件能办什么、哪几条快截止、免费 eSIM 与永久免费云分别有哪些。",
        "One library, twelve questions: what needs no card, what a mainland ID can claim, what closes soon, and where the free eSIM and always-free cloud offers are.",
    ),
    "coll_index_desc": (
        "nyl星图的场景专辑入口：零门槛免费、中国大陆身份可办、≥$100 高价值、30 天内截止、免费 eSIM、永久免费云、AI 额度、学生优惠等十二个主题，逐条附门槛与截止时间。",
        "Twelve themed collections from nyl星图: no-strings free offers, mainland-ID friendly, $100+, closing within 30 days, free eSIM, always-free cloud, AI credits and student deals, each with gate and deadline.",
    ),
    "coll_index_kicker": ("场景索引", "Collection index"),
    "coll_switch_aria": ("读这一页的英文版", "Read this page in English"),
    "coll_switch_aria_zh": ("读这一页的中文版", "Read this page in Chinese"),
    "coll_deals_in": ("本专辑共 {n} 条", "{n} entries in this collection"),

    # ---- 对比页 -----------------------------------------------------------
    "cmp_kicker": ("横向对比", "Comparison"),
    "cmp_h1": ("分区横向对比：价值、门槛、截止一览", "Side by side: value, gate and deadline by section"),
    "cmp_title": ("AI、eSIM、云主机、银行优惠横向对比表 · nyl星图",
                  "Comparison tables for AI, eSIM, cloud and banking offers · nyl星图"),
    "cmp_lead": (
        "每个分区取可预期价值最高的 {n} 条排成一张表。第一列是条目名，后面依次是价值、门槛、地区、截止与官方直达；读屏按行朗读，表头带列范围。",
        "The top {n} entries by expected value in each section, one table each: offer name first, then value, gate, region, deadline and a direct official link. Screen readers announce row by row with column scopes.",
    ),
    "cmp_desc": (
        "AI、eSIM、云主机、银行、加密与软件六个分区的横向对比表：可预期价值、KYC 与身份门槛、可用地区、截止时间与官方直达链接。",
        "Comparison tables for all six sections — AI, eSIM, cloud, banking, crypto and software — with expected value, KYC and identity gates, regions, deadlines and direct official links.",
    ),
    "cmp_jump": ("跳到分区", "Jump to a section"),
    "cmp_col_item": ("条目", "Offer"),
    "cmp_col_value": ("价值", "Value"),
    "cmp_col_gate": ("门槛（KYC / 身份）", "Gate (KYC / ID)"),
    "cmp_col_region": ("地区", "Region"),
    "cmp_col_end": ("截止", "Deadline"),
    "cmp_col_link": ("直达", "Direct"),
    "cmp_link_text": ("官方页", "Official"),
    "cmp_link_text_src": ("原帖", "Source post"),
    "cmp_link_aria": ("在新标签页打开「{t}」的官方页面", "Open the official page for {t} in a new tab"),
    "cmp_caption": ("{c}：按可预期价值取前 {n} 条（{d} 更新）",
                    "{c}: top {n} by expected value (updated {d})"),
    "cmp_empty": ("这个分区暂时没有可对比的在效条目。", "No live entries to compare in this section yet."),
    "cmp_method": ("怎么读这张表", "How to read this table"),
    "cmp_method_note": (
        "「价值」是按官网条款折算的可预期到手价值，不是保证；「门槛」先看 KYC 一级，再对照条目详情里的身份、入金与居住要求；「截止」为活动结束日期，长期有效的写「长期」。",
        "Value is the realistic amount implied by the official terms, not a promise. Gate starts with the KYC level; identity, funding and residency requirements sit on each entry. Deadline is the offer's end date; open-ended offers say so.",
    ),

    # ---- 订阅源 -----------------------------------------------------------
    "feed_title": ("nyl星图 · 最新优惠", "nyl星图 · Latest offers"),
    "feed_desc": (
        "nyl星图最新收录的全球优惠：价值、门槛、地区与截止时间，逐条回到官方页面。",
        "The newest offers listed on nyl星图, with value, gate, region and deadline, each linking to its official page.",
    ),
}

# 花费类型的中英对照（数据里存中文枚举，英文页翻译）
COST_EN = {
    "真正免费": "Free",
    "免费试用": "Free trial",
    "需要充值": "Deposit required",
    "需要交易量": "Volume required",
    "需要邀请条件": "Invite required",
}

CAT_EN = {
    "ai": ("AI tools", "AI"),
    "crypto": ("Crypto", "Crypto"),
    "bank": ("Banking", "Banking"),
    "cloud": ("Cloud & VPS", "Hosting"),
    "esim": ("eSIM", "eSIM"),
    "software": ("Software", "Apps"),
}

# ---------------------------------------------------------------- 场景专辑
# 每条专辑只靠 deals.json 的既有字段筛选（见 build_site.collection_match），不手工点名条目：
# 数据变了，专辑跟着变，不会出现「页面写着 8 条、库里只剩 3 条」的错位。
COLLECTIONS: list[dict] = [
    {
        "slug": "free-zero",
        "short": ("零门槛", "No strings"),
        "h1": ("零门槛免费：不用绑卡、不用 KYC", "No strings: free with no card and no KYC"),
        "title": ("零门槛免费：不绑卡、不用 KYC 的优惠清单 · nyl星图",
                  "Free with no card and no KYC · nyl星图"),
        "lead": (
            "只要一个邮箱就能开始：不绑卡、不交证件、不押金。按可预期价值排序，每条的领取步骤与暗坑都在详情页里。",
            "Start with nothing but an email: no card, no ID documents, no deposit. Sorted by expected value, with the steps and caveats on each entry's own page.",
        ),
        "desc": (
            "nyl星图零门槛专辑：不收卡、不做 KYC 的免费额度、免费流量与免费软件，逐条标明领取条件、地区限制与截止时间。",
            "Free offers with no card and no KYC: credits, data and software you can claim with just an email, with requirements, regions and deadlines on every entry.",
        ),
    },
    {
        "slug": "china-ok",
        "short": ("中国可办", "China-friendly"),
        "h1": ("中国大陆身份或护照能办", "Claimable with a mainland Chinese ID or passport"),
        "title": ("中国大陆身份或护照能办的海外优惠 · nyl星图",
                  "Overseas offers a mainland Chinese ID or passport can claim · nyl星图"),
        "lead": (
            "把「大陆证件可 KYC」与「大陆证件 + 海外条件」放在一起：护照、身份证、地址证明分别要哪一样，条目里写清楚；要海外地址或税号的也照实标出。",
            "Two groups in one place: offers that accept mainland documents for KYC, and those that accept them plus an overseas condition. Each entry says whether it needs a passport, an ID card or proof of address, and flags any overseas address or tax number.",
        ),
        "desc": (
            "大陆身份能办的海外银行、券商、交易所与 eSIM 优惠：标明护照、身份证、地址证明与海外税号要求，附截止时间与领取步骤。",
            "Overseas banking, brokerage, exchange and eSIM offers a mainland Chinese identity can claim, with passport, ID, address and foreign tax-number requirements plus deadlines and steps.",
        ),
    },
    {
        "slug": "high-value",
        "short": ("≥$100", "$100+"),
        "h1": ("单笔价值 ≥$100 的高价值条目", "Entries worth $100 or more"),
        "title": ("单笔价值 ≥$100 的高价值优惠 · nyl星图", "Offers worth $100 or more · nyl星图"),
        "lead": (
            "按可预期到手价值排序。金额是官网条款折算出的大致上限或期望值，不是保证；门槛、锁定期与到账方式都写在卡片上，别只看大字。",
            "Ordered by realistic expected value. Amounts are the upper bound or expected value implied by the official terms, not a promise; gates, lock-ups and payout timing are on every card.",
        ),
        "desc": (
            "nyl星图高价值专辑：单笔可预期价值不低于 100 美元的银行开户奖、券商奖励、云额度与 AI 抵扣，标明门槛、锁定期与到账时间。",
            "High-value offers on nyl星图: bank bonuses, brokerage rewards, cloud credits and AI allowances worth $100 or more, with gates, lock-ups and payout timing.",
        ),
    },
    {
        "slug": "closing-30d",
        "short": ("快截止", "Closing soon"),
        "h1": ("30 天内截止：先处理快过期的", "Closing within 30 days: handle these first"),
        "title": ("30 天内截止的优惠：按截止日期排 · nyl星图",
                  "Offers closing within 30 days, soonest first · nyl星图"),
        "lead": (
            "按截止日期从近到远排，剩几天写在每一行；已经结束的条目不在这里，去归档页查。",
            "Sorted by end date, soonest first, with the days left on every row. Closed offers are not listed here; they live in the archive.",
        ),
        "desc": (
            "30 天内截止的全球优惠清单：按剩余天数排序，逐条写明价值、门槛与截止日，避免错过开户奖、免费额度与 eSIM 试用。",
            "Offers closing within 30 days, sorted by days remaining, with value, gate and end date on each so no bonus or trial is missed.",
        ),
    },
    {
        "slug": "esim-free",
        "short": ("免费 eSIM", "Free eSIM"),
        "h1": ("免费 eSIM 流量与试用卡", "Free eSIM data and trial cards"),
        "title": ("免费 eSIM 流量与试用卡合集 · nyl星图", "Free eSIM data and trial cards · nyl星图"),
        "lead": (
            "落地就能用的试用流量、免费漫游包与带号码的 eSIM；覆盖地区、有效期、是否含号码与热点支持逐条列出。",
            "Trial data, free roaming packs and eSIMs that come with a number. Coverage, validity, whether a number is included and hotspot support each get a line.",
        ),
        "desc": (
            "免费 eSIM 与试用流量合集：旅行试用卡、免费漫游包与带号码的 eSIM，标明覆盖地区、有效期、号码与热点支持。",
            "Free eSIM offers and trial data: travel trial cards, free roaming packs and eSIMs with a number, with coverage, validity, number and hotspot support.",
        ),
    },
    {
        "slug": "cloud-always-free",
        "short": ("永久免费云", "Always-free cloud"),
        "h1": ("永久免费云主机与 VPS", "Always-free cloud hosts and VPS"),
        "title": ("永久免费云主机与免费 VPS 合集 · nyl星图", "Always-free cloud hosts and free VPS · nyl星图"),
        "lead": (
            "真正长期免费（不是 30 天试用）的实例与额度：CPU、内存、流量、机房与续期条件都写全，方便直接横向比。",
            "Instances and allowances that stay free (not a 30-day trial): CPU, RAM, transfer, location and renewal terms are spelled out for direct comparison.",
        ),
        "desc": (
            "永久免费云主机与免费 VPS 清单：长期免费实例、免费额度与开发者套餐，附 CPU、内存、流量、机房位置与续期条件。",
            "Always-free cloud hosts and free VPS: long-term free instances, allowances and developer tiers, with CPU, RAM, transfer, location and renewal terms.",
        ),
    },
    {
        "slug": "ai-credits",
        "short": ("AI 额度", "AI credits"),
        "h1": ("AI 工具免费额度", "Free AI credits"),
        "title": ("AI 工具免费额度：token、credits 与试用 · nyl星图",
                  "Free AI credits: tokens, credits and trials · nyl星图"),
        "lead": (
            "注册就能拿的 token、credit 与免费套餐；要不要绑卡、额度多久过期、会不会自动扣费，逐条写明。",
            "Tokens, credits and free plans you can claim at sign-up, with a note on card requirements, how long the credit lasts and whether billing starts automatically.",
        ),
        "desc": (
            "AI 工具免费额度合集：模型 API、编程助手、图像与语音服务的免费 token、credits 和学生套餐，附绑卡要求与截止时间。",
            "Free AI credits: tokens, credits and student plans for model APIs, coding assistants, image and voice tools, with card requirements and deadlines.",
        ),
    },
    {
        "slug": "student",
        "short": ("学生", "Students"),
        "h1": ("学生与教育优惠", "Student and education offers"),
        "title": ("学生与教育优惠：软件、云额度与订阅折扣 · nyl星图",
                  "Student offers: software, cloud credits and subscriptions · nyl星图"),
        "lead": (
            "教育邮箱、学生认证能拿的软件授权、云额度与订阅折扣；毕业之后还能不能用，也写在条目里。",
            "Software licences, cloud credits and subscription discounts available with an education email or student verification, including whether they survive graduation.",
        ),
        "desc": (
            "学生与教育优惠合集：教育邮箱可领的软件授权、云额度与订阅折扣，标明认证方式、毕业后的有效期与截止时间。",
            "Student and education offers: software licences, cloud credits and subscription discounts for education emails, with verification, post-graduation validity and deadlines.",
        ),
    },
    {
        "slug": "no-card",
        "short": ("不绑卡", "No card"),
        "h1": ("不用绑卡的免费条目", "Free offers that never ask for a card"),
        "title": ("不用绑卡的免费优惠：不押金、不入金 · nyl星图",
                  "Free offers with no card, no deposit · nyl星图"),
        "lead": (
            "不要求信用卡、不要求押金的免费条目；需要入金、先消费或订购付费套餐的都不在这一页。",
            "Free entries that ask for neither a credit card nor a deposit. Anything needing a top-up, a purchase or a paid plan stays out of this list.",
        ),
        "desc": (
            "不用绑卡的免费优惠清单：不押金、不入金、不订购付费套餐的免费额度与试用，逐条附领取条件与截止时间。",
            "Free offers that never ask for a card: credits and trials with no deposit, no top-up and no paid plan, each with its requirements and deadline.",
        ),
    },
    {
        "slug": "crypto-signup",
        "short": ("加密新人", "Crypto sign-up"),
        "h1": ("加密交易所新人奖励", "Crypto exchange sign-up rewards"),
        "title": ("加密交易所与钱包新人奖励合集 · nyl星图",
                  "Crypto exchange and wallet sign-up rewards · nyl星图"),
        "lead": (
            "注册、入金或完成首笔交易能拿的奖励；交易量门槛、锁仓、提现与地区限制写在前面。",
            "Rewards for registering, depositing or making a first trade. Volume thresholds, lock-ups, withdrawal rules and regional limits come first.",
        ),
        "desc": (
            "加密交易所与钱包的新人奖励：注册赠金、首笔交易奖励与积分计划，标明交易量、锁仓、提现与地区限制。",
            "Crypto exchange and wallet sign-up rewards: registration bonuses, first-trade rewards and points programmes, with volume, lock-up, withdrawal and regional terms.",
        ),
    },
    {
        "slug": "bank-bonus",
        "short": ("开户奖", "Bank bonus"),
        "h1": ("银行开户奖励 ≥$100", "Bank account bonuses of $100 or more"),
        "title": ("银行开户奖励 ≥$100：直存与锁定期一览 · nyl星图",
                  "Bank account bonuses of $100 or more, with direct-deposit and lock-up terms · nyl星图"),
        "lead": (
            "开户、直存或刷卡能拿的现金奖励；居民身份、税号、最低存款与到账时间都标在每一行。",
            "Cash bonuses for opening an account, setting up direct deposit or spending on a card, with residency, tax number, minimum deposit and payout timing on every row.",
        ),
        "desc": (
            "银行开户奖励合集：100 美元以上的开户、直存与刷卡奖励，标明居民身份、税号、最低存款、锁定期与到账时间。",
            "Bank account bonuses of $100 or more for opening, direct deposit or card spend, with residency, tax number, minimum deposit, lock-up and payout timing.",
        ),
    },
    {
        "slug": "new-week",
        "short": ("本周新收录", "New this week"),
        "h1": ("本周新收录", "New this week"),
        "title": ("本周新收录的优惠：最近 7 天 · nyl星图", "Offers added in the last 7 days · nyl星图"),
        "lead": (
            "最近 7 天进目录的条目，按入库时间倒序；先看有没有刚好赶上截止的。",
            "Everything added to the directory in the last seven days, newest first. Check first for anything about to close.",
        ),
        "desc": (
            "nyl星图本周新收录：最近 7 天新增的全球优惠，按入库时间排序，附价值、门槛、地区与截止时间。",
            "New on nyl星图: offers added in the last seven days, newest first, with value, gate, region and deadline.",
        ),
    },
]

COLLECTION_BY_SLUG = {item["slug"]: item for item in COLLECTIONS}

# ---------------------------------------------------------------- 分类页文案
CATEGORY_PAGE: dict[str, dict[str, tuple[str, str]]] = {
    "ai": {
        "h1": ("AI 工具与模型额度", "AI tools and model credits"),
        "title": ("AI 工具与模型额度：免费 token、credits 与试用 · nyl星图",
                  "AI tools and model credits: free tokens, credits and trials · nyl星图"),
        "lead": (
            "从大模型 API 到写代码、做图、做语音的应用：这里按「注册就能拿到的额度」排序，"
            "每条写清要不要绑卡、额度怎么用、到期后会不会自动扣费。",
            "From model APIs to coding, image and voice tools: ordered by the credit you can actually claim at sign-up, "
            "with a note on card requirements, how the credit is spent and whether billing starts automatically.",
        ),
        "desc": (
            "人工核验的 AI 工具额度目录：模型 API、编程助手、图像与语音服务的免费 token、credits 和学生优惠，"
            "附参与条件、地区限制与截止时间。",
            "A checked directory of AI credits: free tokens, credits and student plans for model APIs, coding assistants, "
            "image and voice tools, with requirements, regions and deadlines.",
        ),
    },
    "crypto": {
        "h1": ("加密空投与交易奖励", "Crypto airdrops and trading rewards"),
        "title": ("加密空投与交易所新人奖励 · nyl星图", "Crypto airdrops and exchange sign-up rewards · nyl星图"),
        "lead": (
            "交易所、钱包与链上任务给新用户的奖励。金额与交易量门槛写在前面，"
            "锁仓、提现与地区限制写在后面，避免只看到大字标题就开号。",
            "New-user rewards from exchanges, wallets and on-chain quests. The amount and volume gate come first; "
            "lock-ups, withdrawal rules and regional limits follow, so the headline is not the whole story.",
        ),
        "desc": (
            "加密交易所与钱包的新人奖励档案：注册赠金、交易返佣、空投任务与积分计划，"
            "逐条写明交易量、锁仓、提现与地区限制。",
            "A record of crypto sign-up rewards: registration bonuses, trading rebates, airdrop quests and points programmes, "
            "with volume, lock-up, withdrawal and regional terms for each.",
        ),
    },
    "bank": {
        "h1": ("银行、卡与跨境汇款", "Banks, cards and cross-border transfers"),
        "title": ("海外银行开户奖励、虚拟卡与汇款优惠 · nyl星图",
                  "Overseas bank bonuses, virtual cards and transfer deals · nyl星图"),
        "lead": (
            "开户奖励、刷卡返现与汇款免手续费。这里的条目几乎都带身份门槛："
            "居民身份、税号、最低存款与直接入账要求，逐条写在卡片上。",
            "Account bonuses, card cashback and fee-free transfers. Almost every entry carries an identity gate — "
            "residency, tax ID, minimum deposit or direct deposit — and each one is written on the card.",
        ),
        "desc": (
            "海外银行开户奖励与跨境汇款优惠：支票账户、储蓄账户、虚拟卡返现与汇款免手续费，"
            "标明居民身份、税号与最低存款要求。",
            "Overseas bank bonuses and transfer deals: checking and savings accounts, virtual-card cashback and fee-free remittances, "
            "with residency, tax-ID and minimum-deposit requirements.",
        ),
    },
    "cloud": {
        "h1": ("主机、VPS 与云资源", "Hosting, VPS and cloud resources"),
        "title": ("免费 VPS、永久免费云主机与黑五折扣 · nyl星图",
                  "Free VPS, always-free cloud and Black Friday hosting · nyl星图"),
        "lead": (
            "永久免费实例、试用额度、学生包与节日特价。规格（CPU / 内存 / 流量）、"
            "机房位置、端口限制与续期方式一律写全，方便直接横向比较。",
            "Always-free instances, trial credits, student packs and seasonal pricing. Specs (CPU, RAM, transfer), "
            "locations, port limits and renewal rules are all spelled out for direct comparison.",
        ),
        "desc": (
            "云主机与 VPS 优惠目录：永久免费实例、试用额度、学生包与黑五折扣，"
            "附 CPU、内存、流量、机房位置与续期条件。",
            "Cloud and VPS offers: always-free instances, trial credits, student packs and Black Friday deals, "
            "with CPU, RAM, transfer, location and renewal terms.",
        ),
    },
    "esim": {
        "h1": ("eSIM 与漫游流量", "eSIM and roaming data"),
        "title": ("免费 eSIM 流量与旅行套餐 · nyl星图", "Free eSIM data and travel plans · nyl星图"),
        "lead": (
            "免费试用流量、旅行套餐与带本地号码的卡。覆盖地区、有效期、"
            "是否含号码、能否开热点分别列出，选卡时不用再翻三遍官网。",
            "Trial data, travel plans and cards that come with a local number. Coverage, validity, "
            "whether a number is included and hotspot support each get their own line.",
        ),
        "desc": (
            "eSIM 与漫游流量目录：免费试用卡、旅行套餐、本地号码与漫游包，"
            "标明覆盖地区、有效期、号码与热点支持。",
            "eSIM and roaming data: trial cards, travel plans, local numbers and roaming packs, "
            "with coverage, validity, number and hotspot details.",
        ),
    },
    "software": {
        "h1": ("软件、订阅与数字服务", "Software, subscriptions and digital services"),
        "title": ("学生软件、开发者礼包与订阅折扣 · nyl星图",
                  "Student software, developer packs and subscription deals · nyl星图"),
        "lead": (
            "学生包、开发者计划、订阅折扣与终身授权。平台、设备数、"
            "续费价格和毕业后是否失效写在同一条里，不把关键条件藏进小字。",
            "Student packs, developer programmes, subscription discounts and lifetime licences. Platforms, device limits, "
            "renewal prices and what happens after graduation sit in the same line.",
        ),
        "desc": (
            "软件与数字服务优惠：学生包、开发者计划、订阅折扣与终身授权，"
            "附平台支持、设备数、续费价格与资格有效期。",
            "Software and digital-service deals: student packs, developer programmes, subscription discounts and lifetime licences, "
            "with platforms, device limits, renewal prices and eligibility windows.",
        ),
    },
}

# ---------------------------------------------------------------- 分类页小节
# key 只用于把条目分桶（见 build_site.sect_match），改文案不要改 key。
CAT_SECTIONS: dict[str, list[dict[str, object]]] = {
    "ai": [
        {"key": "free",
         "h2": ("注册即得的额度", "Credits you get at sign-up"),
         "lead": ("新账号直接到账的 token 与 credits。先看要不要绑卡、额度有效期多久，再决定用哪个邮箱注册。",
                  "Tokens and credits that land in a new account. Check the card requirement and the expiry before choosing an email.")},
        {"key": "student",
         "h2": ("学生与教育认证", "Student and education"),
         "lead": ("学校邮箱或在读证明换来的订阅与额度。毕业、休学或换邮箱之后会怎样，写在每一条里。",
                  "Subscriptions and credits claimed with a school email or proof of enrolment, including what happens after graduation.")},
        {"key": "coding",
         "h2": ("写代码与跑智能体", "Coding and agents"),
         "lead": ("编程助手、代码审查与自动化 Agent 的免费额度；适合先在自己的仓库里跑一遍再订阅。",
                  "Free usage for coding assistants, review tools and autonomous agents — try them on your own repo first.")},
        {"key": "ending",
         "h2": ("30 天内到期", "Closing within 30 days"),
         "lead": ("带明确截止日的活动，先到先得；卡片上的天数按官方日期换算。",
                  "Offers with a firm deadline, first come first served; the day count is derived from the official date.")},
        {"key": "deposit",
         "h2": ("要充值、交易量或邀请", "Deposit, volume or invite"),
         "lead": ("充值返赠、邀请奖励与年付折扣。门槛和追回条件都写清楚，再决定值不值得开新号。",
                  "Top-up bonuses, referral rewards and annual discounts — with thresholds and clawback terms before you open an account.")},
        {"key": "more",
         "h2": ("其余在效条目", "Still live"),
         "lead": ("其他仍在进行中的 AI 优惠，按综合分排序。", "The rest of the live AI offers, ordered by our score.")},
    ],
    "esim": [
        {"key": "free",
         "h2": ("免费试用流量", "Free trial data"),
         "lead": ("新用户能直接领的流量。多数不用当场付费，但要留意是否需要绑定支付方式或首单消费。",
                  "Data a new user can claim outright. Most need no payment up front, but watch for a saved card or a first purchase.")},
        {"key": "destinations",
         "h2": ("按目的地挑卡", "By destination"),
         "lead": ("日本、美国、欧洲、东南亚等地的旅行套餐与本地卡，覆盖范围与有效期逐条写明。",
                  "Travel plans and local cards for Japan, the US, Europe and Southeast Asia, with coverage and validity on each line.")},
        {"key": "china",
         "h2": ("中国大陆与港澳可用", "Mainland China, Hong Kong and Macau"),
         "lead": ("能在中国大陆或港澳使用的卡与漫游包，含是否需要实名、能否访问常用服务。",
                  "Cards and roaming packs usable in mainland China, Hong Kong or Macau, including ID checks and service access.")},
        {"key": "euicc",
         "h2": ("eUICC、转卡与保号", "eUICC, transfers and keeping a number"),
         "lead": ("把现有号码转成 eSIM、保号与多号方案；设备兼容与运营商限制写在前面。",
                  "Turning an existing line into an eSIM, keeping a number alive, and multi-line setups — with device and carrier limits first.")},
        {"key": "deposit",
         "h2": ("要充值或首单消费", "Top-up or first purchase"),
         "lead": ("需要先充值或买一次套餐才能解锁的优惠，连同最低金额一起列出。",
                  "Deals unlocked by a top-up or a first plan, with the minimum amount included.")},
        {"key": "more",
         "h2": ("其余在效条目", "Still live"),
         "lead": ("其他仍在进行中的 eSIM 与漫游优惠。", "The rest of the live eSIM and roaming offers.")},
    ],
    "bank": [
        {"key": "signup",
         "h2": ("开户奖励", "Account bonuses"),
         "lead": ("支票、储蓄与商业账户的开户奖励；最低存款、直接入账与留存期是拿到钱的关键。",
                  "Bonuses for checking, savings and business accounts — minimum deposit, direct deposit and holding period decide the payout.")},
        {"key": "ucard",
         "h2": ("虚拟卡与消费返现", "Virtual cards and cashback"),
         "lead": ("U 卡、虚拟卡与信用卡的返现和开卡礼；年费、外汇费与地区限制一并写出。",
                  "Cashback and welcome offers on virtual and credit cards, with annual fees, FX fees and regional limits.")},
        {"key": "remit",
         "h2": ("跨境汇款与转账", "Cross-border transfers"),
         "lead": ("首次汇款免手续费、汇率加成与邀请奖励；到账时间与限额写清楚。",
                  "Fee-free first transfers, rate mark-ups and referral rewards, with arrival time and limits.")},
        {"key": "ending",
         "h2": ("30 天内到期", "Closing within 30 days"),
         "lead": ("带截止日的银行与汇款活动，过期即移入归档。", "Bank and transfer offers with a deadline; closed ones move to the archive.")},
        {"key": "more",
         "h2": ("其余在效条目", "Still live"),
         "lead": ("其他仍在进行中的银行、卡与汇款优惠。", "The rest of the live banking, card and transfer deals.")},
    ],
    "cloud": [
        {"key": "always",
         "h2": ("永久免费实例", "Always-free instances"),
         "lead": ("不设到期日的免费额度。重点看 CPU 时长、流量、是否休眠与超限后的计费方式。",
                  "Free allowances with no end date — watch CPU hours, transfer, idle suspension and what overage costs.")},
        {"key": "credits",
         "h2": ("试用额度与学生包", "Trial credits and student packs"),
         "lead": ("注册或认证后到账的抵扣金，通常有 30–90 天有效期；先确认能不能用于目标机型。",
                  "Credits granted at sign-up or verification, usually valid 30–90 days — confirm they cover the instance you want.")},
        {"key": "hosting",
         "h2": ("年付特价与黑五", "Annual pricing and Black Friday"),
         "lead": ("按年付的低价 VPS 与主机套餐；续费价、机房与退款政策写在卡片里。",
                  "Low-cost annual VPS and hosting plans, with renewal price, location and refund policy on the card.")},
        {"key": "domain",
         "h2": ("域名、DNS 与附属资源", "Domains, DNS and extras"),
         "lead": ("免费域名、DNS 托管与建站面板；注意首年免费之后的续费价格。",
                  "Free domains, DNS hosting and control panels — note the renewal price after the first year.")},
        {"key": "ending",
         "h2": ("30 天内到期", "Closing within 30 days"),
         "lead": ("限时发放的额度与折扣，过期即移入归档。", "Time-limited credits and discounts; closed ones move to the archive.")},
        {"key": "more",
         "h2": ("其余在效条目", "Still live"),
         "lead": ("其他仍在进行中的主机与云资源优惠。", "The rest of the live hosting and cloud offers.")},
    ],
    "crypto": [
        {"key": "exchange",
         "h2": ("交易所新人奖励", "Exchange sign-up rewards"),
         "lead": ("注册赠金、手续费折扣与存款奖励；交易量要求与提现限制写在前面。",
                  "Sign-up bonuses, fee discounts and deposit rewards, with volume requirements and withdrawal limits first.")},
        {"key": "airdrop",
         "h2": ("空投与链上任务", "Airdrops and on-chain quests"),
         "lead": ("测试网、积分与社区任务换来的代币；快照时间、资格与反女巫规则一并列出。",
                  "Tokens earned from testnets, points and community quests, with snapshot dates, eligibility and anti-sybil rules.")},
        {"key": "trading",
         "h2": ("交易返佣与理财", "Trading rebates and yield"),
         "lead": ("返佣、加息券与锁仓奖励；年化是浮动的，风险与解锁期同样重要。",
                  "Rebates, rate boosts and lock-up rewards — yields float, and risk and unlock periods matter as much.")},
        {"key": "ending",
         "h2": ("30 天内到期", "Closing within 30 days"),
         "lead": ("带截止日的活动，过期即移入归档。", "Offers with a deadline; closed ones move to the archive.")},
        {"key": "more",
         "h2": ("其余在效条目", "Still live"),
         "lead": ("其他仍在进行中的加密优惠。", "The rest of the live crypto offers.")},
    ],
    "software": [
        {"key": "student",
         "h2": ("学生与教师", "Students and teachers"),
         "lead": ("学生包、教育折扣与校园授权；认证方式、有效期与毕业后状态逐条写明。",
                  "Student packs, education discounts and campus licences, with verification, validity and post-graduation status.")},
        {"key": "developer",
         "h2": ("开发者工具", "Developer tools"),
         "lead": ("IDE、API、托管与监控的免费额度，适合个人项目与小团队先跑起来。",
                  "Free allowances for IDEs, APIs, hosting and monitoring — enough to start a personal project or a small team.")},
        {"key": "subscription",
         "h2": ("订阅折扣与终身授权", "Subscription discounts and lifetime licences"),
         "lead": ("年付折扣、买断授权与黑五价；续费价与设备数写在同一行。",
                  "Annual discounts, one-off licences and Black Friday pricing, with renewal price and device limits on one line.")},
        {"key": "free",
         "h2": ("免费版与开源替代", "Free tiers and open source"),
         "lead": ("可以长期免费用的版本与开源替代；功能限制与商用条款写在卡片里。",
                  "Versions you can use free long-term, plus open-source alternatives, with feature limits and commercial terms.")},
        {"key": "ending",
         "h2": ("30 天内到期", "Closing within 30 days"),
         "lead": ("限时折扣与兑换码，过期即移入归档。", "Time-limited discounts and codes; closed ones move to the archive.")},
        {"key": "more",
         "h2": ("其余在效条目", "Still live"),
         "lead": ("其他仍在进行中的软件优惠。", "The rest of the live software offers.")},
    ],
}

# ---------------------------------------------------------------- 分类页 FAQ
CAT_FAQ: dict[str, list[dict[str, tuple[str, str]]]] = {
    "ai": [
        {"q": ("免费额度用完后会自动扣费吗？", "Will I be charged when the free credit runs out?"),
         "a": ("看条目里的「花费」与参与条件：标「真正免费」的多为一次性赠送，不绑卡；标「免费试用」的通常要绑卡，额度用完会按量计费。"
               "注册前先确认有没有关闭自动续费的开关，以及额度是否有有效期。",
               "Check the cost label and requirements: “Free” entries are usually one-off grants with no card, while “Free trial” ones often need a card and switch to metered billing afterwards. "
               "Before signing up, find the auto-billing switch and the credit expiry date.")},
        {"q": ("同一个邮箱能领几次？", "How many times can one email claim?"),
         "a": ("多数平台按账号计一次，换邮箱重复领取可能触发风控并回收额度。条目里写了「每账号限一次」的，就按一次算。",
               "Most platforms allow one grant per account; repeat claims with new emails can trigger risk checks and clawbacks. Where an entry says one per account, that is the limit.")},
        {"q": ("学生认证要什么材料？", "What do student checks require?"),
         "a": ("一般是学校邮箱、在读证明或学信网类验证，部分平台还要学生证照片。认证有效期从几个月到毕业后数月不等，条目里会写明。",
               "Usually a school email, proof of enrolment or a national student record; some also ask for a photo of a student card. Validity ranges from months to a few months after graduation, noted per entry.")},
        {"q": ("额度能用在 API 还是只能网页版？", "Is the credit for the API or the web app only?"),
         "a": ("分开看：卡片里写「API credits」的只抵扣接口调用，写「订阅」的是网页或桌面端会员。两者通常不能互换。",
               "They differ: “API credits” only cover API calls, while a “subscription” means the web or desktop app. The two usually cannot be swapped.")},
    ],
    "esim": [
        {"q": ("免费 eSIM 要绑卡吗？", "Do free eSIMs need a card?"),
         "a": ("多数试用卡只要邮箱，少数要绑定支付方式以防滥用；条目里「花费」标「真正免费」的不绑卡，标「免费试用」的要留意自动续费。",
               "Most trial cards need only an email; a few require a payment method to prevent abuse. “Free” entries need no card; “Free trial” ones deserve a look at auto-renewal.")},
        {"q": ("手机不支持 eSIM 怎么办？", "What if my phone does not support eSIM?"),
         "a": ("需要实体卡或读卡器方案；条目里标了 eUICC / 转卡的可以对照设备兼容清单。国行部分机型没有 eSIM 功能，买前先查型号。",
               "You need a physical SIM or a card reader; entries tagged eUICC or transfer list compatible devices. Some China-market models ship without eSIM, so check the model first.")},
        {"q": ("流量用完会断网还是扣费？", "Does data stop or get charged when it runs out?"),
         "a": ("按套餐不同：预付费卡通常直接断网，可加购；后付费或绑卡的可能自动续包。条目里写了「用完即停」的按前者。",
               "It depends on the plan: prepaid cards usually stop and offer a top-up, while postpaid or card-backed plans may renew automatically. Entries marked “stops when used up” behave like the former.")},
        {"q": ("能开热点分享给电脑吗？", "Can I tether to a laptop?"),
         "a": ("看运营商条款，部分旅行卡禁止热点或限速。卡片里标了「支持热点」的才可以；不确定就先买最小面额试。",
               "Check the carrier terms; some travel cards block or throttle tethering. Only entries marked as hotspot-friendly are safe bets — otherwise test with the smallest plan.")},
    ],
    "bank": [
        {"q": ("没有当地身份能开户吗？", "Can I open an account without local residency?"),
         "a": ("分两类：需要 SSN / ITIN 或本地地址的，非居民基本开不了；接受护照与旅游签的，多见于数字银行与虚拟卡。条目里「参与条件」写明了要哪种证件。",
               "Two groups: accounts needing an SSN/ITIN or a local address are effectively closed to non-residents, while digital banks and virtual cards often accept a passport and visitor status. Requirements are listed per entry.")},
        {"q": ("开户奖励什么时候到账？", "When does the bonus arrive?"),
         "a": ("通常在满足直接入账或消费要求后的 30–90 天，且账户要保持开启。提前销户可能被追回，条目里的「留存期」就是这条。",
               "Usually 30–90 days after the direct-deposit or spending requirement is met, with the account kept open. Closing early can trigger a clawback — the holding period is on each card.")},
        {"q": ("汇款优惠有额度上限吗？", "Is there a cap on transfer discounts?"),
         "a": ("有，常见是首笔免手续费或每月固定额度，超出按正常价。条目里写了单笔与月度上限。",
               "Yes — often the first transfer free or a fixed monthly allowance, with normal pricing beyond it. Per-transfer and monthly caps are noted.")},
        {"q": ("虚拟卡安全吗？", "Are virtual cards safe?"),
         "a": ("卡号可随时冻结与更换，适合订阅与试用；但发行方多为金融科技公司，存款保障与实体银行不同，别放长期大额。",
               "Numbers can be frozen and rotated, which suits subscriptions and trials. Issuers are often fintechs rather than banks, so deposit protection differs — do not park large balances there.")},
    ],
    "cloud": [
        {"q": ("永久免费实例真的不扣费吗？", "Is an always-free instance really free?"),
         "a": ("在额度内不扣费，超出的流量、快照、IP 或额外机型会按价目表计费。条目里写了额度边界，开通后也建议设预算提醒。",
               "Within the allowance it is free; extra transfer, snapshots, IPs or larger shapes are billed. Each entry states the boundary — set a budget alert after signing up.")},
        {"q": ("免费额度到期后数据还在吗？", "Does my data survive when the credit expires?"),
         "a": ("试用额度到期后实例可能被停机或删除，取决于服务商。重要数据先备份到自己的存储，别只放在试用机上。",
               "Instances may be stopped or deleted when trial credit ends, depending on the provider. Back up anything important rather than leaving it on a trial machine.")},
        {"q": ("黑五价续费也便宜吗？", "Is the Black Friday price the renewal price?"),
         "a": ("多数不是：首年特价、续费回原价。条目里的「续费价」就是第二年要付的金额，算总成本时别只看第一年。",
               "Often not: the first year is discounted and renewal returns to list price. The renewal figure on each card is what year two costs — do not judge on year one alone.")},
        {"q": ("机房在哪个地区有区别吗？", "Does the datacentre location matter?"),
         "a": ("有：延迟、可访问的流媒体与是否被风控都不同。条目里标了机房城市，建站选近的，访问受限服务再按地区挑。",
               "Yes — latency, streaming access and risk checks differ. Each entry names the city; pick the nearest for a site, and choose by region for geo-restricted services.")},
    ],
    "crypto": [
        {"q": ("新人奖励能直接提现吗？", "Can I withdraw the sign-up reward?"),
         "a": ("多数不能直接提：要么是交易手续费抵扣券，要么要达到交易量才解锁。条目里写了「可提现」的才按现金算。",
               "Usually not directly: it is either a fee voucher or unlocked only after a trading volume. Only entries marked as withdrawable count as cash.")},
        {"q": ("空投需要先买币吗？", "Do airdrops require buying tokens first?"),
         "a": ("测试网任务通常不用，主网任务可能要付 gas。任何要求先打币到陌生地址的，一律当作骗局处理。",
               "Testnet quests usually do not; mainnet tasks may need gas. Anything that asks you to send funds to an unknown address should be treated as a scam.")},
        {"q": ("交易所奖励有地区限制吗？", "Are exchange rewards region-limited?"),
         "a": ("有，美国、中国大陆与部分欧盟国家的用户常被排除。条目里「可用地区」写了限制，注册前先看这一行。",
               "Yes — users in the US, mainland China and some EU states are often excluded. The regions line on each card states the limits; read it before registering.")},
        {"q": ("锁仓奖励的风险是什么？", "What is the risk of a lock-up reward?"),
         "a": ("锁仓期间价格波动自己承担，提前解锁通常没有收益甚至扣罚。只放能承受归零的金额。",
               "You carry the price risk during the lock-up, and early exits often forfeit the yield or carry a penalty. Only lock up what you can afford to lose.")},
    ],
    "software": [
        {"q": ("学生包毕业后还能用吗？", "Do student packs survive graduation?"),
         "a": ("多数在毕业或认证到期后失效，已激活的终身授权不受影响。条目里写了「毕业后保留」的才可以长期用。",
               "Most stop at graduation or when verification expires; lifetime licences already activated usually remain. Only entries marked as retained after graduation last.")},
        {"q": ("订阅折扣到期会自动续费吗？", "Will a discounted subscription auto-renew?"),
         "a": ("会，除非在到期前取消。折扣价通常只第一年有效，续费按原价；开通时就把续费日期记下来。",
               "Yes, unless cancelled before the end. The discount usually covers year one only and renewal is at list price — note the renewal date when you sign up.")},
        {"q": ("一个授权能装几台设备？", "How many devices does a licence cover?"),
         "a": ("看条款：个人版常见 2–5 台，团队版按席位。条目里写了设备数，超装可能被登出或要求升级。",
               "It depends: personal licences commonly cover 2–5 devices, team plans per seat. Each entry states the limit; exceeding it can log devices out or force an upgrade.")},
        {"q": ("兑换码过期还能用吗？", "Can an expired code still be redeemed?"),
         "a": ("一般不能，且多数不支持延期。收到码就尽快兑换，并确认兑换后的有效期从哪一天开始算。",
               "Usually not, and most cannot be extended. Redeem soon after receiving one and check which date the redeemed term starts from.")},
    ],
}

# ---------------------------------------------------------------- 合规页
LEGAL_UPDATED = "2026-12-01"

LEGAL_PAGES: dict[str, dict[str, dict]] = {
    "about": {
        "zh": {
            "title": "关于 nyl星图 · 一个人工核验的优惠目录",
            "desc": "nyl星图的编辑口径：只收能追到官方条款的优惠，六类分区、核验方式、更新节奏与投稿渠道。",
            "h1": "关于这本 nyl星图",
            "lead": "我们把全球优惠当成一张需要不断校正的地图：每一条都要能回到官方条款，每个数字都要能说清出处。",
            "sections": [
                ("这是什么", [
                    "nyl星图是一个人工核验的全球优惠目录，分六个分区：AI 与模型额度、加密空投与交易奖励、银行·卡·跨境汇款、主机与云资源、eSIM 与漫游流量、软件与数字服务。",
                    "页面上不写「史上最强」这类形容词，只放能核对的事实：到手价值、参与门槛、可用地区、截止日期，以及领取需要的步骤。",
                ]),
                ("一条优惠怎么进来", [
                    "先在品牌官网找到活动的条款页，核对金额、资格、截止时间、发放方式与追回条件；再读社区里的实测与失败案例，确认活动没有提前结束、没有隐藏门槛。",
                    "两条都对得上才写进目录。只有宣传海报、找不到条款页的，不收录；条款含糊的，在卡片里直接标「待核实」并写进风险提示。",
                ]),
                ("更新与归档", [
                    "条目按最后核验日期持续更新。新活动在条款核到后才收录；七天内到期的单独标出，方便先处理快过期的。",
                    "过期活动不删除，移入归档页，保留链接、条款与核验日期，旧网址继续可以打开。这样价格对比与「它会不会再来」都有据可查。",
                ]),
                ("投稿与纠错", [
                    "发现新活动，或发现某条写错、链接失效，点顶栏的「投稿」：表单会拼成一份预填好的 GitHub Issue，你在新标签页确认发布后才公开。",
                    "核验与回复都在 github.com/lxp4/lxp4.github.io/issues 进行。请不要在投稿里填写私人信息。",
                ]),
                ("本站不做什么", [
                    "不做账号体系，不存你的浏览记录，不写「限时抢购」制造紧迫感；也不替任何品牌背书——条款以官网为准。",
                    "站内没有付费收录。是否上榜只看能否核到条款，与有没有合作无关。",
                ]),
            ],
        },
        "en": {
            "title": "About nyl星图 · a hand-checked offer directory",
            "desc": "How nyl星图 is edited: only offers traceable to official terms, six sections, verification, update rhythm and how to submit.",
            "h1": "About this atlas",
            "lead": "We treat global offers as a map that needs constant correction: every entry must trace back to official terms, and every number must have a source.",
            "sections": [
                ("What this is", [
                    "nyl星图 is a hand-checked directory of global offers in six sections: AI and model credits, crypto airdrops and trading rewards, banking, cards and transfers, hosting and cloud, eSIM and roaming data, and software and digital services.",
                    "The pages avoid superlatives. They carry facts you can check: realistic value, requirements, available regions, deadline, and the steps needed to claim.",
                ]),
                ("How an offer gets in", [
                    "We start at the brand’s official terms page and check the amount, eligibility, deadline, payout mechanics and clawback rules; then we read community reports for failures or hidden gates.",
                    "Only when both agree does an entry go in. A poster without a terms page is not listed; ambiguous terms are marked “unchecked” and repeated in the caveats.",
                ]),
                ("Updates and archiving", [
                    "Entries are kept current by their last check date. New offers enter only after the terms are verified; anything closing within seven days is flagged so it can be handled first.",
                    "Closed offers are never deleted. They move to the archive with links, terms and check dates intact, and old URLs keep working — so price comparisons and “will it return” both have evidence.",
                ]),
                ("Submitting and correcting", [
                    "Spotted a new offer, a mistake or a dead link? Use “Submit” in the top bar: the form builds a prefilled GitHub issue that you publish yourself in a new tab.",
                    "Verification and replies happen at github.com/lxp4/lxp4.github.io/issues. Please do not include personal details in a submission.",
                ]),
                ("What we do not do", [
                    "No accounts, no browsing history, no artificial urgency, and no endorsement of any brand — the official terms govern.",
                    "There is no paid placement. Whether an offer appears depends only on whether its terms check out, not on any partnership.",
                ]),
            ],
        },
    },
    "privacy": {
        "zh": {
            "title": "隐私政策 · nyl星图",
            "desc": "nyl星图的隐私政策：纯静态站点、没有账号与后端存储、当前不加载统计或广告脚本，以及 Cookie 同意与你的权利。",
            "h1": "隐私政策",
            "lead": "这是一份纯静态站点：没有账号、没有后端数据库，也没有在你不知情时运行的追踪脚本。下面写清现在实际用了什么、以后可能用什么。",
            "sections": [
                ("本站不收集登录信息", [
                    "所有页面在发布前就构建成 HTML，浏览不需要注册，也不需要提交任何个人信息。站内没有会员中心、没有评论、没有站内搜索历史。",
                    "服务器访问日志由 GitHub Pages 处理，见下文「托管与跨境传输」。",
                ]),
                ("当前实际使用的存储", [
                    "截至本页标注的日期，本站不加载任何统计、广告或第三方追踪脚本，也不设置追踪 Cookie。",
                    "浏览器本地只有两类必要存储：你在 Cookie 面板里做出的选择，以及防止重复提交的短时冷却标记。两者都不含身份信息。",
                ]),
                ("Cookie 设置与同意", [
                    "页脚的「Cookie 设置」随时可以打开同意面板：选择「仅必要」，或分别允许统计与广告，之后可以改回来。",
                    "面板固定在页面底部，打开前后都不推动正文。选择会记在本地，换浏览器或清除站点数据后需要重新设置。",
                ]),
                ("以后可能接入的统计与广告", [
                    "如果将来接入 Google Analytics 4，它只在你同意「统计」后加载，用于了解匿名访问量与内容偏好。",
                    "如果站内投放 Google AdSense 广告，它只在你同意「广告」后加载；Google 及其合作伙伴可能通过 Cookie 或设备标识提供个性化广告。不同意时广告仍可显示，但不做个性化。",
                ]),
                ("处理的合法依据（GDPR）", [
                    "对 EU/EEA/UK 用户，我们按《通用数据保护条例》第 6 条处理数据：必要存储与站点安全运行属于提供你请求的服务所必需，以及我们的正当利益（第 6(1)(b)、6(1)(f) 条）；统计与广告基于你的同意（第 6(1)(a) 条）。",
                    "你可以随时撤回同意，撤回不影响撤回前基于同意进行的处理。",
                ]),
                ("你在 GDPR 下的权利", [
                    "你可以要求访问我们持有的与你有关的个人数据、要求更正或删除、限制或反对处理、以机器可读格式取得副本，并可以随时撤回同意。",
                    "本站不做用户画像，也不做会产生法律效果的自动化决策。需要行使权利时，请通过下方联系渠道提出。",
                ]),
                ("加州居民（CCPA/CPRA）", [
                    "本站不出售个人信息，也不为跨情境行为广告而共享个人信息；过去 12 个月没有出售或共享，也没有此类计划。",
                    "本站不建立用户账号，不收集加州法律定义的敏感个人信息，也不掌握客户名单或支付信息。",
                ]),
                ("投稿信息", [
                    "投稿表单不经过本站服务器：它把你填写的名称、链接、地区与说明拼成一条 GitHub Issue 预填链接，由你在新标签页确认发布。",
                    "发布后内容在该公开仓库里可见，所以请不要填写私人信息。需要撤回时，自行删除那条 Issue 即可。",
                ]),
                ("托管与跨境传输", [
                    "本站由 GitHub Pages 托管（GitHub, Inc.，美国）。访问时 GitHub 会按自己的日志政策处理 IP 地址、请求时间等技术数据，这部分不受本站控制，详见 GitHub 隐私声明（docs.github.com/site-policy）。",
                    "由于托管在美国，访问请求会跨境传输；这是提供静态页面的必要条件。",
                ]),
                ("外部链接", [
                    "站内链接指向品牌官网或社区原帖，这些网站的隐私做法由它们自己负责，请查看各自的隐私政策。",
                ]),
                ("政策更新", [
                    "本页顶部的日期是最后更新时间。如果以后开启统计或广告、或改变处理方式，我们会先更新本页并调整同意设置；重大变更会在页首注明。",
                ]),
                ("联系", [
                    "隐私相关的问题、访问或删除请求，请在本站仓库的 Issues 里提出：github.com/lxp4/lxp4.github.io/issues。",
                ]),
            ],
        },
        "en": {
            "title": "Privacy policy · nyl星图",
            "desc": "nyl星图 privacy: a static site with no accounts or backend, no analytics or ad scripts today, plus cookie consent and your rights.",
            "h1": "Privacy policy",
            "lead": "This is a static site: no accounts, no backend database, and no tracking script running without your knowledge. Here is what is actually used now and what might be used later.",
            "sections": [
                ("No sign-in data", [
                    "Every page is built as HTML before publication. Browsing needs no registration and no personal details. There is no member area, no comments and no on-site search history.",
                    "Server access logs are handled by GitHub Pages; see “Hosting and transfers” below.",
                ]),
                ("What is stored today", [
                    "As of the date on this page, the site loads no analytics, advertising or third-party tracking scripts and sets no tracking cookies.",
                    "The browser holds two necessary items: the choice you make in the cookie panel, and a short cooldown marker that prevents duplicate submissions. Neither contains identity information.",
                ]),
                ("Cookie settings and consent", [
                    "“Cookie settings” in the footer opens the consent panel at any time: choose essential only, or allow analytics and ads separately, and change it later.",
                    "The panel is fixed to the bottom of the page and does not shift the content. The choice is stored locally; clearing site data resets it.",
                ]),
                ("Analytics and ads, if added later", [
                    "If Google Analytics 4 is added, it loads only after you allow analytics, to understand anonymous traffic and content preferences.",
                    "If Google AdSense is added, it loads only after you allow ads; Google and its partners may use cookies or device identifiers for personalised advertising. Without consent, ads may still appear but are not personalised.",
                ]),
                ("Legal basis (GDPR)", [
                    "For users in the EU/EEA/UK we process data under Article 6 GDPR: necessary storage and site security are needed to provide the service you requested and rest on our legitimate interests (6(1)(b), 6(1)(f)); analytics and ads rest on your consent (6(1)(a)).",
                    "You can withdraw consent at any time, without affecting processing carried out before withdrawal.",
                ]),
                ("Your rights under GDPR", [
                    "You may request access to personal data we hold about you, ask for correction or deletion, restrict or object to processing, receive a machine-readable copy, and withdraw consent at any time.",
                    "The site does no profiling and makes no automated decisions with legal effects. Use the contact route below to exercise these rights.",
                ]),
                ("California residents (CCPA/CPRA)", [
                    "We do not sell personal information and do not share it for cross-context behavioural advertising; nothing has been sold or shared in the past 12 months, and there is no plan to.",
                    "The site has no user accounts, collects no sensitive personal information as defined by California law, and holds no customer lists or payment data.",
                ]),
                ("Submissions", [
                    "The submission form never touches this site’s servers: it turns the name, link, region and notes you type into a prefilled GitHub issue that you publish yourself.",
                    "Once published, the content is visible in that public repository, so please do not include personal details. To withdraw it, delete the issue.",
                ]),
                ("Hosting and transfers", [
                    "The site is hosted on GitHub Pages (GitHub, Inc., USA). GitHub processes IP addresses, request times and similar technical data under its own logging policy; see the GitHub privacy statement (docs.github.com/site-policy).",
                    "Because hosting is in the United States, requests cross borders; that is a necessary part of serving static pages.",
                ]),
                ("External links", [
                    "Links point to brand sites or community posts. Those sites are responsible for their own privacy practices; please read their policies.",
                ]),
                ("Policy updates", [
                    "The date at the top of this page is the last update. If analytics or ads are enabled, or processing changes, this page and the consent settings will be updated first; material changes will be noted at the top.",
                ]),
                ("Contact", [
                    "Privacy questions, access or deletion requests: open an issue at github.com/lxp4/lxp4.github.io/issues.",
                ]),
            ],
        },
    },
    "disclosure": {
        "zh": {
            "title": "链接与收录披露 · nyl星图",
            "desc": "nyl星图的链接披露：主链接为官方页面直链，当前无推广参数或返佣，未来接入会标注「推广」并加 rel=sponsored。",
            "h1": "链接与收录披露",
            "lead": "主按钮指向官方活动页；站内目前没有任何推广、返佣或邀请参数。如果以后接入，会逐条标注「推广」并加 rel=sponsored。",
            "sections": [
                ("收录与链接", [
                    "条目的主链接是官方活动页。如果活动最早来自社区（论坛、Reddit、X 等），会额外给一个「原文链接」指向那条帖子，方便核对出处。",
                    "站内不做跳转中转页，也不隐藏真实地址：按钮上的链接就是最终地址。",
                ]),
                ("推广与返佣链接（当前为无）", [
                    "截至本页标注的日期，站内所有链接都是官方活动页与条款页的直链：没有推广参数、没有返佣跳转、也没有注册邀请码，本站不从你的注册或下单里获得报酬。",
                    "如果将来接入，带推广的条目会在卡片与详情页标「推广」，链接加 rel=sponsored，并在本页说明哪些分区受影响。",
                ]),
                ("编辑独立性", [
                    "是否收录、怎么写、价值与风险怎么判断，只看活动能否核到官方条款，与是否有佣金无关。",
                    "佣金不会让已失效、门槛不清或条款有问题的活动进入站内，也不会让风险提示变轻。",
                ]),
                ("邀请码与推荐链接", [
                    "他人在社区分享的邀请码、推荐链接不会被当作本站的「原文链接」使用；条目只链官方页面，投稿里的推荐码也不会采用。",
                ]),
                ("金额与条款", [
                    "所有金额、资格、截止时间与发放条件都以品牌官网的条款为准。我们尽力核验，但不构成任何承诺，活动可能随时调整或提前结束。",
                    "本站提供的是信息，不构成投资、税务或法律建议；涉及开户、交易与汇款时，请先确认当地法规与自己的风险承受能力。",
                ]),
                ("纠错", [
                    "发现条目有误或链接失效，点顶栏「投稿」提交，或直接在 github.com/lxp4/lxp4.github.io/issues 开一条。",
                ]),
            ],
        },
        "en": {
            "title": "Links and listing disclosure · nyl星图",
            "desc": "nyl星图 disclosure: primary links go straight to official pages, no affiliate parameters today, and any future sponsored link will be labelled and marked rel=sponsored.",
            "h1": "Links and listing disclosure",
            "lead": "Primary buttons point at official offer pages. There are no affiliate, referral or invite parameters today; if that changes, each affected entry will be labelled and marked rel=sponsored.",
            "sections": [
                ("Listing and links", [
                    "An entry’s primary link is the official offer page. If an offer first surfaced in a community (forums, Reddit, X), a second “source” link points at that post so the origin can be checked.",
                    "There are no interstitial redirect pages and no hidden addresses: the link on the button is the final destination.",
                ]),
                ("Sponsored links (currently none)", [
                    "As of the date on this page, every link is a direct link to an official offer or terms page: no affiliate parameters, no commission redirects and no sign-up codes. We earn nothing from your registration or purchase.",
                    "If sponsorship is added later, affected entries will carry an “Ad” label on the card and detail page, the link will use rel=sponsored, and this page will name the sections involved.",
                ]),
                ("Editorial independence", [
                    "Whether an offer is listed, how it is described, and how value and risk are judged depend only on whether the official terms check out — never on commission.",
                    "Commission will not bring a dead, ambiguous or defective offer into the directory, and will not soften a warning.",
                ]),
                ("Invite codes and referral links", [
                    "Invite codes and referral links shared by others are never used as an entry’s source link. Entries link to official pages only, and referral codes in submissions are not used.",
                ]),
                ("Amounts and terms", [
                    "All amounts, eligibility, deadlines and payout conditions follow the brand’s official terms. We check carefully but promise nothing; offers can change or end early.",
                    "This site provides information, not investment, tax or legal advice. For accounts, trading and transfers, check local rules and your own risk tolerance first.",
                ]),
                ("Corrections", [
                    "Found a mistake or a dead link? Use “Submit” in the top bar, or open an issue at github.com/lxp4/lxp4.github.io/issues.",
                ]),
            ],
        },
    },
}

LEGAL_LINKS = (("about", "legal_about"), ("privacy", "legal_privacy"), ("disclosure", "legal_disclosure"))

_MON = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def short_date_en(value) -> str:
    """英文日期：Nov 30 / Nov 30, 2026（跨年时带年份由调用方决定）。"""
    return f"{_MON[value.month - 1]} {value.day}"


def upair(key: str, **fmt) -> tuple[str, str]:
    """取一条 (中文, English) 并按同一组参数格式化两侧。"""
    zh, en = U[key]
    return (zh.format(**fmt) if fmt else zh, en.format(**fmt) if fmt else en)


_FW_PUNCT = str.maketrans({
    "（": "(", "）": ")", "，": ", ", "。": ". ", "：": ": ", "；": "; ",
    "、": ", ", "「": "\"", "」": "\"", "『": "\"", "』": "\"", "！": "! ",
    "？": "? ", "—": "—", "～": "~", "％": "%", "＋": "+",
})


def _ascii_punct(value):
    return value.translate(_FW_PUNCT) if isinstance(value, str) else value


def ascii_punct(value):
    """把全角标点换成半角（英文页兜底用；不碰中文正文）。"""
    return _ascii_punct(value)


def load_en() -> dict:
    if not EN_DATA.exists():
        return {}
    return json.loads(EN_DATA.read_text(encoding="utf-8"))


def save_en(data: dict) -> None:
    EN_DATA.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
