#!/usr/bin/env python3
"""生成品牌标记（四芒星 / 罗盘星）的全部图标位图，并写出矢量源文件。

    python3 scripts/make_brand.py

输出：
    assets/logo.svg                  矢量源（手写的同一套几何，可无限放大）
    assets/favicon-16.png            浏览器标签页
    assets/favicon-32.png            高分屏标签页
    assets/favicon-48.png            桌面快捷方式
    assets/favicon-96.png            顶栏品牌标记（build_site.py 的 brand-mark）
    assets/favicon-192.png           Android / PWA
    assets/favicon-512.png           PWA 与分享封面素材
    assets/apple-touch-icon.png      iOS 主屏（180×180，不透明底）
    favicon.ico                      16/32/48 三尺寸

图形：圆角方块（星紫渐变）+ 居中的四芒星（象牙白渐变）+ 右下角一颗陶橘小点。
所有几何都由下面的常数算出，改颜色只改 PALETTE。
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"

# 星紫主色 / 深紫 / 象牙白 / 陶橘点缀
TOP = (0x1C, 0x1F, 0x24)
BOT = (0x0D, 0x0F, 0x12)
STAR_TOP = (0xFB, 0xF3, 0xE2)
STAR_BOT = (0xE7, 0xD3, 0xA8)
DOT = (0xBF, 0x42, 0x27)

S = 1024                      # 母版边长，最后按需缩放
PAD = 0                       # 圆角方块铺满画布（iOS 会自己再切圆角）
RADIUS = int(S * 0.225)       # 圆角半径：方块 22.5%
STAR_R = S * 0.335            # 星尖到中心的距离
WAIST = 0.155                 # 内凹程度：控制点离中心的距离（占 STAR_R）
STAR_CY = S * 0.495           # 星心略高于正中，视觉更稳
DOT_R = S * 0.052
DOT_POS = (S * 0.712, S * 0.706)


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def vgrad(size, top, bottom):
    img = Image.new("RGB", (size, size), top)
    d = ImageDraw.Draw(img)
    for y in range(size):
        d.line([(0, y), (size, y)], fill=lerp(top, bottom, y / max(1, size - 1)))
    return img


def sparkle_points(cx, cy, r, waist=WAIST, steps=28):
    """四芒星：四个尖（上右下左）+ 每段用二次曲线内凹，采样成多边形。"""
    pts = []
    tips = [(0, -1), (1, 0), (0, 1), (-1, 0)]
    for i in range(4):
        ax, ay = tips[i]
        bx, by = tips[(i + 1) % 4]
        p0 = (cx + ax * r, cy + ay * r)
        p2 = (cx + bx * r, cy + by * r)
        # 控制点落在两个尖之间的对角方向上，越靠中心越细
        diag = (ax + bx, ay + by)
        norm = math.hypot(*diag) or 1
        c = (cx + diag[0] / norm * r * waist, cy + diag[1] / norm * r * waist)
        for s in range(steps):
            t = s / steps
            x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * c[0] + t ** 2 * p2[0]
            y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * c[1] + t ** 2 * p2[1]
            pts.append((x, y))
    return pts


def build(size: int, flat: bool = False) -> Image.Image:
    base = vgrad(S, TOP, BOT).convert("RGBA")
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([PAD, PAD, S - PAD - 1, S - PAD - 1], RADIUS, fill=255)
    base.putalpha(mask)

    if not flat:
        # 星体：用一张象牙白渐变 + 星形遮罩贴上去
        star_layer = vgrad(S, STAR_TOP, STAR_BOT).convert("RGBA")
        smask = Image.new("L", (S, S), 0)
        ImageDraw.Draw(smask).polygon(sparkle_points(S / 2, STAR_CY, STAR_R), fill=255)
        star_layer.putalpha(smask)
        base.alpha_composite(star_layer)
        d = ImageDraw.Draw(base)
        d.ellipse([DOT_POS[0] - DOT_R, DOT_POS[1] - DOT_R,
                   DOT_POS[0] + DOT_R, DOT_POS[1] + DOT_R], fill=DOT + (255,))
    if size != S:
        base = base.resize((size, size), Image.LANCZOS)
    return base


def write_svg() -> None:
    """与位图同一套几何的矢量源（viewBox 0 0 1024 1024）。"""
    cx, cy = 512, 512 * 0.99
    r = 1024 * 0.335
    w = r * WAIST
    tips = {"n": (cx, cy - r), "e": (cx + r, cy), "s": (cx, cy + r), "w": (cx - r, cy)}
    ctrl = {"ne": (cx + w * 0.7071, cy - w * 0.7071), "se": (cx + w * 0.7071, cy + w * 0.7071),
            "sw": (cx - w * 0.7071, cy + w * 0.7071), "nw": (cx - w * 0.7071, cy - w * 0.7071)}
    path = (f"M{tips['n'][0]:.1f} {tips['n'][1]:.1f} "
            f"Q{ctrl['ne'][0]:.1f} {ctrl['ne'][1]:.1f} {tips['e'][0]:.1f} {tips['e'][1]:.1f} "
            f"Q{ctrl['se'][0]:.1f} {ctrl['se'][1]:.1f} {tips['s'][0]:.1f} {tips['s'][1]:.1f} "
            f"Q{ctrl['sw'][0]:.1f} {ctrl['sw'][1]:.1f} {tips['w'][0]:.1f} {tips['w'][1]:.1f} "
            f"Q{ctrl['nw'][0]:.1f} {ctrl['nw'][1]:.1f} {tips['n'][0]:.1f} {tips['n'][1]:.1f} Z")
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024" role="img" aria-label="优惠星图 PerkAtlas">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#7766FF"/><stop offset="1" stop-color="#4633C4"/>
    </linearGradient>
    <linearGradient id="star" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#FFFFFF"/><stop offset="1" stop-color="#ECE8FF"/>
    </linearGradient>
  </defs>
  <rect width="1024" height="1024" rx="230" fill="url(#bg)"/>
  <path d="{path}" fill="url(#star)"/>
  <circle cx="{DOT_POS[0]:.0f}" cy="{DOT_POS[1]:.0f}" r="{DOT_R:.0f}" fill="#F0885C"/>
</svg>
'''
    (OUT / "logo.svg").write_text(svg, encoding="utf-8")


def main() -> None:
    master = build(S)
    for size in (16, 32, 48, 96, 192, 512):
        img = master if size == S else master.resize((size, size), Image.LANCZOS)
        path = OUT / f"favicon-{size}.png"
        img.save(path, "PNG", optimize=True)
        print(f"wrote {path.relative_to(ROOT)} · {size}×{size}")

    # iOS 主屏图标不要透明通道，铺一层同色底
    apple = Image.new("RGB", (180, 180), TOP)
    apple.paste(master.convert("RGB").resize((180, 180), Image.LANCZOS), (0, 0))
    apple.save(OUT / "apple-touch-icon.png", "PNG", optimize=True)
    print("wrote assets/apple-touch-icon.png · 180×180")

    ico_sizes = [16, 32, 48]
    master.resize((48, 48), Image.LANCZOS).save(
        ROOT / "favicon.ico", format="ICO", sizes=[(s, s) for s in ico_sizes])
    print("wrote favicon.ico · 16/32/48")

    write_svg()
    print("wrote assets/logo.svg")


if __name__ == "__main__":
    main()
