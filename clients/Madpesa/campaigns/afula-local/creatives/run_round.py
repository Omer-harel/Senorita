#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Afula campaign: run one round of images from spec.json through the generate-image skill.

It never talks to OpenAI itself. Every image is one call of
.claude/skills/generate-image/generate_image.py, which enforces the safety brake.

  python3 clients/Madpesa/campaigns/afula-local/creatives/run_round.py 1            # dry-run, $0
  python3 clients/Madpesa/campaigns/afula-local/creatives/run_round.py 1 --confirm  # paid - only after a fresh "yes" from Matan

On top of the skill's own per-call caps, the whole round is held to the same caps
(maxImagesPerRun / maxImageCostUsd in config/safety.json).
"""

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
SKILL = ROOT / ".claude" / "skills" / "generate-image" / "generate_image.py"
COST_RE = re.compile(r"עלות משוערת: \$([0-9.]+)")


def build_args(spec, image):
    prompt = (HERE / image["prompt_file"]).read_text(encoding="utf-8").strip()
    args = [
        sys.executable, str(SKILL),
        "--client", spec["client"],
        "--campaign", spec["campaign"],
        "--name", image["name"],
        "--format", image["format"],
        "--quality", image["quality"],
        "--n", str(image["n"]),
        "--prompt", prompt,
    ]
    for ref in image.get("refs", []):
        args += ["--ref", ref]
    return args


def main():
    argv = sys.argv[1:]
    confirm = "--confirm" in argv
    rounds = [a for a in argv if a != "--confirm"]
    if len(rounds) != 1 or not rounds[0].isdigit():
        sys.exit("usage: run_round.py <round number> [--confirm]")
    round_no = int(rounds[0])

    spec = json.loads((HERE / "spec.json").read_text(encoding="utf-8"))
    safety = json.loads((ROOT / "config" / "safety.json").read_text(encoding="utf-8"))
    images = [i for i in spec["images"] if i["round"] == round_no]
    if not images:
        sys.exit(f"אין תמונות בסבב {round_no} ב-spec.json")
    if any(i.get("status") == "cancelled" for i in images):
        sys.exit(f"סבב {round_no} בוטל ב-spec.json - הסבב הפעיל הוא {spec.get('active_round')}")

    # Always a dry pass first: prints what each call would create and its estimated cost.
    total_images = sum(i["n"] for i in images)
    total_cost = 0.0
    for image in images:
        print(f"\n##### {image['name']} - {image['use']} - {image['business']} #####")
        res = subprocess.run(build_args(spec, image), capture_output=True, text=True)
        print(res.stdout.rstrip())
        if res.returncode != 0:
            print(res.stderr.rstrip())
            sys.exit(f"ההרצה היבשה של {image['name']} נכשלה - לא ממשיכים")
        m = COST_RE.search(res.stdout)
        total_cost += float(m.group(1)) if m else 0.0

    print(f"\n=== סבב {round_no}: {total_images} תמונות, עלות משוערת ${total_cost:.3f} ===")
    if total_images > safety["maxImagesPerRun"]:
        sys.exit(f"הסבב חורג מ-{safety['maxImagesPerRun']} תמונות - מקטינים, לא מעלים את התקרה")
    if total_cost > safety["maxImageCostUsd"]:
        sys.exit(f"הסבב חורג מתקרת ${safety['maxImageCostUsd']:.2f} - מקטינים, לא מעלים את התקרה")

    if not confirm:
        print("הרצה יבשה בלבד - לא נוצר כלום ולא חויב שקל.")
        return

    # Paid run: one skill call per image, in parallel.
    procs = [(image, subprocess.Popen(build_args(spec, image) + ["--confirm"],
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True))
             for image in images]
    failed = []
    for image, proc in procs:
        out, _ = proc.communicate()
        print(f"\n##### {image['name']} #####\n{out.rstrip()}")
        if proc.returncode != 0:
            failed.append(image["name"])
    if failed:
        sys.exit(f"נכשלו: {', '.join(failed)}")


if __name__ == "__main__":
    main()
