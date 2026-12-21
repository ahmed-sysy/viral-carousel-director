# Viral Carousel Director

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10+-3776AB.svg)](https://www.python.org/downloads/)
[![CI](https://github.com/ahmed-sysy/viral-carousel-director/actions/workflows/ci.yml/badge.svg)](https://github.com/ahmed-sysy/viral-carousel-director/actions/workflows/ci.yml)
[![Works With](https://img.shields.io/badge/Works%20With-ChatGPT%20%7C%20Claude%20%7C%20Gemini%20%7C%20Codex%20%7C%20Cursor-111827.svg)](#two-ways-to-run)

**Turn any topic, repository, or article into brand-personalized Instagram (`4:5` / `1:1`), LinkedIn Native Document PDF, and X carousels — combining Brand Identity Onboarding (`--brand`), 3-Option Cover Mix & Match Lab, interactive Lightbox preview, tactile surface textures (`film_grain`, `paper`, `grid`), 17 built-in SVG icons, native English LTR & Arabic RTL typography, and strict mathematical WCAG 2.2 AA QA.**

Zero Remotion bloat. Zero `html2canvas` ligature bugs. Works **both** in **No-Code Web Chat** (ChatGPT / Claude / Gemini) and in **Coding Agents / CLI** (Claude Code / OpenAI Codex / Antigravity / Cursor).

---

## Why This Exists (vs. Existing Approaches)

| Approach | No-Code Web Chat + Coding Agents | Brand Identity Onboarding | LinkedIn Native PDF | Visual Richness (3D / SVG / Split) | Arabic / RTL Shaping | Mathematical WCAG & Margin QA |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Python / Pillow Templates** | CLI only | Manual code | Manual | Basic boxes | Broken without extra shapers | None |
| **`html2canvas` Web Exporters** | Web only | Manual | Blurry raster | Limited CSS | Frequently breaks ligatures | None |
| **Remotion / TypeScript Pipelines** | Heavy CLI | Manual code | Video-first | Code-only | Manual CSS overrides | Rare |
| **Prompt-Only Carousel Skills** | Chat only | Ad-hoc | None | External copy-paste | Depends on image gen | None |
| **`viral-carousel-director` (This Repo)** | **Both (`WEB_CHAT_PROMPT.md` + CLI/Agent)** | **Built-in (`--brand` + 5-question onboarding)** | **Native vector-crisp multi-page PDF** | **3D art + 17 SVG icons + charts + split layouts** | **Chromium + Cairo / IBM Plex + BiDi isolation** | **`--strict` exit code `1` on contrast/margin/overflow/overlap** |

---

## Live Rendered Output (English LTR & Arabic RTL)

### English LTR (`cobalt-brief` theme — 7 slides, `1080×1350`, 7-page LinkedIn PDF)
![English Demo Contact Sheet](docs/demo-en-contact-sheet.jpg)

### Arabic RTL (`warm-editorial` theme — 6 slides, `1080×1350`, native BiDi isolation)
![Arabic RTL Demo Contact Sheet](docs/demo-ar-contact-sheet.jpg)

---

## Two Ways to Run

### Option 1 — No-Code Web Chat Mode (ChatGPT / Claude / Gemini)
Zero Python, zero terminal, zero installation:
1. Open [`prompts/WEB_CHAT_PROMPT.md`](prompts/WEB_CHAT_PROMPT.md) and copy the prompt.
2. Paste it into **Claude (Artifacts)**, **Gemini (Canvas / Gems)**, or **ChatGPT**.
3. Answer the **5 quick Brand Onboarding questions** (brand name, colors, audience, language, visual style).
4. Review the storyboard, open the generated HTML deck, and click **"Export LinkedIn PDF (Print)"** to save a crisp `1080×1350` swipeable LinkedIn PDF directly from your browser.

### Option 2 — Pro Coding Agent & CLI Mode (Claude Code / Codex / Antigravity / Cursor)

```bash
git clone https://github.com/ahmed-sysy/viral-carousel-director.git
cd viral-carousel-director
pip install -r requirements.txt
playwright install chromium

# (Optional) Create your reusable brand profile once
python scripts/render.py --init-brand brand-profile.json

# Render the English 7-slide demo + LinkedIn PDF + X Pack + Strict QA
python scripts/render.py --spec examples/en-ai-agents-carousel.json --out-dir out/demo-en --export-x-pack --strict

# Render with a custom brand profile applied
python scripts/render.py --spec examples/en-ai-agents-carousel.json --brand presets/brand-profile.example.json --out-dir out/demo-branded --strict

# Render the Arabic RTL 6-slide demo + Strict QA
python scripts/render.py --spec examples/ar-rtl-showcase.json --out-dir out/demo-ar --strict
```

Example `--strict` output:
```text
CAROUSEL RENDER COMPLETE -> out/demo-en
  Slides PNGs   : 7 (1080x1350)
  LinkedIn PDF  : out/demo-en/ai-agent-workflow-mistakes-linkedin.pdf (pages=7)
  Contact Sheet : out/demo-en/contact-sheet.jpg
  X Pack        : out/demo-en/x-pack
  QA Verdict    : PASS (contrast=0, margins=0, overflow=0, overlap=0)
```

---

## What's New in `v1.2.0`
- **Interactive Fullscreen Lightbox (`preview_board.html`):** Click any slide to inspect fullscreen with RTL-aware arrow keys (`←` / `→` / `Esc`) and preview-only `model_used` badges.
- **3-Option Slide 1 Cover Lab (`cover_options`):** Generate alternative covers into `_cover_options/` for Mix & Match selection without polluting the LinkedIn PDF.
- **Tactile Surface Textures & Scrims:** Inline SVG/CSS `film_grain`, `paper`, `soft_dots`, `grid`, `fine_lines` + feathered `overlay_scrim` (`top` / `bottom` / `both` / `radial`).
- **Goal-Oriented Briefing & Swipe File (`--goal` / `--inspo`):** Steer `scripts/generate_visuals.py` with emotional goals and directional inspiration without copying (`references/swipe-file/README.md`).
- **Hardened RTL BiDi & QA Warnings:** Properly isolates `/commands`, `3.5x–6.2x` multipliers, `file.md`, and `.srt` tokens in RTL decks, plus non-blocking `deck_fonts` & `> 3 line` paragraph checks.

---

## Brand Identity Onboarding (`--brand`)

So your carousels never look like generic lookalike templates, `SKILL.md` runs **Gate 0: Brand Identity Onboarding** on first run (or scaffold via `--init-brand brand-profile.json`):
- Stores your `@handle`, website, dark/light logo paths, language/direction, voice tone, target audience, and optional `custom_palette` HEX tokens (example: [`presets/brand-profile.example.json`](presets/brand-profile.example.json)).
- Passing `--brand brand-profile.json` automatically injects your identity and checks your custom colors against **WCAG 2.2 AA (`>= 4.5:1`)** before rendering.

---

## AI Agent Installation

Drop `SKILL.md` (with `presets/`, `prompts/`, `references/`, and `scripts/`) into your AI coding assistant's skills directory:

- **Claude Code (Global):**
  ```bash
  git clone https://github.com/ahmed-sysy/viral-carousel-director.git ~/.claude/skills/viral-carousel-director
  ```
- **OpenAI Codex (Global):**
  ```bash
  git clone https://github.com/ahmed-sysy/viral-carousel-director.git ~/.codex/skills/viral-carousel-director
  ```
- **Project-Level (Antigravity / Cursor / Claude Code):**
  ```bash
  git clone https://github.com/ahmed-sysy/viral-carousel-director.git .agents/skills/viral-carousel-director
  ```

Once installed, ask your agent:
> *"Use `viral-carousel-director` to onboard my brand identity, then design a 7-slide `4:5` carousel from this README with icons/diagrams and run `--strict` QA."*

---

## 3 Visual Modes

1. **Mode A — Zero-API Code-Drawn SVGs + Built-in Icons:** 17 crisp stroke-based icons (`cpu`, `rocket`, `shield`, `chart`, `layers`, `wand`, `pdf`, `ruler`, etc.) + inline `<svg>` charts, node graphs, and blueprints.
2. **Mode B — 3D / Editorial Illustrations:** Pair matching-ground 3D scenes seamlessly (`"image_frame": false` or `split_left` / `split_right`). Bring your own PNG/JPGs or use the optional [`scripts/generate_visuals.py`](scripts/generate_visuals.py) helper (`GEMINI_API_KEY`).
3. **Mode C — Real Product Screenshots / Photos:** Drop UI captures cleanly into framed split or box cards.

---

## 5 WCAG-Verified Themes

Every theme in [`presets/themes.json`](presets/themes.json) is verified by [`tests/test_engine.py`](tests/test_engine.py) so every foreground/background pair meets `>= 4.5:1`:

| Theme | Aesthetic | Style |
| :--- | :--- | :--- |
| `obsidian-editorial` | Deep dark grid + slate charcoal + electric amber highlights | `obsidian-grid` |
| `warm-editorial` | Warm print paper + deep ink + soft sand accents | `neo-editorial` |
| `cobalt-brief` | Deep cobalt navy + ice white + royal blue | `neo-editorial` |
| `sage-studio` | Forest ink + mint cream + warm ivory | `neo-editorial` |
| `cyber-minimal` | Pitch black + acid lime + clean zinc | `obsidian-grid` |

Inspect exact hex codes and computed contrast ratios anytime:
```bash
python scripts/render.py --list-themes
```

---

## 8 Slide Archetypes & 4 Aspect Ratios

- **Archetypes:** `hero_hook`, `giant_stat`, `myth_vs_reality`, `worked_formula`, `checklist`, `before_after`, `quote_card`, `cta_close` — full schema in [`references/archetypes.md`](references/archetypes.md).
- **Ratios:** `4:5` (`1080×1350`, default), `1:1` (`1080×1080`), `16:9` (`1600×900`), `9:16` (`1080×1920`).
- **Custom HTML Support:** Already wrote custom `.slide` HTML? Render and QA it directly:
  ```bash
  python scripts/render.py --html custom_deck.html --out-dir out/custom --width 1080 --height 1350 --strict
  ```

---

## CLI Reference

| Flag | Description |
| :--- | :--- |
| `--spec <file.json>` | Render from a structured carousel JSON spec |
| `--brand <brand-profile.json>` | Apply reusable brand identity, logos, and WCAG-checked custom palette |
| `--init-brand <out.json>` | Generate a starter `brand-profile.json` template |
| `--html <file.html>` | Render from a custom HTML file containing `.slide` blocks |
| `--out-dir <dir>` | Output directory for PNGs, PDF, `contact-sheet.jpg`, and `qa_report.json` |
| `--pdf-name <name.pdf>` | Override output LinkedIn Document PDF filename |
| `--validate-only` | Validate schema & theme/brand WCAG math without launching Chromium |
| `--export-x-pack` | Export up to 4 slides + `publishing-kit.txt` into `x-pack/` |
| `--strict` | Exit with code `1` if contrast, margin, overflow, overlap, or PDF page count fails |
| `--list-themes` | Print all bundled themes and verified contrast ratios |

---

## Running Tests

```bash
python -m unittest discover -s tests -v
```

---

## Contributing & License

Contributions are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).
Released under the [MIT License](LICENSE) by **Ahmed Sysy** ([GitHub](https://github.com/ahmed-sysy)).
