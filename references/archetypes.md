# Slide Archetypes, Visual Modes & Spec Schema

`viral-carousel-director` combines **8 non-repeating slide archetypes**, **17 built-in crisp SVG icons**, and **3 visual modes** so decks never look like repetitive walls of text.

---

## 1. The 8 Slide Archetypes

| Type | Best Position | Required / Optional Fields | Purpose |
| :--- | :--- | :--- | :--- |
| `hero_hook` | Slide 1 | `headline` (req), `kicker`, `icon`, `big_figure`, `subhead`, `body`, `svg` / `image` | Scroll-stopping hook with a bold figure, contrast, or 3D/vector centerpiece. |
| `giant_stat` | Slides 2–5 | `stat` (req), `headline` (req), `stat_label`, `kicker`, `icon`, `body`, `svg` | High-impact metric anchored by a comparison bar or chart visual. |
| `myth_vs_reality` | Slides 2–6 | `myth` (req), `headline` (req), `icon`, `body` / `subhead`, `svg` / `image` | Crosses out a widespread misconception and replaces it with reality. |
| `worked_formula` | Slides 3–7 | `headline` (req), `rows` (`{op/icon, text, val}`), `result`, `body`, `svg` | Step-by-step architecture breakdown with row icons + diagram. |
| `checklist` | Slides 2–8 | `headline` (req), `icon`, `items` (`{ok: bool, text}`), `subhead`, `body`, `svg` | Actionable do/don't rules (`✓` / `✕` SVGs) + bottom QA gauge or seal. |
| `before_after` | Slides 3–8 | `headline` (req), `icon`, `before_text` (req), `after_text` (req), `before_label`, `after_label`, `image` / `svg` | High-contrast comparison paired with split 3D or schematic illustration. |
| `quote_card` | Slides 2–7 | `quote` (req), `speaker`, `headline`, `icon`, `body`, `svg` / `image` | Sharp thesis statement or contrarian rule in an editorial frame. |
| `cta_close` | Final Slide | `headline` (req), `cta` (req), `kicker`, `icon`, `body`, `svg` / `image` | Clean closing action paired with a 3D launch visual or brand badge. |

---

## 2. Three Visual Modes

1. **Mode A — Zero-API Code-Drawn SVGs + Built-in Icons:**
   - Slide-level `"icon": "<name>"` or `worked_formula` row-level `"icon": "<name>"` (`rocket`, `shield`, `cpu`, `layers`, `sparkles`, `alert`, `check`, `target`, `chart`, `bolt`, `globe`, `code`, `wand`, `pdf`, `eye`, `ruler`, `layout`).
   - Custom inline `<svg>` charts, node graphs, and blueprints via `"svg": "<svg ...>...</svg>"`.
2. **Mode B — 3D / Editorial Illustrations:**
   - Drop your own `.png` / `.jpg` visuals or generate matching-ground 3D scenes via `scripts/generate_visuals.py` (`GEMINI_API_KEY`).
   - Set `"image_frame": false` so matching-background 3D art blends seamlessly with zero heavy border box.
3. **Mode C — Real Product Screenshots / Photos:**
   - Frame UI captures or photos cleanly inside `split_right`, `split_left`, or `box` layouts.

---

## 3. Visual Placement Modes (`image_mode`)

- `box` *(default)* — Visual stage below or beside copy.
- `split_right` — Copy on the left, visual media column on the right (`42%` width).
- `split_left` — Visual media column on the left, copy on the right (`42%` width).
- `corner_cutout` / `corner_left` / `corner_right` — Reaction character or cutout anchored cleanly in a bottom corner with automatic copy padding.
- `top_third_flat` — Full-width flat-ground illustration behind safe-padded typography.
- `full_bleed` — Edge-to-edge background plate.

---

## 4. Optional v1.2 Craft Fields
- **Deck-level:**
  - `"target_feeling"`: Emotional goal shown in `preview_board.html` header (e.g., `"premium editorial calm"`).
  - `"texture"`: Default surface texture for slides — `"auto"`, `"none"`, `"soft_dots"`, `"grid"`, `"fine_lines"`, `"film_grain"`, or `"paper"` (pure inline SVG noise, zero external files).
  - `"cover_options"`: Array of up to 3 alternative Slide 1 objects exported to `_cover_options/` and displayed in the Lightbox Mix & Match Lab (strictly excluded from LinkedIn PDF).
- **Slide-level:**
  - `"texture"`: Override deck surface texture for this slide.
  - `"overlay_scrim"`: Feathered readability gradient over `full_bleed` / `top_third_flat` images — `"none"`, `"top"`, `"bottom"`, `"both"`, or `"radial"`.
  - `"bg_offset_y"`: Vertical nudge in pixels for `top_third_flat` illustrations (safely clipped inside `.bg-visual-layer`).
  - `"model_used"`: Preview-only label rendered under the card in `preview_board.html` (never inside exported PNG/PDF).

---

## 5. Carousel JSON Schema

```json
{
  "title": "Deck Title",
  "theme": "cobalt-brief",
  "ratio": "4:5",
  "dir": "ltr",
  "lang": "en",
  "target_feeling": "sharp, calm engineering authority",
  "texture": "film_grain",
  "handle": "@yourhandle",
  "website": "github.com/yourhandle",
  "pdf_filename": "my-carousel-linkedin.pdf",
  "swipe_label": "Swipe ->",
  "end_label": "Save this",
  "slides": [
    {
      "type": "hero_hook",
      "name": "hook",
      "kicker": "PLAYBOOK",
      "icon": "cpu",
      "big_figure": "7",
      "headline": "Mistakes Killing Your AI Workflows",
      "subhead": "And the deterministic architecture fixes.",
      "image": "assets/hero-3d.jpg",
      "image_mode": "top_third_flat",
      "image_frame": false,
      "model_used": "gemini-nano-banana-3"
    }
  ],
  "cover_options": [
    {
      "name": "cover-b-alt",
      "option_label": "Option B — Editorial Alt",
      "type": "hero_hook",
      "texture": "paper",
      "headline": "Why Most AI Workflows Break"
    }
  ]
}
```
