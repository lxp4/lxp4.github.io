#!/usr/bin/env python3
"""nyl星图 — 联盟项目注册表（data/affiliates.json）的读取与合规解析。

两条铁律：

1. **默认不生效**：顶层 `active` 为 false 时，`resolve()` 对任何条目都返回 None，
   站点的链接与未接入时完全一致。总开关打开后，还要该项目自己的 `active` 为 true
   且 `status == "verified"`，才可能挂上链接。
2. **按分区走不同策略**（与 `/disclosure/` 的口径一致）：
   - `secondary`（bank / crypto）：主按钮永远是官方直链；邀请链接 / 邀请码只进
     详情页的次级说明块，并标「推广」。
   - `link`（esim / cloud / ai / software）：主按钮可用含佣链接，必须带
     `rel="sponsored noopener noreferrer"`、「推广」标与「不增加你的费用」披露。

另外两条兜底：已归档条目（status == "expired"）一律不挂佣；条目自己写了
`aff_ok: false` 也一律不挂。`aff_url` 必须过 http(s) 白名单，`javascript:` 之类
的值直接当作没有。
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "data" / "affiliates.json"

_HTTP_RE = re.compile(r"^https?://", re.I)
_CACHE: dict[str, object] = {"mtime": None, "data": None}


def _is_http(value: object) -> str:
    text = str(value or "").strip()
    return text if _HTTP_RE.match(text) else ""


def load(path: Path | None = None) -> dict:
    """读注册表；文件不存在时返回一个「全部关闭」的空配置，构建照常进行。"""
    target = path or CONFIG
    try:
        mtime = target.stat().st_mtime
    except OSError:
        return {"version": 0, "active": False, "programs": []}
    if _CACHE["data"] is not None and _CACHE["mtime"] == mtime and path is None:
        return _CACHE["data"]  # type: ignore[return-value]
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"version": 0, "active": False, "programs": []}
    if not isinstance(data, dict):
        return {"version": 0, "active": False, "programs": []}
    data.setdefault("programs", [])
    if path is None:
        _CACHE["mtime"], _CACHE["data"] = mtime, data
    return data


def programs() -> list[dict]:
    return [p for p in load().get("programs", []) if isinstance(p, dict) and p.get("id")]


def enabled() -> list[dict]:
    """总开关打开、项目自身也打开且条款已核实的项目（披露页只列这些为「已接入」）。"""
    cfg = load()
    if not cfg.get("active"):
        return []
    return [
        p for p in programs()
        if p.get("active") and p.get("status") == "verified"
    ]


def _host(value: object) -> str:
    raw = str(value or "").strip()
    if not raw:
        return ""
    if not _HTTP_RE.match(raw):
        raw = "https://" + raw
    try:
        host = (urlsplit(raw).hostname or "").lower()
    except ValueError:
        return ""
    for prefix in ("www.", "m.", "old.", "amp.", "mobile."):
        if host.startswith(prefix):
            host = host[len(prefix):]
    return host


def _domain_hit(host: str, domains: list[str]) -> bool:
    if not host:
        return False
    for domain in domains:
        dom = _host(domain)
        if dom and (host == dom or host.endswith("." + dom)):
            return True
    return False


def program_for(deal: dict) -> dict | None:
    """按 program_id（显式优先）或域名匹配一个项目。"""
    pid = str(deal.get("program_id") or "").strip()
    items = programs()
    if pid:
        for prog in items:
            if prog.get("id") == pid:
                return prog
        return None
    host = _host(deal.get("domain")) or _host(deal.get("url"))
    if not host:
        return None
    for prog in items:
        if _domain_hit(host, [str(d) for d in (prog.get("domains") or [])]):
            return prog
    return None


def policy_of(prog: dict) -> str:
    """项目的合规策略：secondary（官方直链 + 次级邀请码）或 link（含佣主按钮）。"""
    text = str(prog.get("policy") or "").strip()
    if text in ("secondary", "link"):
        return text
    cats = set(prog.get("categories") or [])
    return "secondary" if cats & {"bank", "crypto"} else "link"


def resolve(deal: dict) -> dict | None:
    """给一条优惠解析出可用的推广信息；不该挂佣时返回 None。

    返回 {"program", "kind": "link"|"secondary", "href", "coupon", "policy"}。
    """
    cfg = load()
    if not cfg.get("active"):
        return None
    if deal.get("status") == "expired":
        return None
    if deal.get("aff_ok") is False:
        return None
    prog = program_for(deal)
    if not prog:
        return None
    if not prog.get("active") or prog.get("status") != "verified":
        return None
    policy = policy_of(prog)
    href = _is_http(prog.get("aff_url"))
    coupon = str(prog.get("coupon_code") or "").strip()
    if policy == "link":
        if not href:
            return None
        return {"program": prog, "kind": "link", "href": href,
                "coupon": coupon, "policy": policy}
    # secondary：银行 / 加密。链接与邀请码都只进次级说明，没有就不显示。
    if not href and not coupon:
        return None
    return {"program": prog, "kind": "secondary", "href": href,
            "coupon": coupon, "policy": policy}


def validate() -> list[str]:
    """配置体检：ID 唯一、域名与链接格式、策略与分区自洽。"""
    errors: list[str] = []
    cfg = load()
    seen: set[str] = set()
    known_cats = {"ai", "crypto", "bank", "cloud", "esim", "software"}
    for prog in programs():
        pid = str(prog.get("id"))
        if pid in seen:
            errors.append(f"affiliates: 项目 id 重复（{pid}）")
        seen.add(pid)
        if not str(prog.get("name") or "").strip():
            errors.append(f"affiliates: {pid} 缺 name")
        cats = set(prog.get("categories") or [])
        if not cats or cats - known_cats:
            errors.append(f"affiliates: {pid} 的 categories 不在六个分区内（{sorted(cats)}）")
        for key in ("aff_url", "apply_url", "source_url"):
            raw = str(prog.get(key) or "").strip()
            if raw and not _is_http(raw):
                errors.append(f"affiliates: {pid}.{key} 不是 http(s) 链接")
        if policy_of(prog) == "secondary" and cats - {"bank", "crypto"}:
            errors.append(f"affiliates: {pid} 走 secondary 策略但含非银行/加密分区（{sorted(cats)}）")
        for domain in (prog.get("domains") or []):
            if not _host(domain):
                errors.append(f"affiliates: {pid} 的域名无法解析（{domain}）")
        if prog.get("active") and prog.get("status") == "verified":
            if policy_of(prog) == "link" and not _is_http(prog.get("aff_url")):
                errors.append(f"affiliates: {pid} 已启用 link 策略但没有 aff_url")
            if policy_of(prog) == "secondary" and not (
                _is_http(prog.get("aff_url")) or prog.get("coupon_code")
            ):
                errors.append(f"affiliates: {pid} 已启用 secondary 策略但既无 aff_url 也无 coupon_code")
    if cfg.get("active") and not enabled():
        errors.append("affiliates: 总开关已开，但没有任何项目同时满足 active 与 verified")
    return errors
