# Changelog

## [1.0.0] - 2026-12-15

### Added
- Universal `SKILL.md` for Claude Code, OpenAI Codex, Antigravity, Cursor, and Windsurf.
- Deterministic Playwright PNG + LinkedIn Document PDF renderer (`scripts/render.py`) supporting `4:5`, `1:1`, `16:9`, and `9:16`.
- Automatic native Arabic RTL & English LTR typography with BiDi token isolation (`format_bidi_text`).
- Strict mathematical QA engine (`--strict`) checking computed WCAG 2.2 AA contrast, safe-zone margins, vertical overflow, bounding-box zone overlaps, and PDF page count via `pypdf`.
- 5 WCAG-verified themes (`obsidian-editorial`, `warm-editorial`, `cobalt-brief`, `sage-studio`, `cyber-minimal`).
- 8 non-repeating slide archetypes + X 4-slide pack exporter (`--export-x-pack`).
- English & Arabic demo specs + GitHub Actions CI + full unit test suite.
