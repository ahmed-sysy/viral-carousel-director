"""Viral Carousel Director — Deterministic Playwright PNG + LinkedIn PDF Renderer & WCAG QA Engine.

Supports two input modes:
  1) --spec <carousel.json> : Builds a crisp 8-archetype multi-slide deck using verified themes,
     built-in SVG icons, Arabic RTL / English LTR typography, inline SVGs, or 3D/photo visuals.
  2) --html <custom.html>   : Renders any custom HTML containing `.slide` elements.

Outputs automatically into --out-dir:
  - 01-*.png .. NN-*.png         (pixel-exact PNGs via Playwright — zero html2canvas Arabic bugs)
  - <pdf_filename>.pdf           (native multi-page LinkedIn Document PDF with zero trailing blank page)
  - preview_board.html           (self-contained browser review board)
  - contact-sheet.jpg            (single compressed grid <= 1200px wide for 1-call visual QC)
  - qa_report.json               (WCAG 2.2 AA contrast + safe margins + overflow + overlap + PDF page count)
  - x-pack/                      (optional via --export-x-pack: up to 4 slides + publishing-kit.txt)
"""

from __future__ import annotations

import argparse
import base64
import copy
import html as html_lib
import json
import math
import re
import shutil
import sys
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

try:
    from pypdf import PdfReader
except ImportError:  # pragma: no cover
    PdfReader = None  # type: ignore[assignment]

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

REPO_DIR = Path(__file__).resolve().parent.parent
THEMES_PATH = REPO_DIR / "presets" / "themes.json"

RATIO_MAP: dict[str, tuple[int, int]] = {
    "4:5": (1080, 1350),
    "1:1": (1080, 1080),
    "16:9": (1600, 900),
    "9:16": (1080, 1920),
}

VALID_ARCHETYPES = {
    "hero_hook",
    "giant_stat",
    "myth_vs_reality",
    "worked_formula",
    "checklist",
    "before_after",
    "quote_card",
    "cta_close",
    # Convenient aliases
    "purple_cow",
    "worked_math",
    "quote_bubble",
    "point",
}

ICONS: dict[str, str] = {
    "rocket": '<path d="M4.5 16.5c-1.5 1.26-2 5-2 5s3.74-.5 5-2c.71-.84.7-2.13-.09-2.91a2.18 2.18 0 0 0-2.91-.09z"/><path d="M12 15l-3-3a22 22 0 0 1 2-3.95A12.88 12.88 0 0 1 22 2c0 2.72-.78 7.5-6 11a22.35 22.35 0 0 1-4 2z"/><path d="M9 12H4s.55-3.03 2-4c1.62-1.08 5 0 5 0"/><path d="M12 15v5s3.03-.55 4-2c1.08-1.62 0-5 0-5"/>',
    "shield": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/>',
    "cpu": '<rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 14h3M1 9h3M1 14h3"/>',
    "layers": '<polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/>',
    "sparkles": '<path d="m12 3-1.912 5.813a2 2 0 0 1-1.275 1.275L3 12l5.813 1.912a2 2 0 0 1 1.275 1.275L12 21l1.912-5.813a2 2 0 0 1 1.275-1.275L21 12l-5.813-1.912a2 2 0 0 1-1.275-1.275L12 3Z"/><path d="M5 3v4M19 17v4M3 5h4M17 19h4"/>',
    "alert": '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
    "check": '<circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/>',
    "target": '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>',
    "chart": '<path d="M3 3v18h18"/><path d="M18 17V9"/><path d="M13 17V5"/><path d="M8 17v-3"/>',
    "bolt": '<polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>',
    "globe": '<circle cx="12" cy="12" r="10"/><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20"/><path d="M2 12h20"/>',
    "code": '<polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/>',
    "wand": '<path d="M15 4V2M15 16v-2M8 9h2M20 9h2M17.8 11.8 19 13M17.8 6.2 19 5M3 21l9-9M12.2 6.2 11 5"/>',
    "pdf": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><path d="M9 15h6"/><path d="M9 11h3"/>',
    "eye": '<path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/>',
    "ruler": '<path d="M21.3 15.3a2.4 2.4 0 0 1 0 3.4l-2.6 2.6a2.4 2.4 0 0 1-3.4 0L2.7 8.7a2.41 2.41 0 0 1 0-3.4l2.6-2.6a2.41 2.41 0 0 1 3.4 0Z"/><path d="m14.5 12.5 2-2"/><path d="m11.5 9.5 2-2"/><path d="m8.5 6.5 2-2"/><path d="m17.5 15.5 2-2"/>',
    "layout": '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18"/><path d="M9 21V9"/>',
}


def render_icon_svg(name: str, cls: str = "ui-icon") -> str:
    body = ICONS.get(str(name).strip().lower())
    if not body:
        return ""
    return (
        f'<svg class="{html_lib.escape(cls)}" viewBox="0 0 24 24" fill="none" '
        f'stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        f"{body}</svg>"
    )


# --- Color & Contrast Math ---

def hex_to_rgb(hx: str) -> tuple[int, int, int]:
    s = hx.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    if len(s) != 6:
        raise ValueError(f"Invalid hex color: {hx!r}")
    return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)


def srgb_to_lin(c: float) -> float:
    c /= 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rel_lum(rgb: tuple[int, int, int]) -> float:
    return 0.2126 * srgb_to_lin(rgb[0]) + 0.7152 * srgb_to_lin(rgb[1]) + 0.0722 * srgb_to_lin(rgb[2])


def contrast_ratio(fg: tuple[int, int, int], bg: tuple[int, int, int]) -> float:
    l1, l2 = rel_lum(fg), rel_lum(bg)
    hi, lo = max(l1, l2), min(l1, l2)
    return round((hi + 0.05) / (lo + 0.05), 2)


def rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(*[max(0, min(255, int(round(c)))) for c in rgb])


def is_dark_hex(hx: str) -> bool:
    return rel_lum(hex_to_rgb(hx)) < 0.32


# --- HTML & BiDi Helpers ---

def file_to_data_uri(path_str: str, base_dir: Path | None = None) -> str:
    if not path_str:
        return ""
    if path_str.startswith(("data:", "http://", "https://")):
        return path_str
    p = Path(path_str)
    if not p.is_absolute() and base_dir is not None:
        p = (base_dir / p).resolve()
    if not p.exists():
        return ""
    ext = p.suffix.lower().lstrip(".")
    mime = "image/jpeg" if ext in ("jpg", "jpeg") else ("image/svg+xml" if ext == "svg" else "image/png")
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def format_bidi_text(text: str, is_rtl: bool) -> str:
    """Escape HTML and isolate ratios, signed specs, currencies, dimensions, versions, and handles in LTR spans when RTL."""
    escaped = html_lib.escape(str(text)).replace("\n", "<br>")
    if not is_rtl:
        return escaped
    return re.sub(
        r"(\d+(?:\.\d+)?:\d+(?:\.\d+)?|[+\-]\d+(?:[.,]\d+)?(?:\s*(?:LUFS|dB|%|px|ms))?|\$\d[\d.,]*|\d+[x×]\d+|v\d+(?:\.\d+)?|@[A-Za-z0-9_.]+)",
        r'<span dir="ltr" class="bidi-ltr">\1</span>',
        escaped,
    )


def slugify_slide_name(name: str, fallback: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9\u0600-\u06FF_-]+", "-", str(name or "").strip()).strip("-")
    return cleaned[:40] or fallback


def load_themes(themes_path: Path = THEMES_PATH) -> dict[str, Any]:
    return json.loads(themes_path.read_text(encoding="utf-8"))


def resolve_brand_asset(path_str: str, brand_base_dir: Path | None) -> str:
    if not path_str or path_str.startswith(("data:", "http://", "https://")):
        return path_str
    p = Path(path_str)
    if not p.is_absolute() and brand_base_dir is not None:
        return str((brand_base_dir / p).resolve())
    return path_str


def apply_brand_profile(
    spec: dict[str, Any],
    brand: dict[str, Any],
    brand_base_dir: Path | None = None,
) -> dict[str, Any]:
    """Merge brand-profile.json defaults into a carousel spec without overriding explicit slide/spec choices."""
    merged = copy.deepcopy(spec)
    for key in ("handle", "website", "dir", "lang", "theme", "swipe_label", "end_label"):
        if not merged.get(key) and brand.get(key):
            merged[key] = brand[key]

    for logo_key in ("logo", "logo_dark_ground", "logo_light_ground"):
        if not merged.get(logo_key) and brand.get(logo_key):
            merged[logo_key] = resolve_brand_asset(str(brand[logo_key]), brand_base_dir)

    custom_pal = brand.get("custom_palette")
    if isinstance(custom_pal, dict):
        slides = merged.get("slides")
        if isinstance(slides, list):
            for sl in slides:
                if not isinstance(sl, dict):
                    continue
                for c_key in ("bg", "ink", "muted", "accent", "card_bg", "card_ink", "border"):
                    if not sl.get(c_key) and custom_pal.get(c_key):
                        sl[c_key] = custom_pal[c_key]

    return merged


def init_brand_profile(out_path: Path) -> Path:
    """Write a starter brand-profile.json file ready for customization."""
    starter = {
        "brand_name": "Your Brand Name",
        "handle": "@yourhandle",
        "website": "yourdomain.com",
        "logo": "",
        "dir": "ltr",
        "lang": "en",
        "theme": "obsidian-editorial",
        "voice_tone": "Direct, practical, experience-backed",
        "audience": "Creators, founders, and builders",
        "preferred_visual_mode": "3D editorial illustrations + code-drawn SVG diagrams",
        "custom_palette": {
            "bg": "#0B0F17",
            "ink": "#F8FAFC",
            "muted": "#CBD5E1",
            "accent": "#38BDF8",
            "card_bg": "#161E2E",
            "card_ink": "#F8FAFC",
            "border": "#334155",
        },
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(starter, ensure_ascii=False, indent=2), encoding="utf-8")
    return out_path


def resolve_slide_palette(slide: dict[str, Any], idx: int, theme: dict[str, Any]) -> dict[str, str]:
    cycle = theme["palette_cycle"]
    base = dict(cycle[idx % len(cycle)])
    if slide.get("palette_name"):
        for item in cycle:
            if item.get("name") == slide["palette_name"]:
                base = dict(item)
                break
    for k in ("bg", "ink", "muted", "accent", "card_bg", "card_ink", "border"):
        if slide.get(k):
            base[k] = slide[k]
    return base


def validate_spec(spec: dict[str, Any], themes: dict[str, Any]) -> list[str]:
    """Validate spec structure, aspect ratio, archetypes, and pre-render palette contrast."""
    errors: list[str] = []
    if not isinstance(spec, dict):
        return ["Spec root must be a JSON object."]

    ratio = spec.get("ratio", "4:5")
    if ratio not in RATIO_MAP:
        errors.append(f"Unsupported ratio {ratio!r}. Choose from: {', '.join(RATIO_MAP)}")

    theme_key = spec.get("theme") or spec.get("preset") or "obsidian-editorial"
    if theme_key not in themes:
        errors.append(f"Unknown theme {theme_key!r}. Available: {', '.join(themes)}")
        return errors

    theme = themes[theme_key]
    slides = spec.get("slides")
    if not isinstance(slides, list) or not slides:
        errors.append("Spec must contain a non-empty 'slides' array.")
        return errors

    for i, sl in enumerate(slides):
        if not isinstance(sl, dict):
            errors.append(f"Slide {i + 1}: must be an object.")
            continue
        stype = sl.get("type", "hero_hook" if i == 0 else ("cta_close" if i == len(slides) - 1 else "checklist"))
        if stype not in VALID_ARCHETYPES:
            errors.append(f"Slide {i + 1}: unknown archetype {stype!r}.")
        if not sl.get("headline") and not sl.get("quote"):
            errors.append(f"Slide {i + 1} ({stype}): missing 'headline' (or 'quote').")

        try:
            pal = resolve_slide_palette(sl, i, theme)
            bg_rgb = hex_to_rgb(pal["bg"])
            ink_rgb = hex_to_rgb(pal["ink"])
            muted_rgb = hex_to_rgb(pal["muted"])
            card_bg_rgb = hex_to_rgb(pal["card_bg"])
            card_ink_rgb = hex_to_rgb(pal["card_ink"])

            for label, fg_c, bg_c in (
                ("ink/bg", ink_rgb, bg_rgb),
                ("muted/bg", muted_rgb, bg_rgb),
                ("card_ink/card_bg", card_ink_rgb, card_bg_rgb),
            ):
                cr = contrast_ratio(fg_c, bg_c)
                if cr < 4.5:
                    errors.append(f"Slide {i + 1}: palette {label} contrast {cr}:1 < 4.5:1.")
        except ValueError as exc:
            errors.append(f"Slide {i + 1}: {exc}")

    return errors


# --- Slide Rendering ---

def render_visual_block(slide: dict[str, Any], base_dir: Path | None) -> str:
    if slide.get("svg"):
        return f'<div class="svg-wrap">{slide["svg"]}</div>'
    img_src = file_to_data_uri(slide.get("image", ""), base_dir)
    if img_src:
        fit = slide.get("image_fit", "contain")
        seamless = (slide.get("image_frame") is False) or bool(slide.get("seamless"))
        seamless_cls = " is-seamless" if seamless else ""
        return f'<img class="slide-img fit-{fit}{seamless_cls}" src="{img_src}" alt="">'
    return ""


def normalize_archetype(stype: str) -> str:
    aliases = {
        "purple_cow": "hero_hook",
        "worked_math": "worked_formula",
        "quote_bubble": "quote_card",
    }
    return aliases.get(stype, stype)


def render_slide_inner(
    slide: dict[str, Any],
    idx: int,
    total: int,
    theme: dict[str, Any],
    pal: dict[str, str],
    spec: dict[str, Any],
    base_dir: Path | None,
) -> str:
    is_rtl = spec.get("dir", theme.get("default_dir", "ltr")) == "rtl"
    raw_type = slide.get("type", "hero_hook" if idx == 0 else ("cta_close" if idx == total - 1 else "checklist"))
    stype = normalize_archetype(raw_type)

    handle = html_lib.escape(spec.get("handle", "@yourhandle"))
    website = html_lib.escape(spec.get("website", ""))
    swipe_label = spec.get("swipe_label", "اسحب ←" if is_rtl else "Swipe →")

    logo_path = (
        spec.get("logo_dark_ground") or theme.get("logo_dark_ground")
        if is_dark_hex(pal["bg"])
        else spec.get("logo_light_ground") or theme.get("logo_light_ground")
    )
    logo_uri = file_to_data_uri(spec.get("logo") or logo_path or "", base_dir)
    logo_html = f'<img class="footer-logo" src="{logo_uri}" alt="">' if logo_uri else ""

    headline = format_bidi_text(slide.get("headline", ""), is_rtl)
    subhead = format_bidi_text(slide.get("subhead", ""), is_rtl) if slide.get("subhead") else ""
    body = format_bidi_text(slide.get("body", ""), is_rtl) if slide.get("body") else ""
    kicker = format_bidi_text(slide.get("kicker", ""), is_rtl) if slide.get("kicker") else ""
    icon_svg = render_icon_svg(slide.get("icon", ""), "badge-svg") if slide.get("icon") else ""
    icon_badge = f'<span class="slide-icon-badge">{icon_svg}</span>' if icon_svg else ""

    visual_html = render_visual_block(slide, base_dir)
    img_mode = slide.get("image_mode", "box")

    pct = ((idx + 1) / max(1, total)) * 100.0
    progress_bar = f'<div class="slide-progress-track"><div class="slide-progress-fill" style="width:{pct:.1f}%;"></div></div>'

    top_bar = f"""
      <div class="slide-top">
        <span class="top-handle" dir="ltr">{handle}</span>
        <span class="top-count" dir="ltr">{idx + 1} / {total}</span>
      </div>
    """

    right_footer = (
        f'<span class="swipe-pill">{html_lib.escape(swipe_label)}</span>'
        if idx < total - 1
        else f'<span class="swipe-pill">{html_lib.escape(spec.get("end_label", "احفظ البوست" if is_rtl else "Save this"))}</span>'
    )
    footer_bar = f"""
      <div class="slide-footer">
        <div class="footer-brand">{logo_html}<span class="footer-site" dir="ltr">{website}</span></div>
        {right_footer}
      </div>
    """

    bg_layer = ""
    corner_layer = ""
    split_side = None
    split_visual = ""
    if visual_html and img_mode in ("full_bleed", "top_third_flat"):
        bg_layer = f'<div class="bg-visual-layer mode-{img_mode}">{visual_html}</div>'
        visual_html = ""
    elif visual_html and img_mode in ("split_left", "split_right"):
        split_side = img_mode
        split_visual = visual_html
        visual_html = ""
    elif visual_html and img_mode in ("corner_cutout", "corner_left", "corner_right"):
        corner_pos = "left" if (img_mode == "corner_left" or (img_mode == "corner_cutout" and is_rtl)) else "right"
        corner_layer = f'<div class="corner-visual corner-{corner_pos}">{visual_html}</div>'
        visual_html = ""

    def header_meta_row() -> str:
        if icon_badge and kicker:
            return f'<div class="header-meta-row">{icon_badge}<div class="kicker-tag">{kicker}</div></div>'
        if kicker:
            return f'<div class="kicker-tag">{kicker}</div>'
        if icon_badge:
            return f'<div class="header-meta-row">{icon_badge}</div>'
        return ""

    def title_block(h_tag: str = "h2", cls: str = "slide-h2", text: str = "") -> str:
        t_html = f'<{h_tag} class="{cls}">{text}</{h_tag}>'
        if icon_badge and not kicker:
            return f'<div class="slide-title-row">{icon_badge}{t_html}</div>'
        return t_html

    content_html = ""

    if stype == "hero_hook":
        big_num = format_bidi_text(slide.get("big_figure", ""), is_rtl) if slide.get("big_figure") else ""
        num_html = f'<div class="hero-big-figure">{big_num}</div>' if big_num else ""
        vis_box = f'<div class="hero-visual-stage mode-{img_mode}">{visual_html}</div>' if visual_html else ""
        content_html = f"""
          <div class="arch arch-hero">
            <div class="hero-copy-block">
              {header_meta_row()}
              {num_html}
              <h1 class="hero-h1">{headline}</h1>
              {f'<p class="hero-sub">{subhead or body}</p>' if (subhead or body) else ''}
            </div>
            {vis_box}
          </div>
        """

    elif stype == "quote_card":
        quote = format_bidi_text(slide.get("quote", slide.get("headline", "")), is_rtl)
        speaker = format_bidi_text(slide.get("speaker", ""), is_rtl) if slide.get("speaker") else ""
        side_cls = "side-flip" if (idx % 2 == 1) else ""
        content_html = f"""
          <div class="arch arch-quote {side_cls}">
            {header_meta_row() if kicker else ''}
            {title_block("h2", "slide-h2", headline) if (slide.get("quote") and slide.get("headline")) else (icon_badge if not kicker else '')}
            <div class="quote-bubble-card">
              <div class="quote-text">“{quote}”</div>
              {f'<div class="quote-speaker">{speaker}</div>' if speaker else ''}
            </div>
            <div class="quote-lower">
              {f'<p class="slide-body">{body}</p>' if body else ''}
              {f'<div class="inline-visual">{visual_html}</div>' if visual_html else ''}
            </div>
          </div>
        """

    elif stype == "worked_formula":
        rows = slide.get("rows", [])
        result_row = format_bidi_text(slide.get("result", ""), is_rtl) if slide.get("result") else ""
        rows_list = []
        for r in rows:
            val_raw = r.get("val", "")
            val_html = f'<span class="math-val" dir="ltr">{html_lib.escape(str(val_raw))}</span>' if val_raw else ""
            row_icon = render_icon_svg(r.get("icon", ""), "math-row-svg") if r.get("icon") else ""
            if row_icon:
                lead_html = f'<span class="math-icon-pill">{row_icon}</span>'
            else:
                lead_html = f'<span class="math-op" dir="ltr">{html_lib.escape(str(r.get("op", "+")))}</span>'
            rows_list.append(
                f'<div class="math-row">{lead_html}'
                f'<span class="math-label">{format_bidi_text(r.get("text", ""), is_rtl)}</span>'
                f'{val_html}</div>'
            )
        rows_html = "".join(rows_list)
        content_html = f"""
          <div class="arch arch-math">
            {header_meta_row() if kicker else ''}
            {title_block("h2", "slide-h2", headline)}
            <div class="math-card">
              {rows_html}
              {f'<div class="math-total">{result_row}</div>' if result_row else ''}
            </div>
            {f'<p class="slide-takeaway">{body or subhead}</p>' if (body or subhead) else ''}
            {f'<div class="inline-visual">{visual_html}</div>' if visual_html else ''}
          </div>
        """

    elif stype == "checklist":
        items = slide.get("items", [])
        items_html = []
        for it in items:
            ok = bool(it.get("ok", True))
            icon = (
                '<svg viewBox="0 0 24 24" class="chk-svg chk-ok"><path d="M5 13l4 4L19 7" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/></svg>'
                if ok
                else '<svg viewBox="0 0 24 24" class="chk-svg chk-no"><path d="M6 6l12 12M18 6L6 18" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round"/></svg>'
            )
            items_html.append(
                f'<div class="chk-row {"is-ok" if ok else "is-no"}">{icon}'
                f'<span class="chk-text">{format_bidi_text(it.get("text", ""), is_rtl)}</span></div>'
            )
        content_html = f"""
          <div class="arch arch-checklist">
            {header_meta_row() if kicker else ''}
            {title_block("h2", "slide-h2", headline)}
            {f'<p class="slide-sub">{subhead}</p>' if subhead else ''}
            <div class="chk-card">{"".join(items_html)}</div>
            {f'<p class="slide-takeaway">{body}</p>' if body else ''}
            {f'<div class="inline-visual">{visual_html}</div>' if visual_html else ''}
          </div>
        """

    elif stype == "before_after":
        b_title = format_bidi_text(slide.get("before_label", "قبل" if is_rtl else "Before"), is_rtl)
        a_title = format_bidi_text(slide.get("after_label", "بعد" if is_rtl else "After"), is_rtl)
        b_text = format_bidi_text(slide.get("before_text", ""), is_rtl)
        a_text = format_bidi_text(slide.get("after_text", ""), is_rtl)
        content_html = f"""
          <div class="arch arch-ba">
            {header_meta_row() if kicker else ''}
            {title_block("h2", "slide-h2", headline)}
            <div class="ba-stack">
              <div class="ba-box ba-before">
                <div class="ba-badge ba-badge-no">✕ {b_title}</div>
                <div class="ba-content">{b_text}</div>
              </div>
              <div class="ba-box ba-after">
                <div class="ba-badge ba-badge-ok">✓ {a_title}</div>
                <div class="ba-content">{a_text}</div>
              </div>
            </div>
            {f'<p class="slide-takeaway">{body}</p>' if body else ''}
            {f'<div class="inline-visual">{visual_html}</div>' if visual_html else ''}
          </div>
        """

    elif stype == "giant_stat":
        stat = format_bidi_text(slide.get("stat", ""), is_rtl)
        stat_label = format_bidi_text(slide.get("stat_label", ""), is_rtl) if slide.get("stat_label") else ""
        content_html = f"""
          <div class="arch arch-stat">
            {header_meta_row()}
            <div class="giant-stat-num">{stat}</div>
            {f'<div class="giant-stat-label">{stat_label}</div>' if stat_label else ''}
            <h2 class="slide-h2">{headline}</h2>
            {f'<p class="slide-body">{body or subhead}</p>' if (body or subhead) else ''}
            {f'<div class="inline-visual">{visual_html}</div>' if visual_html else ''}
          </div>
        """

    elif stype == "myth_vs_reality":
        myth = format_bidi_text(slide.get("myth", ""), is_rtl)
        myth_row = (
            f'<div class="header-meta-row">{icon_badge}<div class="myth-pill">✕ <span class="myth-strike">{myth}</span></div></div>'
            if icon_badge
            else f'<div class="myth-pill">✕ <span class="myth-strike">{myth}</span></div>'
        )
        content_html = f"""
          <div class="arch arch-myth">
            {myth_row}
            <h2 class="slide-h2">{headline}</h2>
            <div class="reality-card">
              <p class="reality-body">{body or subhead}</p>
            </div>
            {f'<div class="inline-visual">{visual_html}</div>' if visual_html else ''}
          </div>
        """

    elif stype == "cta_close":
        cta_btn = format_bidi_text(slide.get("cta", website or "Follow for more"), is_rtl)
        content_html = f"""
          <div class="arch arch-cta">
            {header_meta_row()}
            <h2 class="cta-h2">{headline}</h2>
            {f'<p class="cta-body">{body or subhead}</p>' if (body or subhead) else ''}
            <div class="cta-pill-box">{cta_btn}</div>
            {f'<div class="inline-visual cta-visual">{visual_html}</div>' if visual_html else ''}
          </div>
        """

    else:
        content_html = f"""
          <div class="arch arch-point">
            {header_meta_row() if kicker else ''}
            {title_block("h2", "slide-h2", headline)}
            {f'<p class="slide-body">{body or subhead}</p>' if (body or subhead) else ''}
            {f'<div class="inline-visual">{visual_html}</div>' if visual_html else ''}
          </div>
        """

    if split_side:
        split_cls = f"split-layout {split_side}"
        content_html = f"""
          <div class="{split_cls}">
            <div class="split-copy">{content_html}</div>
            <div class="split-media">{split_visual}</div>
          </div>
        """

    slide_name = slugify_slide_name(slide.get("name", stype), f"slide-{idx + 1}")
    ratio_cls = "ratio-" + spec.get("ratio", "4:5").replace(":", "x")
    extra_cls = (" has-corner" if corner_layer else "") + (" is-light-ground" if not is_dark_hex(pal["bg"]) else "")
    style_vars = (
        f"--s-bg:{pal['bg']};--s-ink:{pal['ink']};--s-muted:{pal['muted']};"
        f"--s-accent:{pal['accent']};--s-card-bg:{pal['card_bg']};"
        f"--s-card-ink:{pal['card_ink']};--s-border:{pal['border']};"
        f"--chk-ok:{'#34D399' if is_dark_hex(pal['card_bg']) else '#15803D'};"
        f"--chk-no:{'#FB7185' if is_dark_hex(pal['card_bg']) else '#B91C1C'};"
        f"--bg-offset-y:{int(slide.get('bg_offset_y', 0))}px;"
    )
    return f"""
      <div class="slide style-{theme.get('card_style', 'neo-editorial')} {ratio_cls}{extra_cls}" data-name="{slide_name}" style="{style_vars}">
        {progress_bar}
        {bg_layer}
        {corner_layer}
        <div class="slide-safe">
          {top_bar}
          <div class="slide-main">{content_html}</div>
          {footer_bar}
        </div>
      </div>
    """


def build_deck_html(spec: dict[str, Any], themes: dict[str, Any], base_dir: Path | None) -> tuple[str, int, int]:
    theme_key = spec.get("theme") or spec.get("preset") or "obsidian-editorial"
    theme = dict(themes.get(theme_key, next(iter(themes.values()))))

    ratio = spec.get("ratio", "4:5")
    width, height = RATIO_MAP.get(ratio, (1080, 1350))
    is_rtl = spec.get("dir", theme.get("default_dir", "ltr")) == "rtl"
    lang = spec.get("lang", "ar" if is_rtl else "en")
    dir_key = "rtl" if is_rtl else "ltr"

    fonts_bundle = theme.get("fonts", {})
    fonts = dict(fonts_bundle.get(dir_key) or fonts_bundle.get("ltr") or fonts_bundle)
    if spec.get("fonts"):
        fonts.update(spec["fonts"])
    if spec.get("card_style"):
        theme["card_style"] = spec["card_style"]

    title = html_lib.escape(spec.get("title", "Carousel Deck"))
    slides = spec.get("slides", [])
    total = len(slides)

    slide_figs = []
    for i, sl in enumerate(slides):
        pal = resolve_slide_palette(sl, i, theme)
        inner = render_slide_inner(sl, i, total, theme, pal, spec, base_dir)
        cap = html_lib.escape(f"{i + 1}. {sl.get('type', 'slide')} — {sl.get('headline', '')[:44]}")
        slide_figs.append(
            f'<figure class="board-fig"><div class="cell">{inner}</div><figcaption class="cap">{cap}</figcaption></figure>'
        )

    google_href = fonts.get("google_href", "")
    font_link = f'<link rel="stylesheet" href="{google_href}">' if google_href else ""

    html_doc = f"""<!DOCTYPE html>
<html lang="{lang}" dir="{'rtl' if is_rtl else 'ltr'}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
{font_link}
<style>
  :root {{
    --scale: 0.3;
    --w: {width}px;
    --h: {height}px;
    --font-display: {fonts['display']};
    --font-body: {fonts['body']};
    --font-mono: {fonts['mono']};
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    padding: 32px;
    background: #11141B;
    color: #F8FAFC;
    font-family: var(--font-body);
  }}
  .board-header {{
    margin-bottom: 24px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 16px;
  }}
  .board-header h1 {{ margin: 0 0 6px; font-family: var(--font-display); font-size: 24px; }}
  .board-header p {{ margin: 0; color: #94A3B8; font-size: 14px; }}
  .board-toolbar {{ display: flex; gap: 12px; align-items: center; }}
  .print-pdf-btn {{
    appearance: none;
    border: 2px solid #38BDF8;
    background: #0F172A;
    color: #F8FAFC;
    padding: 10px 18px;
    border-radius: 999px;
    font-family: var(--font-body);
    font-size: 14px;
    font-weight: 700;
    cursor: pointer;
  }}
  .print-pdf-btn:hover {{ background: #1E293B; }}
  .board {{ display: flex; flex-wrap: wrap; gap: 22px; }}
  .board-fig {{ margin: 0; }}
  .cell {{
    width: calc(var(--w) * var(--scale));
    height: calc(var(--h) * var(--scale));
    overflow: hidden;
    position: relative;
    border-radius: 6px;
    box-shadow: 0 12px 28px rgba(0,0,0,0.45);
  }}
  .cell .slide {{ transform: scale(var(--scale)); transform-origin: {'top right' if is_rtl else 'top left'}; }}
  .cap {{ font-size: 13px; color: #CBD5E1; margin-top: 8px; max-width: calc(var(--w) * var(--scale)); }}

  /* === SLIDE CORE === */
  .slide {{
    width: var(--w);
    height: var(--h);
    position: relative;
    overflow: hidden;
    background-color: var(--s-bg);
    color: var(--s-ink);
    font-family: var(--font-body);
    letter-spacing: 0;
    direction: {'rtl' if is_rtl else 'ltr'};
  }}
  .slide::before {{
    content: "";
    position: absolute;
    width: 680px;
    height: 680px;
    border-radius: 50%;
    top: -220px;
    right: -180px;
    background: radial-gradient(circle, var(--s-accent) 0%, transparent 70%);
    opacity: 0.08;
    pointer-events: none;
    z-index: 0;
  }}
  .slide.style-obsidian-grid {{
    background-image:
      linear-gradient(rgba(255,255,255,0.035) 1px, transparent 1px),
      linear-gradient(90deg, rgba(255,255,255,0.035) 1px, transparent 1px);
    background-size: 48px 48px;
  }}
  .slide.style-neo-editorial {{
    background-image: radial-gradient(rgba(15,23,42,0.06) 1.2px, transparent 1.2px);
    background-size: 28px 28px;
  }}
  .slide-progress-track {{
    position: absolute;
    inset-block-start: 0;
    inset-inline: 0;
    height: 6px;
    z-index: 4;
    background: rgba(128,128,128,0.16);
    display: flex;
    justify-content: flex-start;
  }}
  .slide-progress-fill {{
    height: 100%;
    background: var(--s-accent);
  }}
  .slide-safe {{
    position: relative;
    z-index: 2;
    width: 100%;
    height: 100%;
    padding: 64px 68px 60px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }}
  .bidi-ltr {{ display: inline-block; direction: ltr; unicode-bidi: isolate; }}

  /* Top & Footer */
  .slide-top {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-family: var(--font-mono);
    font-size: 24px;
    font-weight: 700;
    color: var(--s-muted);
    letter-spacing: 0;
  }}
  .slide-footer {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding-top: 16px;
    font-size: 24px;
    font-weight: 700;
    color: var(--s-muted);
  }}
  .footer-brand {{ display: flex; align-items: center; gap: 14px; }}
  .footer-logo {{ height: 34px; width: auto; display: block; }}
  .footer-site {{ font-family: var(--font-mono); font-size: 22px; font-weight: 700; }}
  .swipe-pill {{ font-family: var(--font-display); font-weight: 800; font-size: 26px; color: var(--s-ink); }}

  /* Background Visual Layers */
  .bg-visual-layer {{
    position: absolute;
    inset: 0;
    z-index: 1;
    pointer-events: none;
  }}
  .bg-visual-layer.mode-top_third_flat {{
    padding-top: 44px;
    padding-bottom: 72px;
  }}
  .bg-visual-layer.mode-top_third_flat .slide-img {{
    width: 100%;
    height: 100%;
    object-fit: contain;
    object-position: center bottom;
    transform: translateY(var(--bg-offset-y, 0px));
    display: block;
  }}
  .bg-visual-layer.mode-full_bleed .slide-img {{
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
  }}

  /* Main Area */
  .slide-main {{
    flex: 1;
    display: flex;
    flex-direction: column;
    justify-content: center;
    padding: 18px 0;
    min-height: 0;
  }}
  .arch {{
    display: flex;
    flex-direction: column;
    gap: 22px;
    height: 100%;
    justify-content: center;
  }}

  /* Icons & Meta Rows */
  .header-meta-row {{
    display: flex;
    align-items: center;
    gap: 14px;
    flex-wrap: wrap;
  }}
  .slide-title-row {{
    display: flex;
    align-items: center;
    gap: 18px;
  }}
  .slide-icon-badge {{
    width: 58px;
    height: 58px;
    flex-shrink: 0;
    border-radius: 16px;
    background: var(--s-card-bg);
    color: var(--s-accent);
    border: 2px solid var(--s-border);
    box-shadow: 0 8px 20px rgba(0,0,0,0.14);
    display: inline-flex;
    align-items: center;
    justify-content: center;
  }}
  .badge-svg {{ width: 30px; height: 30px; display: block; }}

  /* Typography */
  .kicker-tag {{
    display: inline-block;
    align-self: flex-start;
    padding: 10px 24px;
    background: var(--s-card-bg);
    color: var(--s-card-ink);
    border: 2px solid var(--s-border);
    border-radius: 999px;
    font-family: var(--font-display);
    font-weight: 800;
    font-size: 25px;
    box-shadow: 0 6px 18px rgba(0,0,0,0.12);
  }}
  .hero-big-figure {{
    font-family: var(--font-display);
    font-weight: 900;
    font-size: 124px;
    line-height: 1.05;
    color: var(--s-ink);
    font-variant-numeric: tabular-nums;
  }}
  .hero-h1 {{
    margin: 0;
    font-family: var(--font-display);
    font-weight: 900;
    font-size: 78px;
    line-height: 1.14;
    color: var(--s-ink);
    text-wrap: balance;
  }}
  .hero-sub {{
    margin: 0;
    font-size: 34px;
    line-height: 1.44;
    font-weight: 600;
    color: var(--s-muted);
    max-width: 96%;
  }}
  .slide-h2 {{
    margin: 0;
    font-family: var(--font-display);
    font-weight: 900;
    font-size: 58px;
    line-height: 1.18;
    color: var(--s-ink);
    text-wrap: balance;
  }}
  .slide-sub {{
    margin: 0;
    font-size: 32px;
    line-height: 1.44;
    font-weight: 600;
    color: var(--s-muted);
  }}
  .slide-body, .slide-takeaway {{
    margin: 0;
    font-size: 33px;
    line-height: 1.46;
    font-weight: 600;
    color: var(--s-ink);
  }}

  /* Hero & Visual Stages */
  .arch-hero {{ justify-content: space-between; gap: 20px; }}
  .hero-copy-block {{ display: flex; flex-direction: column; gap: 14px; }}
  .hero-visual-stage {{
    flex: 1;
    min-height: 280px;
    max-height: 490px;
    display: flex;
    align-items: center;
    justify-content: center;
    overflow: hidden;
    border-radius: 22px;
  }}
  .hero-visual-stage .svg-wrap, .inline-visual .svg-wrap, .split-media .svg-wrap {{
    width: 100%;
    height: 100%;
    display: flex;
    align-items: center;
    justify-content: center;
  }}
  .hero-visual-stage .svg-wrap svg, .inline-visual .svg-wrap svg, .split-media .svg-wrap svg {{
    width: 100%;
    height: 100%;
    max-height: 440px;
    display: block;
  }}
  .slide-img.fit-contain {{ max-width: 100%; max-height: 100%; object-fit: contain; display: block; }}
  .slide-img.fit-cover {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
  .slide-img.is-seamless {{
    border-radius: 22px;
    border: 0 !important;
    box-shadow: none !important;
    -webkit-mask-image: radial-gradient(ellipse 92% 88% at 50% 50%, #000 72%, transparent 100%);
    mask-image: radial-gradient(ellipse 92% 88% at 50% 50%, #000 72%, transparent 100%);
  }}
  .inline-visual {{
    max-height: 360px;
    display: flex;
    justify-content: center;
    align-items: center;
    overflow: hidden;
    border-radius: 18px;
    border: 3px solid var(--s-border);
    box-shadow: 0 14px 30px rgba(0,0,0,0.18);
    background: var(--s-card-bg);
  }}
  .inline-visual.cta-visual {{
    max-height: 420px;
  }}
  .inline-visual:has(.svg-wrap),
  .inline-visual:has(.is-seamless) {{
    border: 0;
    box-shadow: none;
    background: transparent;
  }}

  /* Split Visual Layouts */
  .split-layout {{
    display: flex;
    flex-direction: row;
    align-items: center;
    gap: 34px;
    height: 100%;
    direction: ltr;
  }}
  .split-layout.split_left {{ flex-direction: row-reverse; }}
  .split-copy {{
    flex: 1 1 56%;
    min-width: 0;
    direction: {'rtl' if is_rtl else 'ltr'};
  }}
  .split-media {{
    flex: 0 0 42%;
    height: 820px;
    max-height: 100%;
    display: flex;
    align-items: center;
    justify-content: center;
    overflow: hidden;
    border-radius: 22px;
  }}
  .split-media .slide-img {{
    width: 100%;
    height: 100%;
    object-fit: cover;
    object-position: center center;
    display: block;
    border-radius: 22px;
    border: 3px solid var(--s-border);
    box-shadow: 0 18px 36px rgba(0,0,0,0.22);
  }}
  .split-media .slide-img.fit-contain {{
    object-fit: contain;
    object-position: center center;
    border: 0;
    box-shadow: none;
  }}
  .split-copy .slide-h2 {{ font-size: 50px; line-height: 1.16; }}
  .split-copy .ba-box {{ padding: 22px 26px; }}
  .split-copy .ba-content {{ font-size: 29px; line-height: 1.38; }}
  .split-copy .slide-takeaway, .split-copy .slide-body, .split-copy .reality-body {{ font-size: 29px; line-height: 1.44; }}
  .split-copy .reality-card {{ padding: 28px 30px; }}
  .split-copy .myth-pill {{ font-size: 25px; padding: 12px 22px; }}
  .split-copy .chk-card {{ padding: 24px 26px; gap: 16px; }}
  .split-copy .chk-row {{ font-size: 28px; }}
  .split-copy .quote-bubble-card {{ padding: 30px 32px; }}
  .split-copy .quote-text {{ font-size: 36px; }}

  /* Corner Cutout */
  .corner-visual {{
    position: absolute;
    bottom: 112px;
    width: 320px;
    height: 320px;
    z-index: 3;
    pointer-events: none;
    display: flex;
    align-items: flex-end;
    justify-content: center;
  }}
  .corner-visual.corner-right {{ right: 48px; }}
  .corner-visual.corner-left {{ left: 48px; }}
  .corner-visual .slide-img {{
    width: 100%;
    height: 100%;
    object-fit: contain;
    object-position: center bottom;
    display: block;
  }}
  .slide.has-corner .slide-main {{
    justify-content: flex-start;
    padding-top: 24px;
    padding-bottom: 240px;
  }}
  .slide.has-corner .arch {{ justify-content: flex-start; gap: 22px; }}

  /* Quote Card */
  .quote-bubble-card {{
    background: var(--s-card-bg);
    color: var(--s-card-ink);
    border: 3px solid var(--s-border);
    border-radius: 18px;
    padding: 42px 46px;
    box-shadow: 0 14px 32px rgba(0,0,0,0.16);
    position: relative;
  }}
  .quote-text {{
    font-family: var(--font-display);
    font-weight: 800;
    font-size: 46px;
    line-height: 1.32;
  }}
  .quote-speaker {{
    margin-top: 20px;
    font-size: 28px;
    font-weight: 700;
    opacity: 0.9;
  }}

  /* Worked Formula */
  .math-card {{
    background: var(--s-card-bg);
    color: var(--s-card-ink);
    border: 3px solid var(--s-border);
    border-radius: 18px;
    padding: 30px 38px;
    box-shadow: 0 14px 32px rgba(0,0,0,0.16);
    display: flex;
    flex-direction: column;
    gap: 16px;
  }}
  .math-row {{
    display: flex;
    align-items: center;
    gap: 18px;
    font-size: 33px;
    font-weight: 700;
    line-height: 1.32;
  }}
  .math-op {{
    font-family: var(--font-mono);
    font-weight: 800;
    font-size: 34px;
    min-width: 34px;
    color: var(--s-accent);
  }}
  .math-icon-pill {{
    width: 44px;
    height: 44px;
    border-radius: 12px;
    border: 2px solid var(--s-border);
    color: var(--s-accent);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
  }}
  .math-row-svg {{ width: 24px; height: 24px; display: block; }}
  .math-label {{ flex: 1; }}
  .math-val {{ font-family: var(--font-mono); font-weight: 700; font-size: 30px; font-variant-numeric: tabular-nums; }}
  .math-total {{
    margin-top: 8px;
    padding-top: 18px;
    border-top: 3px solid var(--s-border);
    font-family: var(--font-display);
    font-weight: 900;
    font-size: 40px;
    line-height: 1.25;
  }}

  /* Checklist */
  .chk-card {{
    background: var(--s-card-bg);
    color: var(--s-card-ink);
    border: 3px solid var(--s-border);
    border-radius: 18px;
    padding: 30px 36px;
    box-shadow: 0 14px 32px rgba(0,0,0,0.16);
    display: flex;
    flex-direction: column;
    gap: 18px;
  }}
  .chk-row {{
    display: flex;
    align-items: flex-start;
    gap: 18px;
    font-size: 33px;
    font-weight: 700;
    line-height: 1.36;
  }}
  .chk-svg {{ width: 36px; height: 36px; flex-shrink: 0; margin-top: 4px; }}
  .chk-ok {{ color: var(--chk-ok, #15803D); }}
  .chk-no {{ color: var(--chk-no, #B91C1C); }}

  /* Before / After */
  .ba-stack {{ display: flex; flex-direction: column; gap: 20px; }}
  .ba-box {{
    background: var(--s-card-bg);
    color: var(--s-card-ink);
    border: 3px solid var(--s-border);
    border-radius: 18px;
    padding: 28px 34px;
    box-shadow: 0 12px 28px rgba(0,0,0,0.14);
  }}
  .ba-badge {{
    display: inline-block;
    padding: 8px 20px;
    border-radius: 999px;
    font-family: var(--font-display);
    font-weight: 900;
    font-size: 24px;
    margin-bottom: 12px;
  }}
  .ba-badge-no {{ background: #B91C1C; color: #FFFFFF; }}
  .ba-badge-ok {{ background: #15803D; color: #FFFFFF; }}
  .ba-content {{ font-size: 34px; font-weight: 700; line-height: 1.42; }}

  /* Giant Stat */
  .giant-stat-num {{
    font-family: var(--font-display);
    font-weight: 900;
    font-size: 146px;
    line-height: 1.05;
    color: var(--s-ink);
    font-variant-numeric: tabular-nums;
  }}
  .giant-stat-label {{
    font-family: var(--font-display);
    font-weight: 800;
    font-size: 35px;
    color: var(--s-muted);
    margin-top: -6px;
  }}

  /* Myth vs Reality */
  .myth-pill {{
    display: inline-block;
    align-self: flex-start;
    background: #991B1B;
    color: #FFFFFF;
    padding: 13px 26px;
    border-radius: 999px;
    font-family: var(--font-display);
    font-weight: 800;
    font-size: 28px;
    border: 2px solid #0F172A;
  }}
  .myth-strike {{ text-decoration: line-through; }}
  .reality-card {{
    background: var(--s-card-bg);
    color: var(--s-card-ink);
    border: 3px solid var(--s-border);
    border-radius: 18px;
    padding: 34px 38px;
    box-shadow: 0 14px 32px rgba(0,0,0,0.16);
  }}
  .reality-body {{ margin: 0; font-size: 35px; font-weight: 700; line-height: 1.48; }}

  /* CTA Close */
  .arch-cta {{ justify-content: center; gap: 22px; }}
  .cta-h2 {{
    margin: 0;
    font-family: var(--font-display);
    font-weight: 900;
    font-size: 68px;
    line-height: 1.15;
  }}
  .cta-body {{
    margin: 0;
    font-size: 33px;
    font-weight: 600;
    line-height: 1.46;
    color: var(--s-muted);
  }}
  .cta-pill-box {{
    display: inline-block;
    align-self: flex-start;
    background: var(--s-card-bg);
    color: var(--s-card-ink);
    border: 3px solid var(--s-border);
    border-radius: 999px;
    padding: 20px 42px;
    font-family: var(--font-display);
    font-weight: 900;
    font-size: 36px;
    box-shadow: 0 12px 28px rgba(0,0,0,0.16);
  }}

  /* Aspect ratio tuning */
  .slide.ratio-1x1 .slide-safe,
  .slide.ratio-16x9 .slide-safe {{
    padding: 56px 64px 54px;
  }}
  .slide.ratio-16x9 .hero-big-figure {{ font-size: 92px; }}
  .slide.ratio-16x9 .hero-h1 {{ font-size: 60px; }}
  .slide.ratio-16x9 .slide-h2 {{ font-size: 48px; }}
  .slide.ratio-16x9 .giant-stat-num {{ font-size: 108px; }}
  .slide.ratio-16x9 .hero-visual-stage {{ max-height: 240px; min-height: 160px; }}
  .slide.ratio-16x9 .inline-visual {{ max-height: 200px; }}
  .slide.ratio-1x1 .hero-big-figure {{ font-size: 104px; }}
  .slide.ratio-1x1 .hero-h1 {{ font-size: 68px; }}
  .slide.ratio-1x1 .hero-visual-stage {{ max-height: 300px; min-height: 190px; }}

  /* Print mode for LinkedIn PDF */
  @media print {{
    @page {{ size: {width}px {height}px; margin: 0; }}
    body {{ margin: 0; padding: 0; background: none; }}
    .board-header, .board-toolbar, .cap {{ display: none !important; }}
    .board {{ display: block; gap: 0; }}
    .board-fig {{ margin: 0; page-break-after: always; break-after: page; }}
    .board-fig:last-child {{ page-break-after: auto; break-after: auto; }}
    .cell {{
      width: {width}px !important;
      height: {height}px !important;
      border-radius: 0 !important;
      box-shadow: none !important;
    }}
    .cell .slide {{ transform: none !important; }}
  }}
</style>
</head>
<body>
  <div class="board-header">
    <div>
      <h1>{title}</h1>
      <p>{total} slides · {width}×{height} · Theme: {html_lib.escape(theme_key)}</p>
    </div>
    <div class="board-toolbar">
      <button type="button" class="print-pdf-btn" onclick="window.print()">Export LinkedIn PDF (Print)</button>
    </div>
  </div>
  <div class="board">
    {"".join(slide_figs)}
  </div>
</body>
</html>
"""
    return html_doc, width, height


def launch_browser(p: Any) -> Any:
    attempts: list[dict[str, Any]] = [
        {"headless": True},
        {"headless": True, "channel": "chrome"},
        {"headless": True, "channel": "msedge"},
    ]
    for exe in (
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        "/usr/bin/google-chrome",
        "/usr/bin/chromium",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    ):
        if Path(exe).exists():
            attempts.append({"headless": True, "executable_path": exe})
    last_err: Exception | None = None
    for kw in attempts:
        try:
            return p.chromium.launch(**kw)
        except Exception as err:
            last_err = err
    raise RuntimeError(f"Could not launch Chromium/Chrome/Edge: {last_err}")


JS_SLIDE_QA = r"""
() => {
  const parseRGBA = (str) => {
    if (!str || str === 'transparent') return [0, 0, 0, 0];
    const m = str.match(/rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)(?:\s*,\s*([\d.]+))?\s*\)/i);
    if (!m) return null;
    return [parseFloat(m[1]), parseFloat(m[2]), parseFloat(m[3]), m[4] !== undefined ? parseFloat(m[4]) : 1];
  };
  const blend = (top, bottom) => {
    const a = top[3];
    return [top[0]*a + bottom[0]*(1-a), top[1]*a + bottom[1]*(1-a), top[2]*a + bottom[2]*(1-a), 1];
  };
  const getBg = (el, stopAt) => {
    const chain = [];
    let cur = el;
    while (cur && cur.nodeType === 1) {
      const rgba = parseRGBA(window.getComputedStyle(cur).backgroundColor);
      if (rgba && rgba[3] > 0) chain.push(rgba);
      if (cur === stopAt) break;
      cur = cur.parentElement;
    }
    let acc = [255, 255, 255, 1];
    for (let i = chain.length - 1; i >= 0; i--) acc = blend(chain[i], acc);
    return [Math.round(acc[0]), Math.round(acc[1]), Math.round(acc[2])];
  };
  const rectsOverlap = (a, b, tol = 4) => {
    return !(a.right - tol <= b.left || b.right - tol <= a.left || a.bottom - tol <= b.top || b.bottom - tol <= a.top);
  };

  const slides = [...document.querySelectorAll('.slide')];
  return slides.map((slide, idx) => {
    const sRect = slide.getBoundingClientRect();
    const scaleX = sRect.width / (slide.offsetWidth || 1080);
    const scaleY = sRect.height / (slide.offsetHeight || 1350);
    const name = slide.dataset.name || `slide-${idx + 1}`;
    const wordCount = (slide.innerText || '').trim().split(/\s+/).filter(Boolean).length;

    const marginViolations = [];
    const contrastSamples = [];
    const overlapViolations = [];
    const seen = new Set();

    for (const el of slide.querySelectorAll('*')) {
      const tag = el.tagName.toLowerCase();
      if (['svg', 'path', 'rect', 'circle', 'line', 'polygon', 'polyline', 'g', 'style', 'script'].includes(tag)) continue;
      let dText = '';
      for (const n of el.childNodes) if (n.nodeType === 3) dText += n.textContent;
      dText = dText.replace(/\s+/g, ' ').trim();
      if (!dText) continue;

      const r = el.getBoundingClientRect();
      if (r.width === 0 || r.height === 0) continue;

      const leftPx = (r.left - sRect.left) / scaleX;
      const topPx = (r.top - sRect.top) / scaleY;
      const rightPx = (sRect.right - r.right) / scaleX;
      const bottomPx = (sRect.bottom - r.bottom) / scaleY;
      if (leftPx < 54 || rightPx < 54 || topPx < 50 || bottomPx < 48) {
        marginViolations.push({
          text: dText.slice(0, 40),
          edges: { left: Math.round(leftPx), right: Math.round(rightPx), top: Math.round(topPx), bottom: Math.round(bottomPx) }
        });
      }

      const cs = window.getComputedStyle(el);
      const fg = parseRGBA(cs.color);
      if (fg && fg[3] > 0.2) {
        const bg = getBg(el, slide);
        const fgRgb = fg[3] < 1 ? blend(fg, [...bg, 1]).slice(0, 3).map(Math.round) : [Math.round(fg[0]), Math.round(fg[1]), Math.round(fg[2])];
        const fs = parseFloat(cs.fontSize) || 24;
        const fw = parseInt(cs.fontWeight, 10) || 400;
        const key = `${fgRgb.join(',')}|${bg.join(',')}|${fs >= 100 ? 'D' : 'N'}`;
        if (!seen.has(key)) {
          seen.add(key);
          contrastSamples.push({ text: dText.slice(0, 45), fg: fgRgb, bg, fontSize: Math.round(fs), fontWeight: fw, isDisplay: fs >= 100 });
        }
      }
    }

    const zones = [];
    for (const sel of ['.slide-top', '.slide-main', '.slide-footer', '.corner-visual']) {
      const node = slide.querySelector(sel);
      if (node) {
        const nr = node.getBoundingClientRect();
        if (nr.width > 0 && nr.height > 0) {
          zones.push({ sel, rect: nr });
        }
      }
    }
    for (let i = 0; i < zones.length; i++) {
      for (let j = i + 1; j < zones.length; j++) {
        if (zones[i].sel === '.corner-visual' || zones[j].sel === '.corner-visual') continue;
        if (rectsOverlap(zones[i].rect, zones[j].rect, 4)) {
          overlapViolations.push({ a: zones[i].sel, b: zones[j].sel });
        }
      }
    }
    const corner = slide.querySelector('.corner-visual');
    const arch = slide.querySelector('.arch');
    if (corner && arch) {
      const cRect = corner.getBoundingClientRect();
      for (const child of arch.children) {
        if (rectsOverlap(cRect, child.getBoundingClientRect(), 4)) {
          overlapViolations.push({ a: '.corner-visual', b: child.className || child.tagName });
        }
      }
    }

    const overflowY = slide.scrollHeight > slide.clientHeight + 4;
    return {
      index: idx + 1,
      name,
      width: slide.offsetWidth,
      height: slide.offsetHeight,
      wordCount,
      overflowY,
      marginViolations,
      overlapViolations,
      contrastSamples,
    };
  });
}
"""


def build_contact_sheet(png_paths: list[Path], out_jpg: Path, max_sheet_w: int = 1200) -> Path:
    if not png_paths:
        return out_jpg
    n = len(png_paths)
    cols = 4 if n >= 7 else (3 if n >= 3 else n)
    rows = math.ceil(n / cols)
    pad = 18
    cell_w = (max_sheet_w - pad * (cols + 1)) // cols
    with Image.open(png_paths[0]) as first:
        aspect = first.height / first.width
    cell_h = int(round(cell_w * aspect))
    label_h = 26
    sheet_w = cols * cell_w + (cols + 1) * pad
    sheet_h = rows * (cell_h + label_h) + (rows + 1) * pad

    sheet = Image.new("RGB", (sheet_w, sheet_h), (17, 20, 27))
    draw = ImageDraw.Draw(sheet)

    for idx, p in enumerate(png_paths):
        r, c = divmod(idx, cols)
        x = pad + c * (cell_w + pad)
        y = pad + r * (cell_h + label_h + pad)
        with Image.open(p) as im:
            thumb = im.convert("RGB").resize((cell_w, cell_h), Image.Resampling.LANCZOS)
            sheet.paste(thumb, (x, y))
        draw.text((x + 4, y + cell_h + 5), p.name[:32], fill=(203, 213, 225))

    sheet.save(out_jpg, format="JPEG", quality=86, optimize=True)
    return out_jpg


def export_x_pack(png_paths: list[Path], out_dir: Path, spec: dict[str, Any] | None) -> Path:
    x_dir = out_dir / "x-pack"
    x_dir.mkdir(parents=True, exist_ok=True)
    selected = png_paths[:4]
    for i, src in enumerate(selected, start=1):
        shutil.copy2(src, x_dir / f"x-{i:02d}-{src.name[3:]}")

    pub = (spec or {}).get("publishing", {})
    lines = ["X / SOCIAL PUBLISHING KIT", "=" * 32, ""]
    if pub.get("x_thread"):
        lines.append("X THREAD:")
        for idx, tw in enumerate(pub["x_thread"], start=1):
            lines.append(f"[{idx}] {tw}")
        lines.append("")
    if pub.get("linkedin_caption"):
        lines.extend(["LINKEDIN POST:", pub["linkedin_caption"], ""])
    if pub.get("instagram_caption"):
        lines.extend(["INSTAGRAM CAPTION:", pub["instagram_caption"], ""])
    if len(lines) == 3:
        lines.append("Attach x-01..x-04 PNGs to Tweet 1 and link your PDF/resource in the reply.")

    (x_dir / "publishing-kit.txt").write_text("\n".join(lines), encoding="utf-8")
    return x_dir


def render_deck(
    html_content: str,
    width: int,
    height: int,
    out_dir: Path,
    pdf_filename: str,
    spec: dict[str, Any] | None = None,
    do_x_pack: bool = False,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    preview_html = out_dir / "preview_board.html"
    preview_html.write_text(html_content, encoding="utf-8")

    png_paths: list[Path] = []
    qa_slides: list[dict[str, Any]] = []

    with sync_playwright() as p:
        browser = launch_browser(p)
        try:
            ctx = browser.new_context(
                viewport={"width": max(1440, width + 100), "height": max(1440, height + 100)},
                device_scale_factor=1,
            )
            page = ctx.new_page()
            page.goto(preview_html.resolve().as_uri(), wait_until="load", timeout=30000)
            page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
            page.wait_for_timeout(600)

            raw_qa = page.evaluate(JS_SLIDE_QA)

            page.evaluate(
                """() => {
                  document.documentElement.style.setProperty('--scale', '1');
                  document.querySelectorAll('.cell .slide').forEach(s => { s.style.transform = 'none'; });
                  document.querySelectorAll('.cell').forEach(c => {
                    const s = c.querySelector('.slide');
                    if (s) { c.style.width = s.offsetWidth + 'px'; c.style.height = s.offsetHeight + 'px'; }
                  });
                }"""
            )
            page.wait_for_timeout(300)

            slide_locators = page.locator(".slide")
            count = slide_locators.count()
            for i in range(count):
                loc = slide_locators.nth(i)
                s_name = loc.get_attribute("data-name") or f"slide-{i + 1}"
                fname = f"{i + 1:02d}-{slugify_slide_name(s_name, 'slide')}.png"
                out_png = out_dir / fname
                loc.screenshot(path=str(out_png), type="png")
                png_paths.append(out_png)

            pdf_path = out_dir / (pdf_filename if pdf_filename.endswith(".pdf") else f"{pdf_filename}.pdf")
            page.emulate_media(media="print")
            page.pdf(
                path=str(pdf_path),
                width=f"{width}px",
                height=f"{height}px",
                print_background=True,
                margin={"top": "0px", "right": "0px", "bottom": "0px", "left": "0px"},
            )
            ctx.close()
        finally:
            browser.close()

    pdf_pages: int | None = None
    if PdfReader is not None and pdf_path.exists():
        pdf_pages = len(PdfReader(str(pdf_path)).pages)

    total_contrast_fails = 0
    total_margin_fails = 0
    total_overflow_fails = 0
    total_overlap_fails = 0
    word_warnings: list[int] = []

    for sl in raw_qa:
        c_fails = []
        for sample in sl["contrastSamples"]:
            cr = contrast_ratio(tuple(sample["fg"]), tuple(sample["bg"]))
            req = 3.0 if sample["isDisplay"] else 4.5
            if cr < req:
                c_fails.append(
                    {
                        "text": sample["text"],
                        "fg": rgb_to_hex(tuple(sample["fg"])),
                        "bg": rgb_to_hex(tuple(sample["bg"])),
                        "ratio": cr,
                        "required": req,
                    }
                )
        total_contrast_fails += len(c_fails)
        total_margin_fails += len(sl["marginViolations"])
        total_overlap_fails += len(sl["overlapViolations"])
        if sl["overflowY"]:
            total_overflow_fails += 1
        if sl["wordCount"] > 45:
            word_warnings.append(sl["index"])

        qa_slides.append(
            {
                "index": sl["index"],
                "name": sl["name"],
                "size": f"{sl['width']}x{sl['height']}",
                "wordCount": sl["wordCount"],
                "overflowY": sl["overflowY"],
                "marginViolations": sl["marginViolations"],
                "overlapViolations": sl["overlapViolations"],
                "contrastFails": c_fails,
                "pass": (
                    len(c_fails) == 0
                    and len(sl["marginViolations"]) == 0
                    and len(sl["overlapViolations"]) == 0
                    and not sl["overflowY"]
                ),
            }
        )

    contact_sheet = build_contact_sheet(png_paths, out_dir / "contact-sheet.jpg")
    x_pack_dir = export_x_pack(png_paths, out_dir, spec) if do_x_pack else None

    pdf_page_mismatch = pdf_pages is not None and pdf_pages != len(png_paths)
    all_pass = (
        total_contrast_fails == 0
        and total_margin_fails == 0
        and total_overflow_fails == 0
        and total_overlap_fails == 0
        and not pdf_page_mismatch
    )

    qa_report = {
        "slides_count": len(png_paths),
        "pdf_pages": pdf_pages,
        "dimensions": f"{width}x{height}",
        "total_contrast_fails": total_contrast_fails,
        "total_margin_fails": total_margin_fails,
        "total_overflow_fails": total_overflow_fails,
        "total_overlap_fails": total_overlap_fails,
        "word_count_warnings": word_warnings,
        "all_pass": all_pass,
        "pngs": [str(p) for p in png_paths],
        "linkedin_pdf": str(pdf_path),
        "preview_board": str(preview_html),
        "contact_sheet": str(contact_sheet),
        "x_pack": str(x_pack_dir) if x_pack_dir else None,
        "slides": qa_slides,
    }
    (out_dir / "qa_report.json").write_text(json.dumps(qa_report, ensure_ascii=False, indent=2), encoding="utf-8")
    return qa_report


def print_themes(themes: dict[str, Any]) -> None:
    print("Available WCAG-Verified Themes:")
    for key, t in themes.items():
        print(f"\n- {key}: {t.get('description', '')}")
        for p in t.get("palette_cycle", []):
            bg = hex_to_rgb(p["bg"])
            ink_cr = contrast_ratio(hex_to_rgb(p["ink"]), bg)
            muted_cr = contrast_ratio(hex_to_rgb(p["muted"]), bg)
            card_cr = contrast_ratio(hex_to_rgb(p["card_ink"]), hex_to_rgb(p["card_bg"]))
            print(
                f"    * {p['name']}: bg={p['bg']} ink={p['ink']} ({ink_cr}:1) "
                f"muted={p['muted']} ({muted_cr}:1) card={p['card_bg']}/{p['card_ink']} ({card_cr}:1)"
            )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Viral Carousel Director — Playwright PNG + LinkedIn PDF Renderer & WCAG QA."
    )
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument("--spec", help="Path to carousel JSON specification")
    mode_group.add_argument("--html", help="Path to custom HTML file containing .slide elements")
    mode_group.add_argument("--list-themes", action="store_true", help="List bundled themes and WCAG contrast ratios")
    mode_group.add_argument("--init-brand", help="Write a starter brand-profile.json file to this path")

    parser.add_argument("--brand", default=None, help="Path to brand-profile.json to apply handle, logo, theme, and colors")
    parser.add_argument("--out-dir", help="Output directory for PNGs, PDF, contact sheet, and QA JSON")
    parser.add_argument("--pdf-name", default=None, help="Output LinkedIn PDF filename")
    parser.add_argument("--width", type=int, default=1080, help="Slide width for --html mode (default: 1080)")
    parser.add_argument("--height", type=int, default=1350, help="Slide height for --html mode (default: 1350)")
    parser.add_argument("--validate-only", action="store_true", help="Validate spec & theme math without rendering")
    parser.add_argument("--export-x-pack", action="store_true", help="Export top 4 slides + publishing-kit.txt to x-pack/")
    parser.add_argument("--strict", action="store_true", help="Exit with code 1 if any QA gate fails")
    args = parser.parse_args()

    themes = load_themes()

    if args.list_themes:
        print_themes(themes)
        return

    if args.init_brand:
        created = init_brand_profile(Path(args.init_brand).resolve())
        print(f"BRAND PROFILE CREATED -> {created}")
        return

    if not args.spec and not args.html:
        parser.error("Provide --spec, --html, --list-themes, or --init-brand.")

    spec_obj: dict[str, Any] | None = None
    if args.spec:
        spec_path = Path(args.spec).resolve()
        spec_obj = json.loads(spec_path.read_text(encoding="utf-8"))
        if args.brand:
            brand_path = Path(args.brand).resolve()
            brand_obj = json.loads(brand_path.read_text(encoding="utf-8"))
            spec_obj = apply_brand_profile(spec_obj, brand_obj, brand_path.parent)
        spec_errors = validate_spec(spec_obj, themes)
        if spec_errors:
            print("SPEC VALIDATION FAILED:", file=sys.stderr)
            for err in spec_errors:
                print(f"  - {err}", file=sys.stderr)
            sys.exit(1)
        if args.validate_only:
            print(f"SPEC VALID: {spec_path.name} ({len(spec_obj['slides'])} slides, ratio={spec_obj.get('ratio', '4:5')})")
            return
        if not args.out_dir:
            parser.error("--out-dir is required unless using --validate-only.")
        html_doc, w, h = build_deck_html(spec_obj, themes, spec_path.parent)
        pdf_name = args.pdf_name or spec_obj.get("pdf_filename") or "carousel-linkedin.pdf"
    else:
        if args.validate_only:
            print("--validate-only applies to --spec JSON files.")
            return
        if not args.out_dir:
            parser.error("--out-dir is required for --html mode.")
        html_path = Path(args.html).resolve()
        html_doc = html_path.read_text(encoding="utf-8")
        w, h = args.width, args.height
        pdf_name = args.pdf_name or "carousel-linkedin.pdf"

    out_dir = Path(args.out_dir).resolve()
    report = render_deck(html_doc, w, h, out_dir, pdf_name, spec=spec_obj, do_x_pack=args.export_x_pack)

    print(f"CAROUSEL RENDER COMPLETE -> {out_dir}")
    print(f"  Slides PNGs   : {report['slides_count']} ({report['dimensions']})")
    print(f"  LinkedIn PDF  : {report['linkedin_pdf']} (pages={report['pdf_pages']})")
    print(f"  Contact Sheet : {report['contact_sheet']}")
    if report["x_pack"]:
        print(f"  X Pack        : {report['x_pack']}")
    print(
        f"  QA Verdict    : {'PASS' if report['all_pass'] else 'NEEDS FIX'} "
        f"(contrast={report['total_contrast_fails']}, margins={report['total_margin_fails']}, "
        f"overflow={report['total_overflow_fails']}, overlap={report['total_overlap_fails']})"
    )

    if args.strict and not report["all_pass"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
