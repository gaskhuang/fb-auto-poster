#!/usr/bin/env python3
"""
generate_image.py — Nano Banana 2 equivalent
Generates images using Google Gemini imagen API.

Usage:
  uv run generate_image.py --prompt "..." --filename output.png [--model 2] [--resolution 2K]
"""

import argparse
import base64
import os
import sys
from pathlib import Path


def generate(prompt: str, filename: str, model_version: str = "2", resolution: str = "2K") -> int:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        print("ERROR: GEMINI_API_KEY not set", file=sys.stderr)
        return 1

    # Select model based on version
    # "2" = Nano Banana 2 = gemini-3.1-flash-image-preview
    if model_version == "2":
        model_id = "gemini-3.1-flash-image-preview"
    elif model_version == "pro":
        model_id = "gemini-3.1-pro-preview"
    else:
        model_id = "imagen-4.0-generate-001"

    # Resolution → aspect ratio / size hints
    resolution_map = {
        "2K": "2048x2048",
        "1K": "1024x1024",
        "HD": "1280x720",
    }
    size_hint = resolution_map.get(resolution.upper(), "1024x1024")
    enhanced_prompt = f"{prompt} [high quality, {size_hint}, detailed]"

    try:
        from google import genai
        from google.genai import types
    except ImportError:
        print("ERROR: google-genai not installed. Run: uv pip install google-genai", file=sys.stderr)
        return 1

    client = genai.Client(api_key=api_key)

    try:
        if model_version == "2":
            # gemini-2.0-flash uses generate_content with image output
            response = client.models.generate_content(
                model=model_id,
                contents=enhanced_prompt,
                config=types.GenerateContentConfig(
                    response_modalities=["TEXT", "IMAGE"]
                ),
            )
            # Find image part
            for part in response.candidates[0].content.parts:
                if part.inline_data is not None:
                    img_data = base64.b64decode(part.inline_data.data)
                    Path(filename).write_bytes(img_data)
                    print(f"Saved: {filename}")
                    return 0
            print("ERROR: No image in response", file=sys.stderr)
            return 1
        else:
            # Imagen 3 uses generate_images
            response = client.models.generate_images(
                model=model_id,
                prompt=enhanced_prompt,
                config=types.GenerateImagesConfig(
                    number_of_images=1,
                    output_mime_type="image/png",
                ),
            )
            if response.generated_images:
                img_data = response.generated_images[0].image.image_bytes
                Path(filename).write_bytes(img_data)
                print(f"Saved: {filename}")
                return 0
            print("ERROR: No image generated", file=sys.stderr)
            return 1

    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1


def main():
    parser = argparse.ArgumentParser(description="Generate image with Gemini")
    parser.add_argument("--prompt", required=True, help="Image prompt")
    parser.add_argument("--filename", required=True, help="Output file path (.png)")
    parser.add_argument("--model", default="2", help="Model version (2=gemini-2.0-flash, other=imagen-3)")
    parser.add_argument("--resolution", default="1K", help="Resolution hint (2K, 1K, HD)")
    args = parser.parse_args()

    sys.exit(generate(args.prompt, args.filename, args.model, args.resolution))


if __name__ == "__main__":
    main()
