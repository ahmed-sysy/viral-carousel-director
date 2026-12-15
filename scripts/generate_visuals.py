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


def build_prompt(prompt: str, mode: str, bg_hex: str | None) -> str:
    parts = [prompt.strip()]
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


def call_gemini_image(api_key: str, model: str, prompt_text: str, aspect_ratio: str) -> bytes | None:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload: dict[str, Any] = {
        "contents": [{"role": "user", "parts": [{"text": prompt_text}]}],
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
    parser.add_argument("--aspect-ratio", default="16:9", help="Aspect ratio (16:9, 3:4, 1:1, 4:5)")
    parser.add_argument("--max-dim", type=int, default=960, help="Resize max dimension in px (default: 960)")
    parser.add_argument("--model", default=None, help="Optional model override")
    args = parser.parse_args()

    api_key = load_api_key()
    prompt_text = build_prompt(args.prompt, args.mode, args.bg_hex)
    models = [args.model] if args.model else MODEL_PRIORITY

    out_path = Path(args.out).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    for model in models:
        print(f"Generating with {model} ({args.mode}, {args.aspect_ratio})...")
        raw = call_gemini_image(api_key, model, prompt_text, args.aspect_ratio)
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
        return

    raise SystemExit("ERROR: All models failed to generate an image.")


if __name__ == "__main__":
    main()
