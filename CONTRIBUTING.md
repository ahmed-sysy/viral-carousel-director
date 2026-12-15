# Contributing to Viral Carousel Director

Thanks for helping make `viral-carousel-director` better!

## Ways to Contribute
- **New WCAG-Verified Themes:** Add a palette entry in `presets/themes.json` and run `python -m unittest discover -s tests -v` to confirm every contrast pair is `>= 4.5:1`.
- **New Slide Archetypes or SVG Templates:** Keep HTML/CSS self-contained, zero-dependency, and clean in both `dir="ltr"` and `dir="rtl"`.
- **QA & Rendering Fixes:** Reproduce with a minimal spec JSON and include `--strict` test output in your PR.

## Local Setup
```bash
pip install -r requirements.txt
playwright install chromium
python -m unittest discover -s tests -v
```
