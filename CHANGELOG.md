# Changelog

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
