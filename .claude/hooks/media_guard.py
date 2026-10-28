#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🛑 שער הבטיחות של מחברי המדיה (Runway, ElevenLabs).

מחבר MCP נקרא ישירות מהשיחה ועוקף את הסקריפטים שלנו, אז הבלם יושב כאן - ב-hook של
Claude Code שרץ לפני כל קריאה לכלי של המחברים. קלוד לא יכול לדלג עליו.

PreToolUse (ברירת מחדל):
  - כלי קריאה (רשימות, סטטוס) - עובר בלי התערבות.
  - כלי יצירה - מחשב עלות משוערת מ-config/media-pricing.json, וחוסם אם המודל לא מורשה,
    הקליפ ארוך מדי, העלות מעל התקרה לקריאה, או שסכום החודש יעבור את התקרה.
    אחרת - מחזיר "ask": חלון אישור עם המחיר, ורק לחיצה של המשתמש מאשרת.
  - כלי לא ממופה שנראה כמו יצירה - "ask" עם אזהרה. אף פעם לא מאשר בשקט.
  - כל תקלה בשער עצמו = חסימה.
PostToolUse (--log): רושם את הקריאה ל-logs/media-ledger.jsonl - משם נספר סכום החודש.

התקרות ב-config/safety.json. להעלאתן - המשתמש עורך את הקובץ בעצמו.
"""

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

# .claude/hooks/media_guard.py  ->  שורש הפרויקט
ROOT = Path(__file__).resolve().parents[2]
LEDGER = ROOT / "logs" / "media-ledger.jsonl"
READ_PATTERN = re.compile(r"(^|_)(list|get|status|search|fetch|describe|check|info|history|retrieve|read)(_|$)")


def norm(name):
    """'Veo 3.1' / 'veo_3_1' / 'veo3.1' -> 'veo31' - כדי שהשוואת שמות מודלים לא תיפול על כתיב."""
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def respond(decision, reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": decision,
        "permissionDecisionReason": reason,
    }}, ensure_ascii=False))
    sys.exit(0)


def month_total(provider):
    if not LEDGER.exists():
        return 0.0
    month = datetime.now(timezone.utc).strftime("%Y-%m")
    total = 0.0
    for line in LEDGER.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if row.get("provider") == provider and row.get("at", "").startswith(month):
            total += row.get("credits") or 0
    return total


def estimate(tool, args, pricing, safety):
    """מחזיר (kind, credits, פירוט לתצוגה) - או זורק ValueError עם סיבת חסימה בעברית.
    credits = None אומר כלי קריאה."""
    spec = pricing.get("tools", {}).get(tool)
    short = tool.split("__", 2)[-1].lower()

    if spec is None:
        if READ_PATTERN.search(short):
            return "read", None, ""
        return "unmapped", None, ""

    kind = spec.get("kind")
    if kind == "read":
        return "read", None, ""

    if kind == "video":
        model = args.get(spec.get("model_param", "model")) or spec.get("default_model")
        seconds = args.get(spec.get("seconds_param", "duration")) or spec.get("default_seconds")
        allowed = {norm(m) for m in safety.get("allowedVideoModels", [])}
        if not model or norm(model) not in allowed:
            raise ValueError(f"המודל '{model}' לא ברשימת allowedVideoModels שב-config/safety.json")
        try:
            seconds = float(seconds)
        except (TypeError, ValueError):
            raise ValueError("לא ידוע אורך הקליפ - אי אפשר לחשב עלות")
        max_s = safety.get("maxClipSeconds", 10)
        if seconds > max_s:
            raise ValueError(f"קליפ של {seconds:g} שניות - התקרה היא {max_s} (maxClipSeconds)")
        rates = {norm(k): v.get("credits_per_second") for k, v in pricing.get("video_models", {}).items()}
        rate = rates.get(norm(model))
        if rate is None:
            raise ValueError(f"אין תעריף ל-'{model}' ב-config/media-pricing.json - לא מאשרים יצירה בלי מחיר")
        return kind, rate * seconds, f"{model} · {seconds:g} שניות"

    if kind == "tts":
        text = str(args.get(spec.get("text_param", "text"), ""))
        return kind, len(text) * spec.get("credits_per_char", 1), f"קריינות · {len(text)} תווים"

    if spec.get("credits_per_call") is None:
        raise ValueError(f"אין מחיר לכלי {tool} ב-config/media-pricing.json")
    return kind, spec["credits_per_call"], short


def pre(data):
    tool = data.get("tool_name", "")
    args = data.get("tool_input") or {}
    provider = tool.split("__")[1] if tool.count("__") >= 2 else "?"
    pricing = load("config/media-pricing.json")
    safety = load("config/safety.json")

    try:
        kind, credits, detail = estimate(tool, args, pricing, safety)
    except ValueError as e:
        respond("deny", f"🛑 בלם החירום: {e}")

    if kind == "read":
        sys.exit(0)
    if kind == "unmapped":
        respond("ask", f"⚠️ כלי לא ממופה ({tool}) - העלות לא ידועה ולא נבדקה מול התקרות. "
                       "לאשר רק אם ברור שזה לא עולה כסף, ואז למפות אותו ב-config/media-pricing.json")

    prov = pricing.get("providers", {}).get(provider, {})
    usd = credits * prov.get("usd_per_credit", 0)
    max_call = safety.get("maxVideoCostUsd", 3.0)
    if usd > max_call:
        respond("deny", f"🛑 בלם החירום: עלות משוערת ${usd:.2f} לקריאה - התקרה ${max_call:.2f} (maxVideoCostUsd)")

    cap = safety.get(prov.get("monthly_cap_key", ""), 0)
    spent = month_total(provider)
    if spent + credits > cap:
        respond("deny", f"🛑 בלם החירום: החודש נוצלו ~{spent:,.0f} קרדיטים, הקריאה הזו ~{credits:,.0f}, "
                        f"והתקרה החודשית {cap:,.0f} ({prov.get('monthly_cap_key')})")

    respond("ask", f"💰 {provider}: ~{credits:,.0f} קרדיטים (~${usd:.2f}) · {detail} · "
                   f"החודש אחרי הקריאה: ~{spent + credits:,.0f}/{cap:,.0f}")


def post(data):
    tool = data.get("tool_name", "")
    provider = tool.split("__")[1] if tool.count("__") >= 2 else "?"
    try:
        kind, credits, detail = estimate(tool, data.get("tool_input") or {},
                                         load("config/media-pricing.json"), load("config/safety.json"))
    except ValueError:
        return
    if kind == "read":
        return
    LEDGER.parent.mkdir(exist_ok=True)
    row = {"at": datetime.now(timezone.utc).isoformat(), "provider": provider, "tool": tool,
           "kind": kind, "credits": credits, "detail": detail}
    with LEDGER.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def main():
    data = json.load(sys.stdin)
    if "--log" in sys.argv:
        post(data)
    else:
        pre(data)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:  # השער לא יודע - אז לא מאשרים
        if "--log" in sys.argv:
            sys.exit(0)
        respond("deny", f"🛑 שער הבטיחות נכשל ({e}) - הקריאה נחסמה. הריצו את השער ידנית לבדיקה")
