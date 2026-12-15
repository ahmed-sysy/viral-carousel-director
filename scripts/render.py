"""Viral Carousel Director — Deterministic Playwright PNG + LinkedIn PDF Renderer & WCAG QA Engine.

Supports two input modes:
  1) --spec <carousel.json> : Builds a crisp 8-archetype multi-slide deck using verified themes,
     Arabic RTL / English LTR typography, inline SVGs, or local/URL images.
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
        return f'<img class="slide-img fit-{fit}" src="{img_src}" alt="">'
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

    logo_path = theme.get("logo_dark_ground") if is_dark_hex(pal["bg"]) else theme.get("logo_light_ground")
    logo_uri = file_to_data_uri(spec.get("logo", logo_path or ""), base_dir)
    logo_html = f'<img class="footer-logo" src="{logo_uri}" alt="">' if logo_uri else ""

    headline = format_bidi_text(slide.get("headline", ""), is_rtl)
    subhead = format_bidi_text(slide.get("subhead", ""), is_rtl) if slide.get("subhead") else ""
    body = format_bidi_text(slide.get("body", ""), is_rtl) if slide.get("body") else ""
    kicker = format_bidi_text(slide.get("kicker", ""), is_rtl) if slide.get("kicker") else ""
    visual_html = render_visual_block(slide, base_dir)
    img_mode = slide.get("image_mode", "box")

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

    content_html = ""

    if stype == "hero_hook":
        big_num = format_bidi_text(slide.get("big_figure", ""), is_rtl) if slide.get("big_figure") else ""
        num_html = f'<div class="hero-big-figure">{big_num}</div>' if big_num else ""
        vis_box = f'<div class="hero-visual-stage mode-{img_mode}">{visual_html}</div>' if visual_html else ""
        content_html = f"""
          <div class="arch arch-hero">
            <div class="hero-copy-block">
              {f'<div class="kicker-tag">{kicker}</div>' if kicker else ''}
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
            {f'<h2 class="slide-h2">{headline}</h2>' if slide.get("quote") and slide.get("headline") else ''}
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
            rows_list.append(
                f'<div class="math-row"><span class="math-op" dir="ltr">{html_lib.escape(str(r.get("op", "+")))}</span>'
                f'<span class="math-label">{format_bidi_text(r.get("text", ""), is_rtl)}</span>'
                f'{val_html}</div>'
            )
        rows_html = "".join(rows_list)
        content_html = f"""
          <div class="arch arch-math">
            <h2 class="slide-h2">{headline}</h2>
            <div class="math-card">
              {rows_html}
              {f'<div class="math-total">{result_row}</div>' if result_row else ''}
            </div>
            {f'<p class="slide-takeaway">{body or subhead}</p>' if (body or subhead) else ''}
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
            <h2 class="slide-h2">{headline}</h2>
            {f'<p class="slide-sub">{subhead}</p>' if subhead else ''}
            <div class="chk-card">{"".join(items_html)}</div>
            {f'<p class="slide-takeaway">{body}</p>' if body else ''}
          </div>
        """

    elif stype == "before_after":
        b_title = format_bidi_text(slide.get("before_label", "قبل" if is_rtl else "Before"), is_rtl)
        a_title = format_bidi_text(slide.get("after_label", "بعد" if is_rtl else "After"), is_rtl)
        b_text = format_bidi_text(slide.get("before_text", ""), is_rtl)
        a_text = format_bidi_text(slide.get("after_text", ""), is_rtl)
        content_html = f"""
          <div class="arch arch-ba">
            <h2 class="slide-h2">{headline}</h2>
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
          </div>
        """

    elif stype == "giant_stat":
        stat = format_bidi_text(slide.get("stat", ""), is_rtl)
        stat_label = format_bidi_text(slide.get("stat_label", ""), is_rtl) if slide.get("stat_label") else ""
        content_html = f"""
          <div class="arch arch-stat">
            {f'<div class="kicker-tag">{kicker}</div>' if kicker else ''}
            <div class="giant-stat-num">{stat}</div>
            {f'<div class="giant-stat-label">{stat_label}</div>' if stat_label else ''}
            <h2 class="slide-h2">{headline}</h2>
            {f'<p class="slide-body">{body or subhead}</p>' if (body or subhead) else ''}
            {f'<div class="inline-visual">{visual_html}</div>' if visual_html else ''}
          </div>
        """

    elif stype == "myth_vs_reality":
        myth = format_bidi_text(slide.get("myth", ""), is_rtl)
        content_html = f"""
          <div class="arch arch-myth">
            <div class="myth-pill">✕ <span class="myth-strike">{myth}</span></div>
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
            {f'<div class="kicker-tag">{kicker}</div>' if kicker else ''}
            <h2 class="cta-h2">{headline}</h2>
            {f'<p class="cta-body">{body or subhead}</p>' if (body or subhead) else ''}
            <div class="cta-pill-box">{cta_btn}</div>
            {f'<div class="inline-visual cta-visual">{visual_html}</div>' if visual_html else ''}
          </div>
        """

    else:
        content_html = f"""
          <div class="arch arch-point">
            <h2 class="slide-h2">{headline}</h2>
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
  .board-header {{ margin-bottom: 24px; }}
  .board-header h1 {{ margin: 0 0 6px; font-family: var(--font-display); font-size: 24px; }}
  .board-header p {{ margin: 0; color: #94A3B8; font-size: 14px; }}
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
  .slide.style-obsidian-grid {{
    background-image:
      linear-gradient(rgba(255,255,255,0.035) 1px, transparent 1px),
      linear-gradient(90deg, rgba(255,255,255,0.035) 1px, transparent 1px);
    background-size: 48px 48px;
  }}
  .slide.style-neo-editorial {{
    background-image: radial-gradient(rgba(15,23,42,0.07) 1.2px, transparent 1.2px);
    background-size: 28px 28px;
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
    padding-top: 18px;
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
    padding: 20px 0;
    min-height: 0;
  }}
  .arch {{
    display: flex;
    flex-direction: column;
    gap: 26px;
    height: 100%;
    justify-content: center;
  }}

  /* Typography */
  .kicker-tag {{
    display: inline-block;
    align-self: flex-start;
    padding: 10px 22px;
    background: var(--s-card-bg);
    color: var(--s-card-ink);
    border: 3px solid var(--s-border);
    font-family: var(--font-display);
    font-weight: 800;
    font-size: 26px;
    box-shadow: 5px 5px 0 var(--s-border);
  }}
  .hero-big-figure {{
    font-family: var(--font-display);
    font-weight: 900;
    font-size: 132px;
    line-height: 1.1;
    color: var(--s-ink);
    font-variant-numeric: tabular-nums;
  }}
  .hero-h1 {{
    margin: 0;
    font-family: var(--font-display);
    font-weight: 900;
    font-size: 82px;
    line-height: 1.14;
    color: var(--s-ink);
    text-wrap: balance;
  }}
  .hero-sub {{
    margin: 0;
    font-size: 36px;
    line-height: 1.45;
    font-weight: 600;
    color: var(--s-muted);
    max-width: 94%;
  }}
  .slide-h2 {{
    margin: 0;
    font-family: var(--font-display);
    font-weight: 900;
    font-size: 64px;
    line-height: 1.18;
    color: var(--s-ink);
    text-wrap: balance;
  }}
  .slide-sub {{
    margin: 0;
    font-size: 34px;
    line-height: 1.45;
    font-weight: 600;
    color: var(--s-muted);
  }}
  .slide-body, .slide-takeaway {{
    margin: 0;
    font-size: 35px;
    line-height: 1.48;
    font-weight: 600;
    color: var(--s-ink);
  }}

  /* Hero Stage */
  .arch-hero {{ justify-content: space-between; }}
  .hero-copy-block {{ display: flex; flex-direction: column; gap: 18px; }}
  .hero-visual-stage {{
    flex: 1;
    min-height: 260px;
    max-height: 480px;
    display: flex;
    align-items: center;
    justify-content: center;
    overflow: hidden;
  }}
  .hero-visual-stage .svg-wrap, .inline-visual .svg-wrap {{
    width: 100%;
    height: 100%;
    display: flex;
    align-items: center;
    justify-content: center;
  }}
  .hero-visual-stage .svg-wrap svg, .inline-visual .svg-wrap svg {{
    width: 100%;
    height: 100%;
    max-height: 440px;
    display: block;
  }}
  .slide-img.fit-contain {{ max-width: 100%; max-height: 100%; object-fit: contain; display: block; }}
  .slide-img.fit-cover {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
  .inline-visual {{
    max-height: 340px;
    display: flex;
    justify-content: center;
    align-items: center;
    overflow: hidden;
    border: 4px solid var(--s-border);
    box-shadow: 8px 8px 0 var(--s-border);
    background: var(--s-card-bg);
  }}
  .inline-visual:has(.svg-wrap) {{
    border: 0;
    box-shadow: none;
    background: transparent;
  }}

  /* Split Visual Layouts */
  .split-layout {{
    display: flex;
    flex-direction: row;
    align-items: center;
    gap: 36px;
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
    flex: 0 0 43%;
    height: 100%;
    max-height: 920px;
    display: flex;
    align-items: center;
    justify-content: center;
    overflow: hidden;
  }}
  .split-media .slide-img {{
    width: 100%;
    height: 100%;
    object-fit: cover;
    object-position: center top;
    display: block;
    border: 4px solid var(--s-border);
    box-shadow: 8px 8px 0 var(--s-border);
  }}
  .split-media .slide-img.fit-contain {{
    object-fit: contain;
    object-position: center center;
    border: 0;
    box-shadow: none;
  }}
  .split-copy .slide-h2 {{ font-size: 54px; line-height: 1.15; }}
  .split-copy .ba-box {{ padding: 24px 28px; }}
  .split-copy .ba-content {{ font-size: 30px; line-height: 1.38; }}
  .split-copy .slide-takeaway, .split-copy .slide-body {{ font-size: 30px; line-height: 1.44; }}
  .split-copy .chk-card {{ padding: 26px 28px; gap: 18px; }}
  .split-copy .chk-row {{ font-size: 30px; }}
  .split-copy .quote-bubble-card {{ padding: 32px 34px; }}
  .split-copy .quote-text {{ font-size: 38px; }}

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
    border: 4px solid var(--s-border);
    padding: 44px 48px;
    box-shadow: 10px 10px 0 var(--s-border);
    position: relative;
  }}
  .quote-text {{
    font-family: var(--font-display);
    font-weight: 800;
    font-size: 48px;
    line-height: 1.32;
  }}
  .quote-speaker {{
    margin-top: 22px;
    font-size: 28px;
    font-weight: 700;
    opacity: 0.9;
  }}

  /* Worked Formula */
  .math-card {{
    background: var(--s-card-bg);
    color: var(--s-card-ink);
    border: 4px solid var(--s-border);
    padding: 36px 42px;
    box-shadow: 10px 10px 0 var(--s-border);
    display: flex;
    flex-direction: column;
    gap: 18px;
  }}
  .math-row {{
    display: flex;
    align-items: baseline;
    gap: 18px;
    font-size: 35px;
    font-weight: 700;
    line-height: 1.35;
  }}
  .math-op {{
    font-family: var(--font-mono);
    font-weight: 800;
    font-size: 36px;
    min-width: 34px;
    color: var(--s-accent);
  }}
  .math-label {{ flex: 1; }}
  .math-val {{ font-family: var(--font-mono); font-weight: 700; font-size: 33px; font-variant-numeric: tabular-nums; }}
  .math-total {{
    margin-top: 10px;
    padding-top: 20px;
    border-top: 4px solid var(--s-border);
    font-family: var(--font-display);
    font-weight: 900;
    font-size: 44px;
    line-height: 1.25;
  }}

  /* Checklist */
  .chk-card {{
    background: var(--s-card-bg);
    color: var(--s-card-ink);
    border: 4px solid var(--s-border);
    padding: 34px 40px;
    box-shadow: 10px 10px 0 var(--s-border);
    display: flex;
    flex-direction: column;
    gap: 22px;
  }}
  .chk-row {{
    display: flex;
    align-items: flex-start;
    gap: 20px;
    font-size: 35px;
    font-weight: 700;
    line-height: 1.38;
  }}
  .chk-svg {{ width: 38px; height: 38px; flex-shrink: 0; margin-top: 6px; }}
  .chk-ok {{ color: var(--chk-ok, #15803D); }}
  .chk-no {{ color: var(--chk-no, #B91C1C); }}

  /* Before / After */
  .ba-stack {{ display: flex; flex-direction: column; gap: 24px; }}
  .ba-box {{
    background: var(--s-card-bg);
    color: var(--s-card-ink);
    border: 4px solid var(--s-border);
    padding: 32px 38px;
    box-shadow: 8px 8px 0 var(--s-border);
  }}
  .ba-badge {{
    display: inline-block;
    padding: 8px 20px;
    font-family: var(--font-display);
    font-weight: 900;
    font-size: 26px;
    margin-bottom: 14px;
  }}
  .ba-badge-no {{ background: #B91C1C; color: #FFFFFF; }}
  .ba-badge-ok {{ background: #15803D; color: #FFFFFF; }}
  .ba-content {{ font-size: 35px; font-weight: 700; line-height: 1.42; }}

  /* Giant Stat */
  .giant-stat-num {{
    font-family: var(--font-display);
    font-weight: 900;
    font-size: 156px;
    line-height: 1.08;
    color: var(--s-ink);
    font-variant-numeric: tabular-nums;
  }}
  .giant-stat-label {{
    font-family: var(--font-display);
    font-weight: 800;
    font-size: 38px;
    color: var(--s-muted);
    margin-top: -8px;
  }}

  /* Myth vs Reality */
  .myth-pill {{
    display: inline-block;
    align-self: flex-start;
    background: #991B1B;
    color: #FFFFFF;
    padding: 14px 28px;
    font-family: var(--font-display);
    font-weight: 800;
    font-size: 30px;
    border: 3px solid #0F172A;
  }}
  .myth-strike {{ text-decoration: line-through; }}
  .reality-card {{
    background: var(--s-card-bg);
    color: var(--s-card-ink);
    border: 4px solid var(--s-border);
    padding: 38px 42px;
    box-shadow: 10px 10px 0 var(--s-border);
  }}
  .reality-body {{ margin: 0; font-size: 37px; font-weight: 700; line-height: 1.48; }}

  /* CTA Close */
  .arch-cta {{ justify-content: center; gap: 32px; }}
  .cta-h2 {{
    margin: 0;
    font-family: var(--font-display);
    font-weight: 900;
    font-size: 78px;
    line-height: 1.15;
  }}
  .cta-body {{
    margin: 0;
    font-size: 36px;
    font-weight: 600;
    line-height: 1.48;
    color: var(--s-muted);
  }}
  .cta-pill-box {{
    display: inline-block;
    align-self: flex-start;
    background: var(--s-card-bg);
    color: var(--s-card-ink);
    border: 4px solid var(--s-border);
    padding: 24px 44px;
    font-family: var(--font-display);
    font-weight: 900;
    font-size: 40px;
    box-shadow: 10px 10px 0 var(--s-border);
  }}

  /* Aspect ratio tuning for compact heights */
  .slide.ratio-1x1 .slide-safe,
  .slide.ratio-16x9 .slide-safe {{
    padding: 56px 64px 54px;
  }}
  .slide.ratio-16x9 .hero-big-figure {{ font-size: 96px; }}
  .slide.ratio-16x9 .hero-h1 {{ font-size: 64px; }}
  .slide.ratio-16x9 .slide-h2 {{ font-size: 52px; }}
  .slide.ratio-16x9 .giant-stat-num {{ font-size: 112px; }}
  .slide.ratio-16x9 .hero-visual-stage {{ max-height: 260px; min-height: 180px; }}
  .slide.ratio-16x9 .inline-visual {{ max-height: 220px; }}
  .slide.ratio-1x1 .hero-big-figure {{ font-size: 108px; }}
  .slide.ratio-1x1 .hero-h1 {{ font-size: 70px; }}
  .slide.ratio-1x1 .hero-visual-stage {{ max-height: 320px; min-height: 200px; }}

  /* Print mode for LinkedIn PDF */
  @media print {{
    @page {{ size: {width}px {height}px; margin: 0; }}
    body {{ margin: 0; padding: 0; background: none; }}
    .board-header, .cap {{ display: none !important; }}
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
    <h1>{title}</h1>
    <p>{total} slides · {width}×{height} · Theme: {html_lib.escape(theme_key)}</p>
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
      if (['svg', 'path', 'rect', 'circle', 'line', 'polygon', 'g', 'style', 'script'].includes(tag)) continue;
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

    // Bounding-box overlap checks across key structural zones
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
        // .corner-visual intentionally sits inside reserved padding of .slide-main unless overlapping .arch children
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

    if not args.spec and not args.html:
        parser.error("Provide --spec, --html, or --list-themes.")

    spec_obj: dict[str, Any] | None = None
    if args.spec:
        spec_path = Path(args.spec).resolve()
        spec_obj = json.loads(spec_path.read_text(encoding="utf-8"))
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
