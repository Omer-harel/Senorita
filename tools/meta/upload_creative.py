"""Upload an image + copy as an ad creative. WRITE OPERATION — requires approval.

Usage:
    python tools/meta/upload_creative.py --business madpesa \
        --image path/to/img.jpg --copy path/to/copy.json --dry-run
"""

import argparse
import json
import sys
from pathlib import Path

from _client import get_api, resolve_account


def main():
    parser = argparse.ArgumentParser(description="Upload an ad creative to Meta")
    parser.add_argument("--business", required=True, choices=["needbak", "madpesa"])
    parser.add_argument("--image", required=True, type=Path)
    parser.add_argument("--copy", required=True, type=Path, help="JSON: primary_text, headline, description, link")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if not args.image.exists():
        sys.exit(f"Image not found: {args.image}")
    if not args.copy.exists():
        sys.exit(f"Copy file not found: {args.copy}")

    copy = json.loads(args.copy.read_text(encoding="utf-8"))
    account_id = resolve_account(args.business)

    print(f"Business: {args.business} ({account_id})")
    print(f"Image:    {args.image.name}")
    print(f"Headline: {copy.get('headline')}")
    print(f"Link:     {copy.get('link')}")

    if args.dry_run:
        print("\n[dry-run] Nothing was uploaded.")
        return

    get_api()

    # TODO: implement once credentials exist
    #   1. Upload the image -> get image_hash
    #      from facebook_business.adobjects.adimage import AdImage
    #      image = AdImage(parent_id=account_id)
    #      image[AdImage.Field.filename] = str(args.image)
    #      image.remote_create()
    #   2. Create the creative referencing that hash + the copy fields
    #      from facebook_business.adobjects.adcreative import AdCreative

    print("\n[stub] Write path not implemented yet (needs Meta credentials).")


if __name__ == "__main__":
    main()
