"""Generate a creative image from a visual brief.

Usage:
    python tools/ai/generate_image.py --prompt "..." --out clients/madpesa/campaigns/x/creatives/
"""

import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

# Meta placement -> aspect ratio
ASPECT_RATIOS = {
    "feed": "1:1",
    "story": "9:16",
    "reel": "9:16",
    "landscape": "1.91:1",
}


def main():
    parser = argparse.ArgumentParser(description="Generate a creative image")
    parser.add_argument("--prompt", required=True, help="Visual prompt (from the designer's visual brief)")
    parser.add_argument("--out", required=True, type=Path, help="Output directory")
    parser.add_argument("--placement", default="feed", choices=list(ASPECT_RATIOS))
    parser.add_argument("--name", default="creative", help="Base filename")
    args = parser.parse_args()

    if not os.getenv("ANTHROPIC_API_KEY") and not os.getenv("IMAGE_API_KEY"):
        sys.exit("No image-generation API key found in .env (ANTHROPIC_API_KEY or IMAGE_API_KEY)")

    args.out.mkdir(parents=True, exist_ok=True)
    target = args.out / f"{args.name}-{args.placement}.png"

    print(f"Placement: {args.placement} ({ASPECT_RATIOS[args.placement]})")
    print(f"Output:    {target}")

    # TODO: wire up the image-generation provider and write the bytes to `target`.

    print("\n[stub] Image generation not implemented yet.")


if __name__ == "__main__":
    main()
