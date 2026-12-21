"""Optional Gemini Image API visual helper for 3D / editorial slide illustrations.

Reads GEMINI_API_KEY or GOOGLE_API_KEY from environment variables and generates
text-free visuals matched to a slide's background HEX, compressed cleanly via Pillow.
"""

from __future__ import annotations

import argparse
import base64
import os
import sys
import urllib.error
import urllib.request
import json
from pathlib import Path
from typing import Any

from PIL import Image

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

MODEL_PRIORITY = [
    "gemini-nano-banana-3",
    "gemini-nano-banana-2.1",
    "gemini-3-pro-image",
    "gemini-3.1-flash-image",
]


def load_api_key() -> str:
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not key:
        raise RuntimeError("Set GEMINI_API_KEY (or GOOGLE_API_KEY) in your environment.")
    return key.strip()


def encode_image_part(path: Path) -> dict[str, Any]:
    ext = path.suffix.lower().lstrip(".")
    mime = "image/jpeg" if ext in ("jpg", "jpeg") else ("image/webp" if ext == "webp" else "image/png")
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return {"inlineData": {"mimeType": mime, "data": b64}}


def build_prompt(
    prompt: str,
    mode: str,
    bg_hex: str | None,
    style_block: str | None = None,
    goal: str | None = None,
    has_inspo: bool = False,
) -> str:
    parts: list[str] = []
    if style_block:
        parts.append(f"LOCKED VISUAL STYLE (follow strictly): {style_block.strip()}")
    if goal:
        parts.append(
            f"EMOTIONAL GOAL & AUDIENCE FEELING (prioritize this over literal clichés): {goal.strip()}"
        )
    if has_inspo:
        parts.append(
            "INSPIRATION REFERENCE RULE: Treat the attached inspiration image(s) strictly as directional inspiration "
            "for energy, palette balance, negative space, or composition rhythm. Do NOT copy its subject, face, brand, "
            "logo, text, or exact layout. Build a fresh, original visual tailored to the brief below."
        )
    parts.append(prompt.strip())
    if mode == "cutout":
        bg = bg_hex or "#FFFFFF"
        parts.append(
            f"Composition: single isolated 3D object/illustration centered on a uniform solid flat {bg} background, "
            "no boxy frame, no drop-shadow rectangle, zero text, zero letters, zero numbers, zero watermarks."
        )
    elif mode == "top_third_flat":
        bg = bg_hex or "#0A2540"
        parts.append(
            f"Composition: keep the top 38% empty solid flat {bg} so a headline sits cleanly on top. "
            f"Place the 3D subject in the lower 62% blending seamlessly onto the exact same {bg} ground. "
            "Zero text, zero letters, zero numbers, zero watermarks."
        )
    else:
        bg_clause = f"on a seamless uniform solid flat {bg_hex} background" if bg_hex else "with clean studio background"
        parts.append(
            f"Composition: tactile 3D studio editorial illustration {bg_clause}, soft studio rim lighting, "
            "zero text, zero letters, zero numbers, zero watermarks."
        )
    return "\n\n".join(parts)


def call_gemini_image(
    api_key: str,
    model: str,
    prompt_text: str,
    aspect_ratio: str,
    ref_paths: list[Path] | None = None,
) -> bytes | None:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    parts: list[dict[str, Any]] = [encode_image_part(rp) for rp in (ref_paths or [])]
    parts.append({"text": prompt_text})
    payload: dict[str, Any] = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "responseModalities": ["IMAGE", "TEXT"],
            "imageConfig": {"aspectRatio": aspect_ratio},
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        print(f"  [fallback] {model} HTTP {err.code}")
        return None
    except Exception as err:
        print(f"  [fallback] {model} error: {err}")
        return None

    for cand in data.get("candidates", []):
        for part in cand.get("content", {}).get("parts", []):
            inline = part.get("inlineData") or part.get("inline_data")
            if inline and inline.get("data"):
                return base64.b64decode(inline["data"])
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate optional 3D / editorial slide visuals via Gemini Image API.")
    parser.add_argument("--prompt", required=True, help="Visual description (strictly zero text)")
    parser.add_argument("--out", required=True, help="Destination path (.jpg or .png)")
    parser.add_argument("--mode", choices=["scene", "cutout", "top_third_flat"], default="scene")
    parser.add_argument("--bg-hex", default=None, help="Target solid background HEX (e.g. #0A2540)")
    parser.add_argument("--style-block", default=None, help="Locked art-direction style block reused across slides")
    parser.add_argument("--goal", default=None, help="Emotional goal / desired audience feeling (goal-oriented briefing)")
    parser.add_argument("--ref", action="append", default=[], help="Subject/character/product reference image (strict preservation)")
    parser.add_argument("--inspo", action="append", default=[], help="Swipe-file inspiration image (borrow energy/palette only, NEVER copy)")
    parser.add_argument("--aspect-ratio", default="16:9", help="Aspect ratio (16:9, 3:4, 1:1, 4:5)")
    parser.add_argument("--max-dim", type=int, default=960, help="Resize max dimension in px (default: 960)")
    parser.add_argument("--model", default=None, help="Optional model override")
    args = parser.parse_args()

    api_key = load_api_key()
    ref_paths = [Path(r).resolve() for r in args.ref]
    inspo_paths = [Path(r).resolve() for r in args.inspo]
    for rp in ref_paths + inspo_paths:
        if not rp.exists():
            raise FileNotFoundError(f"Reference image not found: {rp}")

    prompt_text = build_prompt(
        args.prompt,
        args.mode,
        args.bg_hex,
        style_block=args.style_block,
        goal=args.goal,
        has_inspo=bool(inspo_paths),
    )
    all_images = ref_paths + inspo_paths
    models = [args.model] if args.model else MODEL_PRIORITY

    out_path = Path(args.out).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    for model in models:
        print(f"Generating with {model} ({args.mode}, {args.aspect_ratio})...")
        raw = call_gemini_image(api_key, model, prompt_text, args.aspect_ratio, all_images)
        if raw is None:
            continue
        tmp = out_path.with_suffix(".raw_tmp")
        tmp.write_bytes(raw)
        with Image.open(tmp) as im:
            if args.max_dim and max(im.size) > args.max_dim:
                im.thumbnail((args.max_dim, args.max_dim), Image.Resampling.LANCZOS)
            if out_path.suffix.lower() in (".jpg", ".jpeg"):
                im.convert("RGB").save(out_path, format="JPEG", quality=88, optimize=True)
            else:
                im.save(out_path, format="PNG", optimize=True)
            w, h = im.size
        tmp.unlink(missing_ok=True)
        print(f"SAVED [{model}]: {out_path} ({w}x{h})")
        print(f"MODEL_USED={model}")
        return

    raise SystemExit("ERROR: All models failed to generate an image.")


if __name__ == "__main__":
    main()
