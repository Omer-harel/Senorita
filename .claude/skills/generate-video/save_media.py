#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
שמירת קובץ שנוצר במחברי המדיה (Runway, ElevenLabs) לתוך תיקיית הקמפיין.

להריץ מיד אחרי כל יצירה: הקישורים של Runway נמחקים אחרי 24 שעות. לא מוריד כסף - רק
מוריד את הקובץ, וכותב לידו JSON עם המודל, הפרומפט והעלות המשוערת.

  clip / image  ->  clients/<לקוח>/campaigns/<קמפיין>/footage/ai/<name>.<ext>
  voice / music ->  clients/<לקוח>/campaigns/<קמפיין>/footage/audio/<name>.<ext>

דוגמה:
  python3 .claude/skills/generate-video/save_media.py \
      --client Madpesa --campaign hitech-tshirts --kind clip --name bakeoff-veo \
      --source "https://...mp4" --meta '{"tool": "runway", "model": "veo3.1", "seconds": 5, "prompt": "..."}'
"""

import argparse
import base64
import json
import mimetypes
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FOLDERS = {"clip": "ai", "image": "ai", "voice": "audio", "music": "audio"}
DEFAULT_EXT = {"clip": ".mp4", "image": ".png", "voice": ".mp3", "music": ".mp3"}


def ok(msg):   print(f"✅ {msg}")
def info(msg): print(f"   {msg}")


def die(msg, fix=None):
    print(f"❌ {msg}")
    if fix:
        info(f"🔧 איך מתקנים: {fix}")
    sys.exit(1)


def fetch(source):
    """מחזיר (bytes, סיומת משוערת). source = כתובת https, data URI, או נתיב לקובץ מקומי."""
    if source.startswith("data:"):
        header, _, payload = source.partition(",")
        mime = header[5:].split(";")[0]
        return base64.b64decode(payload), mimetypes.guess_extension(mime) or ""
    if re.match(r"https?://", source):
        try:
            with urllib.request.urlopen(source, timeout=180) as res:
                ctype = res.headers.get_content_type()
                data = res.read()
        except urllib.error.HTTPError as e:
            die(f"ההורדה נכשלה (HTTP {e.code})", "קישורים של Runway פגים אחרי 24 שעות - ייתכן שצריך ליצור מחדש")
        except urllib.error.URLError as e:
            die(f"אין תקשורת ({e.reason})", "בדקו חיבור אינטרנט ונסו שוב")
        ext = Path(urllib.parse.urlparse(source).path).suffix or mimetypes.guess_extension(ctype) or ""
        return data, ext
    path = Path(source).expanduser()
    if not path.is_file():
        die(f"הקובץ לא נמצא: {source}")
    return path.read_bytes(), path.suffix


def duration(path):
    if not shutil.which("ffprobe"):
        return None
    res = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True)
    try:
        return round(float(res.stdout.strip()), 2)
    except ValueError:
        return None


def main():
    p = argparse.ArgumentParser(description="שמירת קובץ ממחברי המדיה לתיקיית הקמפיין.")
    p.add_argument("--client", required=True)
    p.add_argument("--campaign", required=True)
    p.add_argument("--kind", required=True, choices=sorted(FOLDERS))
    p.add_argument("--name", required=True, help="שם באנגלית, למשל bakeoff-veo")
    p.add_argument("--source", required=True, help="כתובת https, data URI או נתיב לקובץ")
    p.add_argument("--meta", default="{}", help="JSON: כלי, מודל, פרומפט, שניות, קרדיטים")
    args = p.parse_args()

    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", args.name):
        die(f"שם לא תקין: '{args.name}'", "אותיות באנגלית, ספרות, מקף וקו תחתון בלבד")
    campaign_dir = ROOT / "clients" / args.client / "campaigns" / args.campaign
    if not campaign_dir.is_dir():
        die(f"לא נמצא קמפיין: clients/{args.client}/campaigns/{args.campaign}")
    try:
        meta = json.loads(args.meta)
    except json.JSONDecodeError as e:
        die(f"--meta אינו JSON תקין ({e})")

    data, ext = fetch(args.source)
    ext = (ext or DEFAULT_EXT[args.kind]).lower()
    out_dir = campaign_dir / "footage" / FOLDERS[args.kind]
    out = out_dir / f"{args.name}{ext}"
    sidecar = out.with_suffix(".json")
    if out.exists() or sidecar.exists():
        die(f"כבר קיים קובץ בשם {out.name}", "בוחרים --name אחר - לא דורסים חומר שנוצר בתשלום")
    out_dir.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)

    # בלי query string - בכתובות חתומות יש שם טוקן גישה
    src = args.source if not re.match(r"https?://", args.source) else urllib.parse.urlparse(args.source)._replace(query="").geturl()
    record = {
        "saved_at": datetime.now(timezone.utc).isoformat(),
        "client": args.client,
        "campaign": args.campaign,
        "kind": args.kind,
        "source": "data-uri" if args.source.startswith("data:") else src,
        "bytes": len(data),
        "duration_sec": duration(out),
        **meta,
    }
    sidecar.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    ok(str(out.relative_to(ROOT)))
    if record["duration_sec"]:
        info(f"אורך: {record['duration_sec']} שניות")


if __name__ == "__main__":
    main()
