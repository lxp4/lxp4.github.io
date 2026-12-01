#!/usr/bin/env python3
"""一次性数据标定：kyc_level / vowifi / utility（U）逐条写入 data/deals.json。

标定口径（2026-11-21 定稿，含 Jun 的补充）：
  kyc_level
    none         免 KYC（邮箱/App 注册即可）
    cn_ok        大陆身份证或护照线上可过（含香港/澳门数字银行、iFAST 英国、
                 Starryblu、UUPAY）
    cn_ok_extra  大陆证件可过，但另需海外手机号 / 海外 IP / 学生认证 / 海外卡
    foreign_only 需 SSN / ITIN / 当地税号（Steuer-ID、TIN）/ 英国 eVisa·BRP /
                 当地居留·地址证明·长期居住，或只能线下入境办理
  vowifi（仅 esim）
    true 运营商官方确认这张卡/套餐支持 Wi-Fi Calling；false 官方明确不支持；
    unknown 含号但未确认（计分按 false）；n/a 纯流量、无号码
  utility  U=1：真正免费且高普惠刚需（免费域名/容器/云电脑/接码保号），
           以及 eSIM B 案（含号 + 可云开 + 年保号 ≤¥100 + 有依据能在陆收短信）

本脚本幂等：重复运行结果一致；所有 318 条都必须落在明确标定里，漏标直接报错。
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "deals.json"

# ---------------------------------------------------------------- kyc_level
KYC: dict[str, str] = {}

# 银行 / 钱包 / 券商 / 汇款 80 条
KYC.update(
    {
        # 美区：SSN / ITIN / 美国地址 / 美国身份
        "clearstreet-3pct-cash-match": "foreign_only",
        "usbank-business-checking-1500": "foreign_only",
        "raisin-stack-welcome-bonus-1000": "foreign_only",
        "apple-card-double-daily-cash": "foreign_only",
        "capital-one-360-checking-400": "foreign_only",
        "citizens-bank-400-checking": "foreign_only",
        "sofi-checking-400-direct-deposit": "foreign_only",
        "chase-total-checking-400": "foreign_only",
        "td-bank-checking-300": "foreign_only",
        "ally-spending-300": "foreign_only",
        "etrade-premium-savings-200": "foreign_only",
        "rakuten-alliant-checking-200": "foreign_only",
        "schwab-referral-brokerage-1000": "foreign_only",
        "onepay-50-signup-bonus": "foreign_only",
        "moomoo-us-black-friday-2026": "foreign_only",
        "remitly-us-global-card": "foreign_only",
        # 英区：英国居民 / 地址 / 税务居民
        "hsbc-premier-switch-500": "foreign_only",
        "barclays-uk-switch-300": "foreign_only",
        "santander-everyday-switch-240": "foreign_only",
        "hsbc-uk-bank-account-switch-220": "foreign_only",
        "first-direct-1st-account-switch-210": "foreign_only",
        "club-lloyds-switch-200": "foreign_only",
        "natwest-select-switch-200": "foreign_only",
        "rbs-select-reward-switch-200": "foreign_only",
        "investengine-referral-20-200": "foreign_only",
        "coop-bank-switch-200": "foreign_only",
        "nationwide-flexaccount-switch-175": "foreign_only",
        "robinhood-uk-free-stock": "foreign_only",
        "jpm-personal-investing-invest-1000-100": "foreign_only",
        "quilter-invest-isa-100": "foreign_only",
        "freetrade-free-share-10-100": "foreign_only",
        "raisin-uk-refer-friend-100": "foreign_only",
        "fidelity-uk-refer-100-amazon": "foreign_only",
        "tide-business-referral-100": "foreign_only",
        "chase-uk-referral-50": "foreign_only",
        "chip-uk-referral-50": "foreign_only",
        "wealthify-referral-50": "foreign_only",
        "lemfi-uk-referral-50": "foreign_only",
        "ig-uk-refer-free-share-1000": "foreign_only",
        "oaknorth-referral-30": "foreign_only",
        "lloyds-uk-refer-friend-30": "foreign_only",
        "paypal-uk-25-invite": "foreign_only",
        "tsb-uk-25-amazon-gift-card": "foreign_only",
        "taptap-send-uk-first-transfer": "foreign_only",
        "worldremit-uk-refer-a-friend": "foreign_only",
        "ria-uk-refer-a-friend-20": "foreign_only",
        "webull-uk-5-free-shares": "foreign_only",
        "topcashback-uk-signup-10": "foreign_only",
        "skrill-uk-raf-10-off-100": "foreign_only",
        "currensea-referral-10": "foreign_only",
        "quidco-refer-10": "foreign_only",
        "clearpay-invite-10": "foreign_only",
        "ace-money-transfer-uk-india-10": "foreign_only",
        "moneygram-uk-invite-friends": "foreign_only",
        "remitly-uk-cashback": "foreign_only",
        "zilch-refer-5": "foreign_only",
        "nala-uk-first-transfer-5": "foreign_only",
        "monzo-uk-referral-bonus": "foreign_only",
        "worldremit-quidco-uk-cashback": "foreign_only",
        "revolut-uk-signup-20": "foreign_only",
        # 欧区 / 多区：当地居留
        "bybit-eu-card-welcome-120": "foreign_only",
        "lemfi-eu-referral-50": "foreign_only",
        "revolut-referral": "foreign_only",
        "wise-invite": "foreign_only",
        "remitly-first-transfer": "foreign_only",
        "sendwave-referral": "foreign_only",
        "taptap-send-referral": "foreign_only",
        "payangel-referral-10": "foreign_only",
        "sendwave-latam-tshirt": "foreign_only",
        # 其他地区
        "adcb-emirati-youth-ai-cashback": "foreign_only",
        "wio-creators-12-months-free": "foreign_only",
        "trading212-au-bonus-shares": "foreign_only",
        "usmart-singsaver-s150": "foreign_only",
        # 大陆证件 / 港澳门槛内
        "citic-visa-30pct-overseas-2026h2": "cn_ok",
        "za-bank-mgm-welcome-2000": "cn_ok",
        "pingandb-hk-new-customer-nov2026": "cn_ok",
        "antbank-macau-nov2026": "cn_ok",
        "ifast-golden-ticket-50": "cn_ok",
        "starryblu-free-virtual-card": "cn_ok",
        "uupay-new-user-1usdt-card": "cn_ok",
        "kast-5pct-fiat-funding-nov2026": "cn_ok_extra",
    }
)

# AI / 云 / 软件 / 加密：有身份、居住地或地区门槛的条目
KYC.update(
    {
        "thai-aipass-free-ai-models": "foreign_only",
        "kiro-students-year-1000": "foreign_only",
        "codex-students-100": "foreign_only",
        "chatgpt-student-credits-fr": "foreign_only",
        "google-ai-student": "cn_ok_extra",
        "sakura-ai-engine-glm-deepseek-free": "cn_ok_extra",
        "sesame-voice-ai-free": "cn_ok_extra",
        "hark-pro-free-agent": "cn_ok_extra",
        "mistral-vibe-pro-lechonk-3m": "cn_ok_extra",
        "lg-exaone-25-free-api": "cn_ok_extra",
        "pickle-ai-free-agent-jpkr": "cn_ok_extra",
        "qiniu-conatus-free-100m-daily": "cn_ok",
        "baidu-qianfan-1m-free-tokens": "cn_ok",
        "qianfan-20-voucher-nov2026": "cn_ok",
        "tencent-tokenhub-new-user-pack": "cn_ok",
        "stepfun-stepaudio3-free-preview": "cn_ok",
        "autoclaw-weekly-100m-tokens": "cn_ok",
        "xiaomi-mimo-tts-free-api": "cn_ok",
        "azure-for-students-100": "cn_ok",
        "aliyun-yungongkaiwu-300": "cn_ok",
        "modelscope-amd-100h-gpu": "cn_ok",
        "tencent-lighthouse-4c4g-109": "cn_ok",
        "unicom-cloud-free-ai-desktop": "cn_ok",
        "scnet-maas-new-user-tokens": "cn_ok",
        "huawei-codearts-200-voucher": "cn_ok",
        "nodeseek-ytnet-hk-bgp-secondhand": "cn_ok",
        "neevcloud-1500-sandbox-min": "cn_ok",
        "github-student-pack": "cn_ok",
        "jetbrains-student-pack": "cn_ok",
        "amazon-prime-young-adults": "foreign_only",
        "amazon-prime-uk-young-adults-6m": "foreign_only",
        "whatnot-uk-credit-10-200": "foreign_only",
        "yahoo-japan-agent-i-stamp-rally": "foreign_only",
        "paypay-super-matsuri-scratch-2026": "foreign_only",
        "shopify-uk-1-pound-3-months": "cn_ok_extra",
        "names-free-co-uk-domain": "cn_ok_extra",
        "coinbase-new-user-bonus": "foreign_only",
        "binance-lite-vouchers": "foreign_only",
        "bybit-referral-tasks": "foreign_only",
        "okx-new-user-bonus": "foreign_only",
        "bitget-wallet-card-usdc": "foreign_only",
        "ethena-pay-virtual-visa-4pct": "cn_ok_extra",
        "gate-convert-new-user-20usdt": "cn_ok",
    }
)

# eSIM 73 条：数据漫游卡默认 none；含当地实名/居住/入境的单独标
KYC.update(
    {
        "wooriwon-mobile-black-friday": "foreign_only",
        "ymobile-yahoo-store-benefits": "foreign_only",
        "uq-mobile-sim-debut-20000": "foreign_only",
        "ahamo-mnp-20000-points": "foreign_only",
        "hellomobile-foreigner-180k-naverpay": "foreign_only",
        "uq-oyakouenwari-1100": "foreign_only",
        "ymobile-parent-child-discount": "foreign_only",
        "ymobile-sim-trial-two-months-free": "foreign_only",
        "revolut-mobile-ireland": "foreign_only",
        "alrajhi-gigsky-free-unlimited-esim": "foreign_only",
        "voxi-friends-with-benefits-20": "foreign_only",
        "airtel-postpaid-free-roaming": "foreign_only",
        "atom-flexi-friday-100gb-spin": "foreign_only",
        "iijmio-gigaplan-half-price": "foreign_only",
        "talkmobile-150gb-half-price-3m": "foreign_only",
        "ktm-mobi-japan-esim-1plus1-zero": "foreign_only",
        "umobile-ultra5g-tourist-esim-my": "foreign_only",
        "etisalat-wasel-flexi-10gb-esim": "foreign_only",
        "du-uae-free-tourist-esim": "foreign_only",
        "eand-uae-free-visitor-line-esim": "foreign_only",
        "bitel-peru-esim-7days-unlimited": "foreign_only",
        "touch-lebanon-magic-welcome-3gb": "foreign_only",
        "singlife-nomad-free-1gb-esim": "foreign_only",
        "woori-bank-esim-1gb": "foreign_only",
        "xl-indonesia-free-esim-5gb": "foreign_only",
        "true-tat-asean-tourist-sim-8gb": "foreign_only",
        "ooredoo-qatar-easysim-welcome": "foreign_only",
        "mpt-po-pyaw-po-ya-10x-data": "foreign_only",
        "airtel-jio-bogo-recharge": "foreign_only",
        "gigsky-usbank-altitude": "foreign_only",
        # 美国境内试用 / 特定市场发放
        "att-us-free-trial-30d": "cn_ok_extra",
        "verizon-free-trial-30d": "cn_ok_extra",
        "cricket-free-trial-14d": "cn_ok_extra",
        "airvoice-us-free-trial-10gb": "cn_ok_extra",
        "opera-android-free-esim-3gb": "cn_ok_extra",
        "jetpac-eterna-free-esim": "cn_ok_extra",
        "klook-data-bank-gift": "cn_ok_extra",
        # 大陆证件可线上过
        "unicom-esim-xianxian-2026": "cn_ok",
        "saily-us-number-annual": "cn_ok",
        "sosim-hk-esim-33-number": "cn_ok",
        "luckysim-hk-3y-138": "cn_ok",
        "dito-esim-cloud-number-63": "cn_ok",
        "sosim-hk-33-100gb-esim": "cn_ok",
        # 纯流量 / 全球数据卡：无身份要求
        "airalo-black25-unlimited": "none",
        "roamless-blackfriday50-5off": "none",
        "gigsky-visa-complimentary-data": "none",
        "gigsky-free-esim": "none",
        "airalo-first-order": "none",
        "flexiroam-mastercard-gdr-3gb": "none",
        "pelago-krisflyer-esim": "none",
        "nomad-trial-esim": "none",
        "saily-referral": "none",
        "ubigi-welcome": "none",
        "redbull-mobile-free-esim": "none",
        "rebtel-invite-10": "none",
        "horizon-free-europe-esim": "none",
        "kolet-virgin-atlantic-free-esim": "none",
        "garuda-esim-free-2gb": "none",
        "bitrefill-free-1gb-esim": "none",
        "easysim-free-1gb-esim": "none",
        "eskimo-free-esim": "none",
        "mypal-kolet-free-1gb-esim": "none",
        "esim-san-japan-free-1gb": "none",
        "gohub-free-trial-esim": "none",
        "gomoworld-free-trial-esim": "none",
        "roroesim-cs-trial-300mb": "none",
        "iroamly-free-500mb-trial": "none",
        "eskimo-referral-500mb": "none",
        "roamless-free-trial-500mb": "none",
        "roami-free-100mb-esim": "none",
        "keepgo-free-trial-100mb": "none",
        "firsty-free-esim-global": "none",
        "bamboosim-bfcm-45off": "none",
        "travelgoogoo-visa-free-esim-apac": "none",
    }
)

KYC_NOTES: dict[str, str] = {
    "a1-croatia-prepaid-esim": "下单只填姓名/邮箱/电话，未见证件上传",
    "vodafone-nl-prepaid-esim": "无需证件，线上付款即开",
    "asda-mobile-payg-esim": "不看证件，但充值仅接受英国地址登记的卡",
    "lebara-uk-payg-esim": "不看证件，但非英国卡/地址常被反欺诈拦下",
    "chattr-freedom-one-black-friday-80": "不查证件与信用，只要姓名、邮箱和付款卡，18 岁以上",
    "play-pl-prepaid-esim-rwk": "护照 + 人脸拍照验证，需 PESEL 或证件号",
    "ctexcel-hk-gba-prepaid": "eSIM 须到香港湾仔服务点线下办理，实名可用旅行证件",
    "starryblu-60sgd-signup": "大陆护照 + 身份证地址证明",
    "clearstreet-3pct-cash-match": "需美国税号与住址",
    "usbank-business-checking-1500": "需 SSN/EIN 与美国网点所在州",
    "raisin-stack-welcome-bonus-1000": "需 SSN/ITIN",
    "apple-card-double-daily-cash": "需 SSN/ITIN 与美国信用记录",
    "capital-one-360-checking-400": "需 SSN/ITIN、美国地址与手机号",
    "citizens-bank-400-checking": "需 SSN/ITIN 与当地州地址",
    "sofi-checking-400-direct-deposit": "需美国身份与地址",
    "chase-total-checking-400": "需 SSN/ITIN 与美国地址",
    "td-bank-checking-300": "需美国当地州地址",
    "ally-spending-300": "需美国身份与地址",
    "etrade-premium-savings-200": "需美国居民身份",
    "rakuten-alliant-checking-200": "需美国居民或 U.S. Person",
    "schwab-referral-brokerage-1000": "需美国居民身份",
    "onepay-50-signup-bonus": "需 SSN/ITIN",
    "moomoo-us-black-friday-2026": "需 SSN，大陆不可开户",
    "bybit-eu-card-welcome-120": "仅 EEA 居民",
    "wise-invite": "外区 Wise 可能抽查当地居留许可证",
    "revolut-referral": "Revolut 要求当地合法居留证明",
    "revolut-uk-signup-20": "Revolut 要求当地合法居留证明",
    "hsbc-premier-switch-500": "需英国居民与 £10 万收入/资产",
    "za-bank-mgm-welcome-2000": "访港旅客可用内地证件开户",
    "pingandb-hk-new-customer-nov2026": "需本人到港，App 定位核验",
    "antbank-macau-nov2026": "需本人到澳门，身份证 + 港澳通行证",
    "ifast-golden-ticket-50": "内地用户可远程开户",
    "starryblu-free-virtual-card": "大陆护照 + 国内地址证明",
    "uupay-new-user-1usdt-card": "大陆身份证可 KYC",
    "kast-5pct-fiat-funding-nov2026": "护照 KYC，需海外银行入金",
    "kiro-students-year-1000": "名单内 133 所海外院校",
    "thai-aipass-free-ai-models": "仅泰国国籍，需 ThaID 实名",
    "codex-students-100": "仅美/加在读学生",
    "chatgpt-student-credits-fr": "仅法国在读学生",
    "google-ai-student": "需学生认证与非大陆区账号环境",
    "sakura-ai-engine-glm-deepseek-free": "需日本手机号与信用卡",
    "sesame-voice-ai-free": "App 未上架中国大陆与香港",
    "hark-pro-free-agent": "仅美/英/欧盟区 App Store",
    "mistral-vibe-pro-lechonk-3m": "需欧洲 IP",
    "lg-exaone-25-free-api": "中国大陆访问受限",
    "pickle-ai-free-agent-jpkr": "仅日/韩账号",
    "saily-us-number-annual": "护照 + 人脸 KYC",
    "sosim-hk-esim-33-number": "护照可实名",
    "luckysim-hk-3y-138": "香港储值卡强制实名，护照可办，需线上提交并由官方核实（最多 2 个工作日）",
    "dito-esim-cloud-number-63": "护照登记，可全程云开",
    "sosim-hk-33-100gb-esim": "香港使用须实名（护照可），纯外游可不登记",
    "umobile-ultra5g-tourist-esim-my": "须本人到马来西亚机场扫码",
    "du-uae-free-tourist-esim": "须入境阿联酋后领取",
    "eand-uae-free-visitor-line-esim": "须入境阿联酋后激活",
    "true-tat-asean-tourist-sim-8gb": "须在泰国机场现场领卡",
    "talkmobile-150gb-half-price-3m": "需英国地址、英国银行卡与信用检查",
    "opera-android-free-esim-3gb": "免费额度只在 11 个市场发放",
    "jetpac-eterna-free-esim": "仅 10 个合资格国家，其余进等候名单",
    "klook-data-bank-gift": "账户居住地须为台/泰/马/越",
}

# ---------------------------------------------------------------- 2026-11-21 五站首轮深挖新增
KYC.update(
    {
        "google-ai-blackfriday-annual-50": "cn_ok_extra",
        "octopus-mobile-welcome-150": "cn_ok_extra",
        "usims-free-esim-1gb": "cn_ok_extra",
        "openai-academic-researchers-plus-2026": "foreign_only",
        "wells-fargo-everyday-checking-325": "foreign_only",
        "mercury-business-checking-500": "foreign_only",
        "tastytrade-sweetbonus-2000": "foreign_only",
        "etrade-max-rate-checking-400": "foreign_only",
        "boa-advantage-tiered-1000": "foreign_only",
        "bmo-relationship-checking-2000": "foreign_only",
        "pnc-virtual-wallet-400": "foreign_only",
        "amex-rewards-checking-300": "foreign_only",
        "boc-unionpay-overseas-3pct": "cn_ok",
        "icbc-global-travel-plus-2pct": "cn_ok",
    }
)
KYC_NOTES.update(
    {
        "google-ai-blackfriday-annual-50": "需已有付费订阅与可用的 Google 支付方式",
        "octopus-mobile-welcome-150": "需八达通 App/银包，Android 还需 Google Wallet",
        "usims-free-esim-1gb": "需非 +86 号码收验证码；须 eSIM 机型",
        "openai-academic-researchers-plus-2026": "需海外合资格高校研究型教职/博后",
        "wells-fargo-everyday-checking-325": "需 SSN/ITIN 与美国地址，且排除签 W-8 的非居民",
        "mercury-business-checking-500": "需美国注册公司与 EIN，个体户不行",
        "tastytrade-sweetbonus-2000": "仅美国合法居民",
        "etrade-max-rate-checking-400": "需美国税号与地址",
        "boa-advantage-tiered-1000": "需 SSN/ITIN 与美国地址",
        "bmo-relationship-checking-2000": "需美国 BMO 客户与专属 promo code",
        "pnc-virtual-wallet-400": "需美国税号与地址，非居民线上多被拒",
        "amex-rewards-checking-300": "需已有 Amex 美国卡或储蓄/CD 关系",
        "boc-unionpay-overseas-3pct": "持大陆中行银联信用卡即可，报名走中行 App/公众号",
        "icbc-global-travel-plus-2pct": "持大陆工行环球旅行 Plus 卡即可",
    }
)

KYC.update({
    "a1-croatia-prepaid-esim": "none",
    "vodafone-nl-prepaid-esim": "none",
    "asda-mobile-payg-esim": "none",
    "lebara-uk-payg-esim": "none",
    "chattr-freedom-one-black-friday-80": "none",
    "play-pl-prepaid-esim-rwk": "cn_ok",
    "ctexcel-hk-gba-prepaid": "foreign_only",
    "starryblu-60sgd-signup": "cn_ok",
})

KYC.update(
    {
        # 2026-11-23：SIMHub 读卡器 eSIM 工具，无账号、免实名
        "simhub-esim-reader-vowifi": "none",
    }
)
KYC_NOTES.update(
    {
        "simhub-esim-reader-vowifi": "无账号无实名，卡资料只存本机；走 GitHub 自签安装",
    }
)

# 2026-11-23 crypto 比赛 7 条：领奖核验用护照 / 证件 + 地址证明，大陆可过
KYC.update(
    {
        "tradingview-cme-the-leap-nov2026": "cn_ok",
        "gnoland-gnome-tavern-hackathon": "cn_ok",
        "gensyn-agent-arena-evidence-mining": "cn_ok",
        "immunefi-base-everest-audit-comp": "cn_ok",
        "reactive-omni-buildathon": "none",
        "quote-trade-alphaleague-paper": "cn_ok",
        "futuur-midterms-2026": "cn_ok",
    }
)
KYC_NOTES.update(
    {
        "tradingview-cme-the-leap-nov2026": "免费 Basic 账号可参赛，领奖时可能核验年龄/身份/居住地",
        "gnoland-gnome-tavern-hackathon": "先报名参赛，获奖者才需 KYC（护照可过）",
        "gensyn-agent-arena-evidence-mining": "领奖需 KYC 与制裁筛查，护照可过",
        "immunefi-base-everest-audit-comp": "KYC 需护照或政府证件 + 地址证明",
        "quote-trade-alphaleague-paper": "领奖前核验身份与所在地，美国用户仅限 Paper",
        "futuur-midterms-2026": "领奖可能核验身份、年龄与所在地",
    }
)

# 2026-11-27 全量历史免费 eSIM 深挖新增 10 条
KYC.update(
    {
        "tmobile-trial-30d": "cn_ok_extra",
        "google-fi-free-trial-7d": "foreign_only",
        "textnow-free-esim": "cn_ok_extra",
        "mobifone-vietnam-free-esim-10gb": "cn_ok_extra",
        "tim-test-drive-esim-30gb": "foreign_only",
        "umobile-ultra5g-trial-7d": "foreign_only",
        "walutomat-esim-1grosz": "cn_ok_extra",
        "roameogo-free-1gb": "none",
        "airvoy-free-data-tasks": "none",
        "yoho-mobile-free-esim-asia": "none",
    }
)

# ------------------------------------------------------------------ vowifi
VOWIFI: dict[str, str] = {}

_NUMBERED = {
    # 含号 / 可收短信的 eSIM（运营商是否支持 VoWiFi 未见官方确认 → unknown）
    "wooriwon-mobile-black-friday",
    "ymobile-yahoo-store-benefits",
    "uq-mobile-sim-debut-20000",
    "ahamo-mnp-20000-points",
    "hellomobile-foreigner-180k-naverpay",
    "uq-oyakouenwari-1100",
    "ymobile-parent-child-discount",
    "ymobile-sim-trial-two-months-free",
    "att-us-free-trial-30d",
    "verizon-free-trial-30d",
    "cricket-free-trial-14d",
    "unicom-esim-xianxian-2026",
    "revolut-mobile-ireland",
    "airvoice-us-free-trial-10gb",
    "voxi-friends-with-benefits-20",
    "airtel-postpaid-free-roaming",
    "etisalat-wasel-flexi-10gb-esim",
    "eand-uae-free-visitor-line-esim",
    "bitel-peru-esim-7days-unlimited",
    "touch-lebanon-magic-welcome-3gb",
    "sosim-hk-33-100gb-esim",
    "sosim-hk-esim-33-number",
    "xl-indonesia-free-esim-5gb",
    "ooredoo-qatar-easysim-welcome",
    "dito-esim-cloud-number-63",
    "mpt-po-pyaw-po-ya-10x-data",
    "atom-flexi-friday-100gb-spin",
    "true-tat-asean-tourist-sim-8gb",
    # 2026-11-27 新增含号条目
    "tmobile-trial-30d",
    "google-fi-free-trial-7d",
    "textnow-free-esim",
    "mobifone-vietnam-free-esim-10gb",
    "tim-test-drive-esim-30gb",
    "umobile-ultra5g-trial-7d",
}
VOWIFI.update({i: "unknown" for i in _NUMBERED})
VOWIFI["saily-us-number-annual"] = "false"  # App 内 VoIP，不是运营商 VoWiFi
VOWIFI["asda-mobile-payg-esim"] = "true"  # 官方 Wi-Fi 通话对所有客户免费
VOWIFI.update({i: "unknown" for i in ("a1-croatia-prepaid-esim","vodafone-nl-prepaid-esim","lebara-uk-payg-esim","play-pl-prepaid-esim-rwk","ctexcel-hk-gba-prepaid")})
# 2026-11-24：Lucky SIM 只写支持 VoLTE，未提 VoWiFi
VOWIFI["luckysim-hk-3y-138"] = "unknown"
# 2026-11-24：Chattr 官网与帮助中心都未提 Wi-Fi 通话
VOWIFI["chattr-freedom-one-black-friday-80"] = "unknown"

# ---------------------------------------------------------------- utility
UTILITY = {
    # 免费域名 / 免费主机、容器、VPS、云电脑（长期白拿、无需付款）
    "oracle-always-free",
    "cloudflare-workers-free",
    "digitalplat-freedomain-dpdns",
    "gravatar-free-domain-1y",
    "l53-ggff-free-domain-2y-2026",
    "hoody-free-cloud-computers",
    "altare-always-free-container",
    "cloady-free-tier",
    "instabox-free-cloud-machine",
    "lxi-be-free-hosting-5gb",
    "antideploy-free-1vcpu-1gb",
    "vyce-cloud-free-vps",
    # eSIM B 案：含号 + 可云开 + 年保号 ≤¥100 + 有依据能在陆收短信
    "dito-esim-cloud-number-63",
    "sosim-hk-esim-33-number",
    # 免费虚拟卡
    "starryblu-free-virtual-card",
    "a1-croatia-prepaid-esim",
}

# 需要补「抽查居留」提示的条目
RESIDENCY_RISK = {
    "wise-invite": "2026-10 起外区 Wise 会在护照国与注册居住国不一致时抽查当地居留许可证、≥90 天长签或 UK eVisa（含 share code），英区/加区已有大批账号被抽查；国区账号无实体卡。",
    "revolut-referral": "Revolut 明确要求当地合法居留证明，可能抽查居留许可证；无当地居留的云开账号有被清退风险。",
    "revolut-uk-signup-20": "Revolut 明确要求当地合法居留证明，可能抽查居留许可证；无当地居留的云开账号有被清退风险。",
}


# ------------------------------------------------ 2026-12-01 批量补齐（eSIM 65 + 银行 38）
# 这批条目是 11-28 之后收录的，此前只在 data/deals.json 里带着 kyc_level，标定表里没有
# 对应行，label_deals.py --check 直接报「漏标 103 条」。口径不变，仍是上面四档：
#   none          无实名、无当地居留 / 地址门槛，线上即可办理
#   cn_ok         大陆身份证或护照线上可过
#   cn_ok_extra   证件可过，但另需海外号码 / 海外地址 / 外币卡 / 学生身份 / 本人到场
#   foreign_only  需当地证件、税号、地址、居留，或只能用当地在网号码、只能本人到场
# 与数据原值不同的只有两条，都是原值与本条 conditions 直接冲突：
#   povo-sukatto-park-esim-ticket（原 none → foreign_only）：povo2.0 新规要日本身份与地址，
#     且特典只在日本五城会场现场发放；
#   vodafone-samoa-ding-tuesday-data（原 none → foreign_only）：只对 Vodafone Samoa 在网预付
#     号码生效，没有当地号码就拿不到。
# 其余条目沿用数据里的既有标定（页面已在展示），这里只补上 table 行与依据备注。
KYC.update(
    {
        # -------------------------------------------------------------- eSIM（65 条）
        "visible-plus-pro-annual-225": "foreign_only",
        "rakuten-mobile-mikitani-13000": "foreign_only",
        "simba-16-recharge-roamfree-500": "foreign_only",
        "ctexcel-uk-bf-half-6m": "foreign_only",
        "krungthai-wealth-gother-esim-10gb": "foreign_only",
        "povo-sukatto-park-esim-ticket": "foreign_only",
        "povo-fukusen-new-line-data-bonus": "foreign_only",
        "dtcpay-esim-5gb-6m": "cn_ok_extra",
        "etihad-abu-dhabi-pass-free-sim": "none",
        "visible-us-free-trial-15d": "foreign_only",
        "klarmobil-100gb-bf2026": "foreign_only",
        "nubank-nucel-free-trial-10d": "foreign_only",
        "instabridge-free-esim-us": "foreign_only",
        "sun-phuquoc-free-esim-5gb": "foreign_only",
        "trip-com-member-free-esim": "none",
        "norma-connect-start-esim": "cn_ok",
        "yesim-promo-codes-nov2026": "none",
        "vodafone-samoa-ding-tuesday-data": "foreign_only",
        "sas-travel-esim-hubby": "none",
        "hahasim-hk-prepaid-number": "none",
        "bait-mx-qr-free-esim-2gb": "foreign_only",
        "klook-rewards-free-esim": "none",
        "airfrance-klm-kolet-free-1gb": "none",
        "air-india-kolet-free-1gb": "none",
        "tarom-ubigi-free-1gb": "none",
        "agoda-vip-diamond-free-esim": "none",
        "omio-kolet-free-1gb": "none",
        "flixbus-kolet-free-1gb-esim": "none",
        "cosim-free-esim-1gb": "none",
        "privjet-free-esim-1gb-74": "none",
        "stayconnected365-free-trial-esim": "none",
        "esimgg-estonia-372-number": "none",
        "roam-app-quest-free-esim": "none",
        "simfuse-free-esim-landing": "none",
        "clubsim-hk-prepaid-number": "cn_ok_extra",
        "wanderly-free-esim-trial-500mb": "none",
        "mobi-year-end-8country-300mb-free": "cn_ok_extra",
        "almond-esim-free-1gb-jp": "none",
        "cfe-internet-mx-free-esim": "foreign_only",
        "gomo-th-annual-99-esim": "foreign_only",
        "maaltalknow-free-1gb-esim": "none",
        "pexx-free-1gb-esim": "foreign_only",
        "thomas-cook-kolet-free-1gb": "none",
        "skt-air-musinsa-zero-won-12m": "foreign_only",
        "linemo-5th-anniversary-paypay-20000": "foreign_only",
        "skt-air-friends-84000p": "foreign_only",
        "povo2-hapitas-esim-6500": "foreign_only",
        "ubigi-blackfriday-20-unlimited": "none",
        "maya-mobile-black-friday-bogo-esim": "none",
        "uplus-umobile-8month-free-code": "foreign_only",
        "nomad-black-friday-2026": "none",
        "travelkon-bfcm-50off-esim": "none",
        "bnesim-sg-50gb-noexpiry-bf": "none",
        "eskimo-gift-1gb-code": "none",
        "mobiesim-japan-3day-unlimited-free": "cn_ok_extra",
        "giffgaff-200gb-12-18m-bf": "foreign_only",
        "ubigi-cnet-free-500mb": "none",
        "jegotrip-cmlink-free-20gb-uk": "cn_ok_extra",
        "vodafone-london-network-trial-esim": "foreign_only",
        "roam-esim-bot-drei-1gb": "none",
        "esimnote-free-1gb-esim": "none",
        "airhub-free-trial-200mb": "none",
        "usmobile-bf-18mo-unlimited-288": "foreign_only",
        "qatar-visit-saudi-holiday-free-esim": "none",
        "saily-black-friday-20": "none",
        # -------------------------------------------------------------- 银行 / 卡（38 条）
        "hsbc-us-premier-3000": "cn_ok",
        "huntington-business-checking-1000": "foreign_only",
        "qantas-amex-ultimate-75k": "foreign_only",
        "westpac-altitude-qantas-black-90k": "foreign_only",
        "keybank-checking-300-500-nov2026": "foreign_only",
        "truist-one-checking-500": "foreign_only",
        "columbia-bank-business-checking-500": "foreign_only",
        "fifth-third-momentum-checking-450": "foreign_only",
        "regions-lifegreen-checking-400": "foreign_only",
        "bforbank-bforzen-330-2026": "foreign_only",
        "cornerstone-community-fcu-250": "foreign_only",
        "netspend-200-dd-400": "foreign_only",
        "chong-hing-rao-500-hk2026": "cn_ok_extra",
        "solid-card-referral-10-60": "foreign_only",
        "sony-bank-wallet-ps-8000": "foreign_only",
        "trust-bank-sg-refer-and-earn": "foreign_only",
        "satispay-alba35-35-bonus": "foreign_only",
        "mufg-emutoku-4000": "foreign_only",
        "zopa-biscuit-20-referral": "foreign_only",
        "infini-card-ai-50-cashback": "cn_ok_extra",
        "quppy-gb-iban-usdt-2026": "cn_ok",
        "citizens-checking-savings-3000": "foreign_only",
        "longbridge-sg-singsaver-438": "foreign_only",
        "uob-evol-singsaver-400-sg": "foreign_only",
        "skyla-visa-signature-4pct-250": "foreign_only",
        "webull-sg-singsaver-260": "foreign_only",
        "hsbc-my-ringgitplus-tng-800": "foreign_only",
        "hsbc-hk-red-welcome-850": "foreign_only",
        "moomoo-sg-singsaver-130": "foreign_only",
        "uob-my-ringgitplus-tng-300": "foreign_only",
        "kazakhstan-eresidency-freedom-49": "cn_ok_extra",
        "maribank-sg-referral-nov2026": "foreign_only",
        "ig-uk-shares1knov-500": "foreign_only",
        "ambank-my-ringgitplus-tng-200": "foreign_only",
        "shopback-30-signup-bonus-bf": "foreign_only",
        "x-money-card-black-friday-5pct": "foreign_only",
        "olive-smart-touch-vpoint-5000": "foreign_only",
        "topcashback-au-apple-10pct-cashback": "none",
    }
)
KYC_NOTES.update(
    {
        "visible-plus-pro-annual-225": "仅限美国新客，需美国地址并在美国境内激活",
        "rakuten-mobile-mikitani-13000": "需日本住址、本人确认文件与本人名义日本信用卡",
        "simba-16-recharge-roamfree-500": "只对新加坡 SIMBA 在网号码充值生效",
        "ctexcel-uk-bf-half-6m": "不下证件，但首次激活要英国/欧盟网络或拉起 VoWiFi",
        "krungthai-wealth-gother-esim-10gb": "限 Krungthai WEALTH 资产达标客户 + 指定 KTC 卡",
        "povo-sukatto-park-esim-ticket": "povo2.0 新规需日本身份与地址，且须本人到日本会场领取",
        "dtcpay-esim-5gb-6m": "护照 + 海外地址证明 + 非 +86 号码，地址证明常需重交",
        "etihad-abu-dhabi-pass-free-sim": "需 Etihad 抵达阿布扎比的机票，落地后机场或市区指定点领取",
        "visible-us-free-trial-15d": "仅限美国境内激活、美国新客，无需绑卡",
        "klarmobil-100gb-bf2026": "需德国收货/账单地址与 PostIdent 或 Video-Ident 核验",
        "nubank-nucel-free-trial-10d": "需 Nubank 账户与巴西 CPF，每 CPF 限一次",
        "instabridge-free-esim-us": "需美国地址与一张仅核验不扣款的银行卡",
        "sun-phuquoc-free-esim-5gb": "需该航司国际航班机票 + 护照 eKYC，同一护照 30 天一次",
        "trip-com-member-free-esim": "需 Trip.com 白金及以上会员，只在 App 内兑付",
        "norma-connect-start-esim": "§172 TKG 身份核验，护照实测可过；需德国收货地址",
        "vodafone-samoa-ding-tuesday-data": "只对 Vodafone Samoa 在网预付号码生效，且限周二经 Ding 充值",
        "sas-travel-esim-hubby": "需 EuroBonus 账户与官方判定合格的 SAS 机票",
        "hahasim-hk-prepaid-number": "仅香港本地服务需实名；大陆漫游收短信可免登记",
        "bait-mx-qr-free-esim-2gb": "需墨西哥 CURP 实名，指定门店扫 QR 激活",
        "klook-rewards-free-esim": "按 Klook Rewards 等级发放，须在 Klook 买合格 eSIM 时套用",
        "tarom-ubigi-free-1gb": "入口只在 TAROM 订票完成页 / My Booking / 在线值机",
        "omio-kolet-free-1gb": "需 Omio 账户与一笔已完成订单",
        "cosim-free-esim-1gb": "需银行卡做一次 $0 验卡，每个目的地限一次",
        "privjet-free-esim-1gb-74": "需 WhatsApp 或语音验号，不收虚拟号与接码号",
        "esimgg-estonia-372-number": "无需实名，付款即开",
        "simfuse-free-esim-landing": "须已到目的地国，用社交账号登录 + 验卡",
        "clubsim-hk-prepaid-number": "香港法例要求实名，护照或港澳通行证可办，不支持内地身份证",
        "mobi-year-end-8country-300mb-free": "下单需韩国手机号收短信验证",
        "cfe-internet-mx-free-esim": "需墨西哥官方证件、CURP 与获批邮区地址",
        "gomo-th-annual-99-esim": "官方商品页写明 Thai only，只卖持泰国身份证客户",
        "maaltalknow-free-1gb-esim": "韩国用户不适用；仅 App 内领取",
        "pexx-free-1gb-esim": "需完成 KYC；官方未写明支持哪些国家（待核实）",
        "thomas-cook-kolet-free-1gb": "需英国 Thomas Cook 套餐游订单，单订机票或酒店不算",
        "skt-air-musinsa-zero-won-12m": "需韩国 19 岁以上本人实名，限 010 新号或携号转入",
        "linemo-5th-anniversary-paypay-20000": "需日本住址与本人确认文件",
        "skt-air-friends-84000p": "需韩国 19 岁以上本人实名，限 010 新号或携入",
        "povo2-hapitas-esim-6500": "需日本身份证明与地址；只限 eSIM 新规",
        "maya-mobile-black-friday-bogo-esim": "需先激活已购套餐才发免费码，每账号一次",
        "uplus-umobile-8month-free-code": "需韩国本人实名与韩国手机号",
        "jegotrip-cmlink-free-20gb-uk": "需英国手机号注册，且须在内地以外激活（已归档）",
        "vodafone-london-network-trial-esim": "不需要上传证件，但需伦敦定位、伦敦邮编与非 Vodafone 体系的英国号码；2026 年条款另要求英国居民与英国账单地址",
        "roam-esim-bot-drei-1gb": "需 Telegram；实测靠邀人或直购，2026-11-23 已无信号（已归档）",
        "esimnote-free-1gb-esim": "已归档：实测领不到，二维码为前端伪造，勿用",
        "usmobile-bf-18mo-unlimited-288": "仅美国，须从别家携号转入，VoIP 号不算",
        "qatar-visit-saudi-holiday-free-esim": "须自驾经陆路入境、挂非卡塔尔车牌，注册 11/27 截止",
        "hsbc-us-premier-3000": "官网要求申请人身处列明国家之一（社区教程称含中国，以申请页列表为准）；需护照与地址证明，$5 万起入金",
        "huntington-business-checking-1000": "需美国企业主体与十州之一的企业地址",
        "qantas-amex-ultimate-75k": "澳洲公民 / PR / 长期签证 + 本地收入与信用记录",
        "westpac-altitude-qantas-black-90k": "澳洲/新西兰公民、PR 或有效期≥1 年的临时签证 + 澳洲收入 A$75,000+ 与本地信用记录",
        "keybank-checking-300-500-nov2026": "住址须在覆盖州，需美国税号与 offer code",
        "truist-one-checking-500": "需美国税号与指定州实体地址",
        "columbia-bank-business-checking-500": "需美国企业主体与加州网点现场办理",
        "fifth-third-momentum-checking-450": "需美国税号与指定州实体地址",
        "regions-lifegreen-checking-400": "限 15 州，须先登记再开户",
        "bforbank-bforzen-330-2026": "须居住在欧盟并完成视频/证件核验，中国大陆地址不符合开户条件",
        "cornerstone-community-fcu-250": "需纽约州地址与SSN/ITIN",
        "netspend-200-dd-400": "需 SSN/ITIN 与政府证件，非美国居民无法通过身份验证",
        "chong-hing-rao-500-hk2026": "内地居民须身处香港，用内地居民身份证遥距开户",
        "solid-card-referral-10-60": "需 KYC；大陆、美国、印度等 7 地不在支持名单",
        "sony-bank-wallet-ps-8000": "需日本在住并能过本人确认",
        "trust-bank-sg-refer-and-earn": "需新加坡公民/PR/EP，Singpass 与 MyInfo 验证",
        "satispay-alba35-35-bonus": "需意大利税号与地址，中国护照可NFC完成实名，但居住地门槛卡在意区",
        "mufg-emutoku-4000": "需日本在留资格、日本地址与本人确认文件",
        "zopa-biscuit-20-referral": "仅英国居民、英国税务居民，非美国公民",
        "infini-card-ai-50-cashback": "需 Sumsub 验证 + 首充 US$10；大陆护照 + 海外地址为社区实测，官方未写明",
        "quppy-gb-iban-usdt-2026": "中国身份证/护照可过，无需海外地址证明（社区实测）；iOS 需外区 App Store",
        "citizens-checking-savings-3000": "需美国税号与指定州实体地址",
        "longbridge-sg-singsaver-438": "限新加坡公民/PR/EP 与准证持有者",
        "uob-evol-singsaver-400-sg": "需新加坡地址、本地手机号与年收入 S$30,000",
        "skyla-visa-signature-4pct-250": "需美国 SSN/ITIN 与信用记录",
        "webull-sg-singsaver-260": "限新加坡居民，且此前未注册过 Webull",
        "hsbc-my-ringgitplus-tng-800": "须持马来西亚MyKad（当地身份证），外国人办不了",
        "hsbc-hk-red-welcome-850": "需香港身份證及入息證明；非永久居民須持9個月以上在港僱傭合約",
        "moomoo-sg-singsaver-130": "限新加坡居民，只认 SingSaver 渠道",
        "uob-my-ringgitplus-tng-300": "需马来西亚地址与本地手机号",
        "kazakhstan-eresidency-freedom-49": "中国护照+NFC人脸可线上办，需+86号码与邮箱",
        "maribank-sg-referral-nov2026": "需新加坡公民/PR/准证，Singpass 开户，推荐码只限首次申请",
        "ig-uk-shares1knov-500": "仅英国居民、18 岁以上 IG 全新客户",
        "ambank-my-ringgitplus-tng-200": "需马来西亚地址与本地手机号，经 RinggitPlus 申请",
        "shopback-30-signup-bonus-bf": "仅当地站点新用户，需绑定当地 PayPal 收款",
        "x-money-card-black-friday-5pct": "X Money仅对美国居民开放，需SSN与身份验证",
        "olive-smart-touch-vpoint-5000": "需日本在留资格、日本地址与日本手机号，App内本人确认",
        "topcashback-au-apple-10pct-cashback": "需澳区账户与澳洲收货地址，只认 Apple 在线商店",
    }
)

# 含号码的 eSIM：运营商是否支持 VoWiFi 未见官方确认 → unknown（与既有口径一致）
VOWIFI.update(
    {
        i: "unknown"
        for i in (
            "visible-plus-pro-annual-225",
            "rakuten-mobile-mikitani-13000",
            "simba-16-recharge-roamfree-500",
            "ctexcel-uk-bf-half-6m",
            "visible-us-free-trial-15d",
            "klarmobil-100gb-bf2026",
            "nubank-nucel-free-trial-10d",
            "instabridge-free-esim-us",
            "norma-connect-start-esim",
            "hahasim-hk-prepaid-number",
            "bait-mx-qr-free-esim-2gb",
            "esimgg-estonia-372-number",
            "clubsim-hk-prepaid-number",
            "cfe-internet-mx-free-esim",
            "gomo-th-annual-99-esim",
            "skt-air-musinsa-zero-won-12m",
            "linemo-5th-anniversary-paypay-20000",
            "skt-air-friends-84000p",
            "uplus-umobile-8month-free-code",
            "giffgaff-200gb-12-18m-bf",
            "jegotrip-cmlink-free-20gb-uk",
            "vodafone-london-network-trial-esim",
            "roam-esim-bot-drei-1gb",
            "usmobile-bf-18mo-unlimited-288",
        )
    }
)
# 纯流量 / 无号码的旅行 eSIM：main() 对 esim 分类默认写 n/a，用不到显式条目，
# 这里仍列出来只为让「哪些是本轮核过的纯流量卡」一眼可见（不回写数据）。
_VOWIFI_DATA_ONLY = {
    "krungthai-wealth-gother-esim-10gb", "povo-sukatto-park-esim-ticket",
    "povo-fukusen-new-line-data-bonus", "dtcpay-esim-5gb-6m",
    "etihad-abu-dhabi-pass-free-sim", "sun-phuquoc-free-esim-5gb",
    "trip-com-member-free-esim", "yesim-promo-codes-nov2026",
    "vodafone-samoa-ding-tuesday-data", "sas-travel-esim-hubby",
    "klook-rewards-free-esim", "airfrance-klm-kolet-free-1gb",
    "air-india-kolet-free-1gb", "tarom-ubigi-free-1gb",
    "agoda-vip-diamond-free-esim", "omio-kolet-free-1gb",
    "flixbus-kolet-free-1gb-esim", "cosim-free-esim-1gb",
    "privjet-free-esim-1gb-74", "stayconnected365-free-trial-esim",
    "roam-app-quest-free-esim", "simfuse-free-esim-landing",
    "wanderly-free-esim-trial-500mb", "mobi-year-end-8country-300mb-free",
    "almond-esim-free-1gb-jp", "maaltalknow-free-1gb-esim",
    "pexx-free-1gb-esim", "thomas-cook-kolet-free-1gb",
    "povo2-hapitas-esim-6500", "ubigi-blackfriday-20-unlimited",
    "maya-mobile-black-friday-bogo-esim", "nomad-black-friday-2026",
    "travelkon-bfcm-50off-esim", "bnesim-sg-50gb-noexpiry-bf",
    "eskimo-gift-1gb-code", "mobiesim-japan-3day-unlimited-free",
    "ubigi-cnet-free-500mb", "esimnote-free-1gb-esim",
    "airhub-free-trial-200mb", "qatar-visit-saudi-holiday-free-esim",
    "saily-black-friday-20",
}


# 非 Bank / eSIM 分类里原有非默认 kyc_level 的条目（23 条）：标定表若无这些行，
# main() 会把它们一律写回 none，等于把已经发布的口径抹平。数值与数据现状一致。
KYC.update(
    {
        "iflytek-spark-x26-1b-free-tokens": "cn_ok",
        "qoder-research-program-20000": "cn_ok_extra",
        "teleai-xing41-preview-1b-tokens": "cn_ok",
        "tencent-cloudbase-miniprogram-ai-pack": "cn_ok",
        "autoclaw-new-user-200m-tokens": "cn_ok",
        "linemo-perplexity-pro-6m-free": "foreign_only",
        "mistral-pro-education-student": "cn_ok",
        "ecos-trial-mining-s21xp-30d": "cn_ok_extra",
        "purevpn-130-cashback-topcashback-au": "cn_ok_extra",
        "gate-us-35-usdt-new-user": "foreign_only",
        "ebs-aisoop-free-ai-kr": "foreign_only",
        "cn-university-free-token-2026": "cn_ok",
        "glm-coding-plan-flash-double": "cn_ok",
        "povo2-povo-ai-chatgpt55-free": "foreign_only",
        "tencent-lightvela-free-month": "cn_ok",
        "sensenova-token-plan-free-beta": "cn_ok",
        "tencent-hunyuan-hy3d-3-6-free": "cn_ok",
        "xai-grok-startups": "cn_ok_extra",
        "ethena-pay-black-friday-50-cashback": "foreign_only",
        "kiroween-2026-4000-credits": "foreign_only",
        "qwen4-max-token-plan-half-price": "cn_ok",
        "thai-aipass-gemini-enterprise-free": "foreign_only",
        "autoclaw-weekly-100m-tokens-nov23": "cn_ok",
    }
)
# 2026-12-01：GitHub 同类项目调研新增的 7 条，逐条按正文条件标定
KYC.update(
    {
        "binance-pay-apac-holiday-cashback": "foreign_only",
        "aws-activate-credits-200000": "cn_ok_extra",
        "microsoft-startups-150k-credits": "cn_ok_extra",
        "raenest-global-bounty-13000": "none",
        "multihopper-build-route-challenge": "none",
        "figma-education-free-pro": "none",
        "canva-education-free": "none",
    }
)
KYC_NOTES.update(
    {
        "raenest-global-bounty-13000": "报名只要 Raenest 账号；领 USDC 奖金时按平台要求做身份核验",
        "multihopper-build-route-challenge": "报名与上线产品免费；领奖与分成结算时需身份与钱包核验",
        "binance-pay-apac-holiday-cashback": "需完成 Binance KYC 的亚太区账号；中国大陆不在可服务范围",
        "aws-activate-credits-200000": "需公司实体与融资信息；AWS 账户须升级付费计划（要绑卡）",
        "microsoft-startups-150k-credits": "需公司实体与 Azure 订阅；申请页会核对公司与产品信息",
        "figma-education-free-pro": "需学校邮箱或学籍/在职证明，非实名证件",
        "canva-education-free": "需教育邮箱或在职证明，非实名证件",
        "ecos-trial-mining-s21xp-30d": "注册仅需邮箱；提现需KYC，大陆访问可能受限",
        "purevpn-130-cashback-topcashback-au": "需TopCashback AU账户与澳洲提现方式",
        "gate-us-35-usdt-new-user": "需美国支持州地址与 KYC，纽约等地不可参加",
        "ethena-pay-black-friday-50-cashback": "需非美人士与海外证件/地址；美国、英国、欧盟居民不可用，中国大陆与台湾暂未开放",
        "thai-aipass-gemini-enterprise-free": "仅泰国公民，需 ThaID 实名",
        "povo-fukusen-new-line-data-bonus": "需日本身份证明与日本地址（本人确认）",
        "ecos-rewards-500thd-500btc": "仅需邮箱注册即可赚THD；领加密奖品或大额奖品前才可能要求KYC（条款10.5）",
    }
)


def main() -> None:
    deals = json.loads(DATA.read_text(encoding="utf-8"))
    ids = {d["id"] for d in deals}
    unknown = (set(KYC) | set(KYC_NOTES) | set(VOWIFI) | UTILITY | set(RESIDENCY_RISK)) - ids
    if unknown:
        raise SystemExit(f"标定表里有不存在的 id：{sorted(unknown)}")

    missing = []
    for d in deals:
        cat = d.get("category")
        if cat == "esim":
            if d["id"] not in KYC:
                missing.append((d["id"], "kyc_level"))
            if d["id"] not in VOWIFI:
                VOWIFI[d["id"]] = "n/a"
        elif cat == "bank":
            if d["id"] not in KYC:
                missing.append((d["id"], "kyc_level"))
        elif d["id"] not in KYC:
            KYC[d["id"]] = "none"
    if missing:
        raise SystemExit(f"漏标：{missing}")

    for d in deals:
        d["kyc_level"] = KYC[d["id"]]
        if d.get("category") == "esim":
            d["vowifi"] = VOWIFI[d["id"]]
        else:
            d.pop("vowifi", None)
        d["utility"] = 1 if d["id"] in UTILITY else 0
        if d["id"] in KYC_NOTES:
            d["kyc_note"] = KYC_NOTES[d["id"]]
        else:
            d.pop("kyc_note", None)
        if d["id"] in RESIDENCY_RISK:
            note = RESIDENCY_RISK[d["id"]]
            if note not in (d.get("risk") or ""):
                d["risk"] = (d.get("risk") or "").rstrip("。") + "。" + note if d.get("risk") else note

    DATA.write_text(
        json.dumps(deals, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    from collections import Counter

    print("kyc_level:", Counter(d["kyc_level"] for d in deals))
    print("vowifi:", Counter(d.get("vowifi") for d in deals if d["category"] == "esim"))
    print("utility:", sum(d["utility"] for d in deals))


if __name__ == "__main__":
    main()
