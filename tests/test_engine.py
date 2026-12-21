import json
import subprocess
import sys
import unittest
from pathlib import Path

from scripts.render import (
    ICONS,
    RATIO_MAP,
    REPO_DIR,
    apply_brand_profile,
    build_deck_html,
    contrast_ratio,
    format_bidi_text,
    hex_to_rgb,
    load_themes,
    render_icon_svg,
    validate_spec,
)


class CarouselEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.themes = load_themes()

    def test_contrast_ratio_math(self) -> None:
        self.assertEqual(contrast_ratio((0, 0, 0), (255, 255, 255)), 21.0)
        self.assertEqual(contrast_ratio((255, 255, 255), (255, 255, 255)), 1.0)
        self.assertGreaterEqual(contrast_ratio(hex_to_rgb("#0F172A"), hex_to_rgb("#FBF7F0")), 15.0)

    def test_all_bundled_themes_pass_wcag_aa(self) -> None:
        self.assertGreaterEqual(len(self.themes), 5)
        for theme_name, theme in self.themes.items():
            for entry in theme["palette_cycle"]:
                bg = hex_to_rgb(entry["bg"])
                ink = hex_to_rgb(entry["ink"])
                muted = hex_to_rgb(entry["muted"])
                card_bg = hex_to_rgb(entry["card_bg"])
                card_ink = hex_to_rgb(entry["card_ink"])
                accent = hex_to_rgb(entry["accent"])

                self.assertGreaterEqual(
                    contrast_ratio(ink, bg),
                    4.5,
                    f"{theme_name}/{entry['name']} ink/bg contrast failed",
                )
                self.assertGreaterEqual(
                    contrast_ratio(muted, bg),
                    4.5,
                    f"{theme_name}/{entry['name']} muted/bg contrast failed",
                )
                self.assertGreaterEqual(
                    contrast_ratio(card_ink, card_bg),
                    4.5,
                    f"{theme_name}/{entry['name']} card_ink/card_bg contrast failed",
                )
                self.assertGreaterEqual(
                    contrast_ratio(accent, card_bg),
                    4.5,
                    f"{theme_name}/{entry['name']} accent/card_bg contrast failed",
                )

    def test_bidi_isolation_and_html_escaping(self) -> None:
        rtl_out = format_bidi_text("مقاس 4:5 وتباين 4.5:1 بسعر $99 & v1.0 @ahmed", is_rtl=True)
        self.assertIn('<span dir="ltr" class="bidi-ltr">4:5</span>', rtl_out)
        self.assertIn('<span dir="ltr" class="bidi-ltr">4.5:1</span>', rtl_out)
        self.assertIn('<span dir="ltr" class="bidi-ltr">$99</span>', rtl_out)
        self.assertIn('<span dir="ltr" class="bidi-ltr">v1.0</span>', rtl_out)
        self.assertIn('<span dir="ltr" class="bidi-ltr">@ahmed</span>', rtl_out)
        self.assertIn("&amp;", rtl_out)

        ltr_out = format_bidi_text("Ratio 4:5 & <tag>", is_rtl=False)
        self.assertNotIn("bidi-ltr", ltr_out)
        self.assertIn("&lt;tag&gt;", ltr_out)

    def test_v12_bidi_commands_multipliers_and_filenames(self) -> None:
        rtl_out = format_bidi_text("نسبة 3.5x–6.2x وأمر /yt-viral وملف channel-context.md بصيغة .srt ورابط github.com/ahmed-sysy", is_rtl=True)
        self.assertIn('<span dir="ltr" class="bidi-ltr">3.5x–6.2x</span>', rtl_out)
        self.assertIn('<span dir="ltr" class="bidi-ltr">/yt-viral</span>', rtl_out)
        self.assertIn('<span dir="ltr" class="bidi-ltr">channel-context.md</span>', rtl_out)
        self.assertIn('<span dir="ltr" class="bidi-ltr">.srt</span>', rtl_out)
        self.assertIn('<span dir="ltr" class="bidi-ltr">github.com/ahmed-sysy</span>', rtl_out)
        # Ensure multi-part semver & CLI flags & % stay intact
        self.assertIn('<span dir="ltr" class="bidi-ltr">v1.2.0</span>', format_bidi_text("إصدار v1.2.0", is_rtl=True))
        self.assertIn('<span dir="ltr" class="bidi-ltr">--goal</span>', format_bidi_text("استخدم --goal و--inspo", is_rtl=True))
        self.assertIn('<span dir="ltr" class="bidi-ltr">--inspo</span>', format_bidi_text("استخدم --goal و--inspo", is_rtl=True))
        self.assertIn('<span dir="ltr" class="bidi-ltr">100%</span>', format_bidi_text("سليم 100%", is_rtl=True))

    def test_v12_textures_scrims_cover_options_and_lightbox(self) -> None:
        spec = {
            "title": "v1.2 Craft Test",
            "theme": "obsidian-editorial",
            "ratio": "4:5",
            "target_feeling": "calm editorial studio",
            "texture": "film_grain",
            "slides": [
                {
                    "type": "hero_hook",
                    "headline": "Hero Hook",
                    "image": "examples/assets/en-01-hero-3d.jpg",
                    "image_mode": "top_third_flat",
                    "overlay_scrim": "top",
                    "model_used": "gemini-nano-banana-3",
                },
                {
                    "type": "cta_close",
                    "headline": "Close",
                    "texture": "paper",
                    "cta": "Star",
                },
            ],
            "cover_options": [
                {
                    "name": "alt-cover-b",
                    "option_label": "Option B",
                    "type": "hero_hook",
                    "texture": "grid",
                    "headline": "Alternative Hook",
                    "model_used": "nano-banana-pro",
                }
            ],
        }
        self.assertEqual(validate_spec(spec, self.themes), [])
        html_doc, _, _ = build_deck_html(spec, self.themes, REPO_DIR)
        self.assertIn("tex-film_grain", html_doc)
        self.assertIn("tex-paper", html_doc)
        self.assertIn("tex-grid", html_doc)
        self.assertIn("scrim-top", html_doc)
        self.assertIn("has-top-flat", html_doc)
        self.assertIn("cover-options-section", html_doc)
        self.assertIn("cover-option-slide", html_doc)
        self.assertIn('id="lbBackdrop"', html_doc)
        self.assertIn("gemini-nano-banana-3", html_doc)
        self.assertIn("calm editorial studio", html_doc)

        bad_spec = dict(spec)
        bad_spec["texture"] = "invalid_texture"
        errs = validate_spec(bad_spec, self.themes)
        self.assertTrue(any("texture" in e for e in errs))

    def test_builtin_icons_and_visual_modes(self) -> None:
        self.assertGreaterEqual(len(ICONS), 16)
        for icon_name in ("rocket", "shield", "cpu", "layers", "sparkles", "alert", "chart", "wand", "pdf", "ruler", "layout"):
            svg = render_icon_svg(icon_name)
            self.assertIn("<svg", svg)
            self.assertIn("viewBox=\"0 0 24 24\"", svg)
        self.assertEqual(render_icon_svg("nonexistent-icon"), "")

        spec = {
            "title": "Visual Modes Test",
            "theme": "cobalt-brief",
            "ratio": "4:5",
            "slides": [
                {
                    "type": "hero_hook",
                    "headline": "Hero",
                    "icon": "cpu",
                    "image": "examples/assets/en-01-hero-3d.jpg",
                    "image_frame": False,
                },
                {
                    "type": "worked_formula",
                    "headline": "Formula",
                    "rows": [{"icon": "code", "text": "Step", "val": "1"}],
                    "svg": "<svg viewBox='0 0 100 40'><rect width='100' height='40'/></svg>",
                },
                {
                    "type": "checklist",
                    "headline": "Check",
                    "icon": "shield",
                    "items": [{"ok": True, "text": "Done"}],
                    "svg": "<svg viewBox='0 0 100 40'><circle cx='20' cy='20' r='10'/></svg>",
                },
            ],
        }
        html_doc, _, _ = build_deck_html(spec, self.themes, REPO_DIR)
        self.assertIn("slide-icon-badge", html_doc)
        self.assertIn("math-icon-pill", html_doc)
        self.assertIn("is-seamless", html_doc)
        self.assertIn("slide-progress-fill", html_doc)
        self.assertIn("print-pdf-btn", html_doc)
        self.assertIn(".board-toolbar", html_doc)

    def test_brand_profile_application_and_wcag_enforcement(self) -> None:
        brand = json.loads((REPO_DIR / "presets" / "brand-profile.example.json").read_text(encoding="utf-8"))
        base_spec = {
            "title": "Branded Deck",
            "slides": [
                {"type": "hero_hook", "headline": "Hello"},
                {"type": "cta_close", "headline": "Bye", "cta": "Go", "bg": "#111827", "ink": "#F9FAFB"},
            ],
        }
        merged = apply_brand_profile(base_spec, brand, REPO_DIR)
        self.assertEqual(merged["handle"], "@studionorth")
        self.assertEqual(merged["website"], "studionorth.dev")
        self.assertEqual(merged["theme"], "cobalt-brief")
        # Slide 0 inherits brand custom_palette, Slide 1 keeps explicit bg/ink overrides
        self.assertEqual(merged["slides"][0]["bg"], "#0A2540")
        self.assertEqual(merged["slides"][1]["bg"], "#111827")
        self.assertEqual(validate_spec(merged, self.themes), [])

        bad_brand = {
            "handle": "@bad",
            "custom_palette": {"bg": "#FFFFFF", "ink": "#EEEEEE"},
        }
        bad_merged = apply_brand_profile({"title": "Bad", "slides": [{"type": "hero_hook", "headline": "Hi"}]}, bad_brand)
        errs = validate_spec(bad_merged, self.themes)
        self.assertTrue(any("contrast" in e for e in errs), f"Expected contrast error, got {errs}")

    def test_web_chat_prompt_exists(self) -> None:
        prompt_path = REPO_DIR / "prompts" / "WEB_CHAT_PROMPT.md"
        self.assertTrue(prompt_path.exists())
        text = prompt_path.read_text(encoding="utf-8")
        self.assertIn("Export LinkedIn PDF", text)
        self.assertIn("BRAND IDENTITY ONBOARDING", text)

    def test_all_archetypes_and_ratios_build_html(self) -> None:
        slides = [
            {"type": "hero_hook", "headline": "Hook", "big_figure": "5", "kicker": "NEW", "icon": "rocket"},
            {"type": "giant_stat", "headline": "Stat", "stat": "92%", "stat_label": "Pass", "icon": "chart"},
            {"type": "myth_vs_reality", "headline": "Reality", "myth": "Myth", "body": "Truth", "icon": "alert"},
            {
                "type": "worked_formula",
                "headline": "Formula",
                "rows": [{"icon": "code", "text": "Step", "val": "10"}],
                "result": "Done",
            },
            {"type": "checklist", "headline": "Check", "items": [{"ok": True, "text": "Yes"}, {"ok": False, "text": "No"}]},
            {"type": "before_after", "headline": "BA", "before_text": "Old", "after_text": "New"},
            {"type": "quote_card", "quote": "Ship deterministic code.", "speaker": "Engineer"},
            {"type": "cta_close", "headline": "Try It", "cta": "Star Repo", "icon": "rocket"},
        ]
        for ratio, (exp_w, exp_h) in RATIO_MAP.items():
            spec = {"title": "Test", "theme": "obsidian-editorial", "ratio": ratio, "slides": slides}
            self.assertEqual(validate_spec(spec, self.themes), [])
            html_doc, w, h = build_deck_html(spec, self.themes, REPO_DIR)
            self.assertEqual((w, h), (exp_w, exp_h))
            self.assertIn('class="slide ', html_doc)
            self.assertIn("arch-hero", html_doc)
            self.assertIn("arch-cta", html_doc)

    def test_example_specs_validate_cli(self) -> None:
        for example_name in ("en-ai-agents-carousel.json", "ar-rtl-showcase.json"):
            example_path = REPO_DIR / "examples" / example_name
            spec = json.loads(example_path.read_text(encoding="utf-8"))
            self.assertEqual(validate_spec(spec, self.themes), [])
            proc = subprocess.run(
                [sys.executable, str(REPO_DIR / "scripts" / "render.py"), "--spec", str(example_path), "--validate-only"],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("SPEC VALID", proc.stdout)


if __name__ == "__main__":
    unittest.main()
