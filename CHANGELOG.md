# Changelog

## [1.2.0] - 2026-12-21

### Added
- **Interactive Fullscreen Lightbox in `preview_board.html`:** Click any slide or cover option for fullscreen review with RTL-aware keyboard arrows (`←` / `→` / `Esc`), clean BiDi captions, and optional preview-only `model_used` badges (excluded from PNG/PDF exports).
- **Slide 1 Cover Options Lab (`cover_options`):** Render up to 3 alternative Slide 1 covers separately into `_cover_options/` for side-by-side comparison and Mix & Match iteration while keeping LinkedIn PDFs strictly scoped to the main deck.
- **Tactile Surface Textures (`texture`):** Pure inline SVG/CSS `film_grain`, `paper`, `soft_dots`, `grid`, `fine_lines`, and `none` (zero external assets, zero layout shift).
- **Feathered Gradient Scrims (`overlay_scrim`):** `top`, `bottom`, `both`, and `radial` overlays for natural text readability over `full_bleed` photography.
- **Goal-Oriented Visual Briefing & Swipe File (`--goal`, `--inspo`, `--style-block`):** Added to `scripts/generate_visuals.py` alongside `references/swipe-file/README.md` (borrow mood/palette without copying) and `MODEL_USED=` logging.
- **Non-Blocking Craft Warnings in `qa_report.json`:** `deck_fonts` consistency guard (`> 2` families) and `paragraph_warnings` (`> 3` lines).

### Fixed
- **`top_third_flat` Hero Alignment (`has-top-flat`):** Anchors hero text cleanly inside the upper flat band so headlines never collide with lower-half 3D art or photography; clipped `.bg-visual-layer` with `overflow: hidden` so `bg_offset_y` never triggers false `overflowY` errors.
- **Expanded Arabic RTL BiDi Isolation (`format_bidi_text`):** Properly isolates multipliers/ranges (`3.5x–6.2x`), slash commands (`/yt-viral`, `/cli`), filenames (`channel-context.md`), and file extensions (`.srt`, `.py`).
- **4-Edge Feathered Mask on Split Cutouts:** Eliminates hard rectangular image edges on `.split-media .slide-img.fit-contain`.
- **Clean Preview Header BiDi:** Fixed mixed English/Arabic alignment in `preview_board.html` header and Lightbox caption bar.

## [1.1.0] - 2026-12-15

### Added
- **Brand Identity Onboarding (`Gate 0` + `--brand` / `--init-brand`):** Save your brand name, `@handle`, website, logo, audience, tone, and custom WCAG-checked palette in `brand-profile.json` and auto-apply across decks via `--brand`.
- **No-Code Web Chat Mode (`prompts/WEB_CHAT_PROMPT.md`):** Copy-paste prompt for ChatGPT, Claude Web (Artifacts), and Gemini (Canvas) that runs brand onboarding and generates a self-contained HTML deck with a built-in **"Export LinkedIn PDF (Print)"** button.
- **Interactive Print-to-PDF Button in `preview_board.html`:** Hidden cleanly during `@media print` so any browser preview exports directly to exact-dimension LinkedIn PDF.
- `presets/brand-profile.example.json` starter profile and expanded unit tests.

## [1.0.0] - 2026-12-15

### Added
- Universal `SKILL.md` for Claude Code, OpenAI Codex, Antigravity, Cursor, and Windsurf.
- Deterministic Playwright PNG + LinkedIn Document PDF renderer (`scripts/render.py`) supporting `4:5`, `1:1`, `16:9`, and `9:16`.
- Automatic native Arabic RTL & English LTR typography with BiDi token isolation (`format_bidi_text`).
- Strict mathematical QA engine (`--strict`) checking computed WCAG 2.2 AA contrast, safe-zone margins, vertical overflow, bounding-box zone overlaps, and PDF page count via `pypdf`.
- 5 WCAG-verified themes (`obsidian-editorial`, `warm-editorial`, `cobalt-brief`, `sage-studio`, `cyber-minimal`).
- 8 non-repeating slide archetypes, 17 built-in SVG icons, optional `scripts/generate_visuals.py` 3D visual helper, and X 4-slide pack exporter (`--export-x-pack`).
