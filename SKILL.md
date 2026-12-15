---
name: viral-carousel-director
description: Design, validate, and render visually rich, brand-personalized multi-slide social carousels (5-10 slides) into pixel-exact PNGs (4:5 1080x1350, 1:1 1080x1080, 16:9, 9:16), a native swipeable LinkedIn PDF, an X 4-image pack, and a single-glance QC contact sheet using Playwright + Chromium. Includes first-run Brand Identity Onboarding (--brand), 3D/editorial visuals, 17 built-in SVG icons, code-drawn charts/diagrams, native English LTR and Arabic RTL typography with BiDi isolation, and strict mathematical WCAG 2.2 AA QA.
---

# Viral Carousel Director (Open-Source Agent Skill)

Turn any topic, article, repository, or technical brief into an expressive, **brand-personalized 5–10 slide visual carousel** (never generic templates or plain text walls) exported simultaneously as:
- Ordered **PNG slides** (`01-*.png` .. `NN-*.png`) for Instagram, Facebook, and X.
- A native multi-page **LinkedIn Document PDF** (`<name>-linkedin.pdf`) with zero trailing blank pages.
- An optional **X Multi-Image Pack** (`x-pack/` with up to 4 slides + `publishing-kit.txt`).
- A compressed **`contact-sheet.jpg`** (`<= 1200px` wide) for 1-call visual review.
- A **`qa_report.json`** verifying computed WCAG 2.2 AA contrast (`>= 4.5:1` / `>= 3.0:1`), safe margins (`>= 54px` horizontal / `>= 48px` vertical), zero vertical overflow, and zero element overlaps.

*(No terminal or coding setup? Use [`prompts/WEB_CHAT_PROMPT.md`](prompts/WEB_CHAT_PROMPT.md) directly inside ChatGPT, Claude Web, or Gemini.)*

---

## Core Design Principles

1. **Brand Identity First (`--brand`):** Never ship generic lookalike decks. Onboard the creator's handle, website, logo, custom palette, audience, and tone into `brand-profile.json` once and reuse it on every deck.
2. **Every Slide Needs Visual Weight:** Mix `split_right` / `split_left` 3D editorial scenes, seamless `image_frame: false` hero art, custom inline `<svg>` charts/diagrams, and built-in vector icons (`icon` field on slides and `worked_formula` rows) so zero slides look like plain text boxes.
3. **Slide 1 Must Arrest the Scroll (`hero_hook`):** Lead with a concrete number, bold contrast, and a strong hero visual.
4. **Never Repeat Archetypes or Visual Layouts Back-to-Back:** Rotate across the 8 archetypes and visual placements documented in `references/archetypes.md`.
5. **Big Type, Few Words (`<= 30–40 words/slide`):** One clear idea per slide with `>= 60px` safe margins so platform UI overlays never clip copy.
6. **Native RTL & BiDi Safety:** For Arabic (`dir: "rtl"`, `lang: "ar"`), use `Cairo` + `IBM Plex Sans Arabic`, set `letter-spacing: 0`, isolate mixed LTR tokens (`4:5`, `4.5:1`, `$99`, `v1.0`, `@handle`) inside `<span dir="ltr">`, add `direction="ltr"` to English-labeled SVGs, and use left-pointing swipe indicators (`اسحب ←`).
7. **Calculated Contrast Only:** Never guess colors. Every preset and custom brand palette is verified mathematically (`--strict`).

---

## Three-Gate Execution Workflow

### Gate 0: Brand Identity Onboarding (First Run Only)
1. Check if `brand-profile.json` exists in the current workspace (or if the user passed a brand profile).
2. If missing, ask **5 quick questions** in one concise message (use `presets/brand-profile.example.json` as schema):
   - Brand Name, `@handle`, and Website URL
   - Brand Colors (`bg`, `ink`, `accent` HEX — or choose a preset from `presets/themes.json`)
   - Logo file path (optional, dark/light variants supported)
   - Target Audience & Voice Tone
   - Default Language (`en` LTR or `ar` RTL) & Preferred Visual Mode
3. Save answers to `brand-profile.json` (or scaffold via `python scripts/render.py --init-brand brand-profile.json`) and validate contrast via `--validate-only` + `--brand`.

### Gate 1: Storyboard Table (Confirm Before Rendering)
1. Gather topic/source and ratio (`4:5` default).
2. Present a compact storyboard table tailored to the user's `voice_tone` and `audience`:
   - `Slide #` | `Archetype` | `Headline & Core Copy` | `Visual / 3D / SVG Concept + Placement`
3. Wait for user confirmation unless the user asked for direct end-to-end execution.

### Gate 2: Visual Assets, Strict Render & Visual QC

1. *(Optional Mode B)* Generate matching-ground, strictly text-free 3D/editorial visuals using `scripts/generate_visuals.py` (`GEMINI_API_KEY`):
   ```bash
   python scripts/generate_visuals.py \
     --mode scene \
     --aspect-ratio 16:9 \
     --bg-hex "#0A2540" \
     --prompt "3D isometric frosted-glass workflow blocks snapping together, zero text" \
     --out assets/slide-01-3d.jpg
   ```
2. **Write `carousel.json`** following `references/archetypes.md`.
3. **Validate schema & brand contrast math (fast, no browser):**
   ```bash
   python scripts/render.py --spec carousel.json --brand brand-profile.json --validate-only
   ```
4. **Render PNGs, LinkedIn PDF, Contact Sheet & Strict QA:**
   ```bash
   python scripts/render.py --spec carousel.json --brand brand-profile.json --out-dir out/my-deck --export-x-pack --strict
   ```
5. **Inspect `contact-sheet.jpg` Visually:**
   Verify zero text/SVG/badge overlap, zero stray gibberish inside generated images, clean Arabic shaping & RTL alignment, and balanced negative space. Refine and re-run `--strict` if needed.

---

## CLI Reference

```bash
python scripts/render.py --list-themes
python scripts/render.py --init-brand brand-profile.json
python scripts/render.py --spec examples/en-ai-agents-carousel.json --validate-only
python scripts/render.py --spec examples/en-ai-agents-carousel.json --brand presets/brand-profile.example.json --out-dir out/demo-en --export-x-pack --strict
python scripts/render.py --spec examples/ar-rtl-showcase.json --out-dir out/demo-ar --strict
```
