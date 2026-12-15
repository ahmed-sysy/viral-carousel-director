---
name: viral-carousel-director
description: Design, validate, and render multi-slide social carousels (5-10 slides) into pixel-exact PNGs (4:5 1080x1350, 1:1 1080x1080, 16:9, 9:16), a native swipeable LinkedIn PDF, an X 4-image pack, and a single-glance QC contact sheet using Playwright + Chromium. Supports native English LTR and Arabic RTL typography with automatic BiDi isolation and strict mathematical WCAG 2.2 AA contrast, safe-margin, overflow, and overlap verification.
---

# Viral Carousel Director (Open-Source Agent Skill)

Turn any topic, article, repository, or technical brief into a crisp **5–10 slide carousel** exported simultaneously as:
- Ordered **PNG slides** (`01-*.png` .. `NN-*.png`) for Instagram, Facebook, and X.
- A native multi-page **LinkedIn Document PDF** (`<name>-linkedin.pdf`) with zero trailing blank pages.
- An optional **X Multi-Image Pack** (`x-pack/` with up to 4 slides + `publishing-kit.txt`).
- A compressed **`contact-sheet.jpg`** (`<= 1200px` wide) for 1-call visual review.
- A **`qa_report.json`** verifying computed WCAG 2.2 AA contrast (`>= 4.5:1` / `>= 3.0:1`), safe margins (`>= 54px` horizontal / `>= 48px` vertical), zero vertical overflow, and zero element overlaps.

---

## Core Design Principles

1. **Slide 1 Must Arrest the Scroll (`hero_hook`):** Never output a generic centered title card. Lead with a concrete number, bold contrast, visual metaphor, or sharp contrarian tension.
2. **Never Repeat Archetypes Back-to-Back:** Rotate across the 8 archetypes documented in `references/archetypes.md` (`hero_hook`, `giant_stat`, `myth_vs_reality`, `worked_formula`, `checklist`, `before_after`, `quote_card`, `cta_close`).
3. **Big Type, Few Words (`<= 30–40 words/slide`):** One clear idea per slide. Keep slides breathable with `>= 60px` safe margins so platform UI overlays never clip copy.
4. **Native RTL & BiDi Safety:** For Arabic (`dir: "rtl"`, `lang: "ar"`), use `Cairo` + `IBM Plex Sans Arabic`, set `letter-spacing: 0`, isolate mixed LTR tokens (`4:5`, `4.5:1`, `$99`, `v1.0`, `@handle`) inside `<span dir="ltr">`, and use left-pointing swipe indicators (`اسحب ←`).
5. **Calculated Contrast Only:** Never guess colors. Use verified themes from `presets/themes.json` and run `scripts/render.py` with `--strict`.

---

## Two-Gate Execution Workflow

### Gate 1: Storyboard Table (Confirm Before Rendering)
1. Gather missing inputs concisely: topic/source, language (`en` LTR or `ar` RTL), theme (`obsidian-editorial`, `warm-editorial`, `cobalt-brief`, `sage-studio`, `cyber-minimal`), and aspect ratio (`4:5` default).
2. Present a compact storyboard table:
   - `Slide #` | `Archetype` | `Headline & Core Copy` | `Visual / SVG Concept`
3. Wait for user confirmation unless the user asked for direct end-to-end execution.

### Gate 2: Spec Authoring, Strict Render & Visual QC

1. **Write `carousel.json`** following `references/archetypes.md` (embed custom inline `<svg>` illustrations directly in `"svg"` fields when no external photos are supplied).
2. **Validate schema & theme math (fast, no browser):**
   ```bash
   python scripts/render.py --spec carousel.json --validate-only
   ```
3. **Render PNGs, LinkedIn PDF, Contact Sheet & Strict QA:**
   ```bash
   python scripts/render.py --spec carousel.json --out-dir out/my-deck --export-x-pack --strict
   ```
   *(For bespoke hand-coded HTML decks containing `.slide` blocks, pass `--html custom.html --width 1080 --height 1350`.)*
4. **Inspect `contact-sheet.jpg` Visually:**
   Always inspect the generated `contact-sheet.jpg` before delivering. Verify:
   - Zero text/SVG/badge overlap.
   - Clean Arabic shaping & RTL alignment (or clean LTR hierarchy).
   - Balanced margins and readable contrast.
   If anything looks tight or misaligned, refine the spec/HTML and re-run `--strict`.

---

## CLI Reference

```bash
python scripts/render.py --list-themes
python scripts/render.py --spec examples/en-ai-agents-carousel.json --validate-only
python scripts/render.py --spec examples/en-ai-agents-carousel.json --out-dir out/demo-en --export-x-pack --strict
python scripts/render.py --spec examples/ar-rtl-showcase.json --out-dir out/demo-ar --strict
```
