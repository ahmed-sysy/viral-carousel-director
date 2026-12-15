# Slide Archetypes & Spec Schema

`viral-carousel-director` uses **8 non-repeating slide archetypes** so every swipe introduces a fresh visual structure instead of repetitive text-only cards.

---

## 1. The 8 Slide Archetypes

| Type | Best Position | Required / Optional Fields | Purpose |
| :--- | :--- | :--- | :--- |
| `hero_hook` | Slide 1 | `headline` (req), `kicker`, `big_figure`, `subhead`, `body`, `svg` / `image` | Scroll-stopping hook with a bold figure, contrast, or visual metaphor. |
| `giant_stat` | Slides 2–5 | `stat` (req), `headline` (req), `stat_label`, `kicker`, `body`, `svg` | Typographic breather anchored by one unmistakable metric (`78%`, `3.4x`). |
| `myth_vs_reality` | Slides 2–6 | `myth` (req), `headline` (req), `body` / `subhead`, `svg` | Crosses out a widespread misconception and replaces it with reality. |
| `worked_formula` | Slides 3–7 | `headline` (req), `rows` (list of `{op, text, val}`), `result`, `body` | Step-by-step math, architecture breakdown, or causal chain leading to a `result`. |
| `checklist` | Slides 2–8 | `headline` (req), `items` (list of `{ok: bool, text}`), `subhead`, `body` | Actionable do/don't rules (`✓` / `✕` icons rendered via crisp inline SVG). |
| `before_after` | Slides 3–8 | `headline` (req), `before_text` (req), `after_text` (req), `before_label`, `after_label`, `body` | Side-by-side or stacked transformation card with high-contrast status badges. |
| `quote_card` | Slides 2–7 | `quote` (req), `speaker`, `headline`, `body`, `svg` / `image` | Sharp thesis statement, field quote, or contrarian rule in an editorial frame. |
| `cta_close` | Final Slide | `headline` (req), `cta` (req), `kicker`, `body`, `svg` / `image` | Clean closing action: bookmark, follow, download repo, or read guide. |

---

## 2. Visual Placement Modes (`image_mode`)

Attach either inline `<svg>` via `"svg": "<svg ...>...</svg>"` or a local/URL image via `"image": "path/to/file.png"` and control placement with `image_mode`:

- `box` *(default)* — Framed visual stage below or beside copy.
- `split_right` — Copy on the left, visual media column on the right (`43%` width).
- `split_left` — Visual media column on the left, copy on the right (`43%` width).
- `corner_cutout` / `corner_left` / `corner_right` — Reaction character or cutout anchored cleanly in a bottom corner with automatic copy padding.
- `top_third_flat` — Full-width flat-ground illustration behind safe-padded typography.
- `full_bleed` — Edge-to-edge background plate.

---

## 3. Carousel JSON Schema

```json
{
  "title": "Deck Title",
  "theme": "cobalt-brief",
  "ratio": "4:5",
  "dir": "ltr",
  "lang": "en",
  "handle": "@yourhandle",
  "website": "github.com/yourhandle",
  "pdf_filename": "my-carousel-linkedin.pdf",
  "swipe_label": "Swipe ->",
  "end_label": "Save this",
  "publishing": {
    "linkedin_caption": "...",
    "instagram_caption": "...",
    "x_thread": ["Tweet 1...", "Tweet 2..."]
  },
  "slides": [
    {
      "type": "hero_hook",
      "name": "hook",
      "kicker": "PLAYBOOK",
      "big_figure": "7",
      "headline": "Mistakes Killing Your AI Workflows",
      "subhead": "And the simple architecture fixes."
    }
  ]
}
```

### Aspect Ratios
- `4:5` -> `1080×1350` *(Default — maximum vertical real estate on Instagram, Facebook, X, and LinkedIn PDF)*
- `1:1` -> `1080×1080`
- `16:9` -> `1600×900`
- `9:16` -> `1080×1920`
