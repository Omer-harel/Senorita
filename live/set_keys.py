#!/usr/bin/env python3
# הזנת מפתחות Supabase ל-.env - מתן מריץ בטרמינל, המפתח מוקלד בלי שיוצג ולא עובר בצ'אט.
#   python3 live/set_keys.py
# בודק שהמפתח עובד מול הטבלאות לפני שהוא נשמר. מחליף שורות קיימות או מוסיף בסוף. לא מדפיס את המפתח.

import getpass
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import supa  # noqa: E402

ENV = supa.ROOT / ".env"


def main():
    url = input("Project URL (https://....supabase.co): ").strip()
    url = re.sub(r"(\.supabase\.co)/.*$", r"\1", url).rstrip("/")   # גם כשמדביקים .../rest/v1/
    if not re.fullmatch(r"https://[a-z0-9]{20}\.supabase\.co", url):
        sys.exit("הכתובת לא נראית כמו https://<20 תווים>.supabase.co - לבדוק ולהריץ שוב.")
    key = getpass.getpass("Secret key (לא יוצג בזמן ההקלדה): ").strip()
    if not (key.startswith("sb_secret_") or key.startswith("eyJ")):
        sys.exit("זה לא נראה כמו מפתח סודי (sb_secret_... או service_role). לא נשמר. "
                 "שים לב לא להעתיק את ה-Publishable/anon.")
    try:
        supa.rest("GET", "agents", {"select": "name", "limit": "1"}, cfg=(url, key))
    except supa.SupaError as e:
        msg = str(e)
        hint = " (הטבלאות עוד לא נוצרו? להריץ קודם את live/schema.sql ב-SQL Editor)" if "agents" in msg or "404" in msg else ""
        sys.exit(f"Supabase לא קיבל את המפתח: {msg[:120]}{hint}. לא נשמר.")
    lines = ENV.read_text(encoding="utf-8").splitlines() if ENV.exists() else []
    new = {"SUPABASE_URL": url, "SUPABASE_SERVICE_KEY": key}
    out, seen = [], set()
    for line in lines:
        k = line.split("=", 1)[0].strip()
        if k in new:
            out.append(f"{k}={new[k]}")
            seen.add(k)
        else:
            out.append(line)
    missing = [k for k in new if k not in seen]
    if missing:
        out += ["", "# Supabase - חדר הצוות החי (live/README.md)"] + [f"{k}={new[k]}" for k in missing]
    ENV.write_text("\n".join(out) + "\n", encoding="utf-8")
    print("✅ נשמר ב-.env ונבדק מול Supabase. עכשיו: python3 live/check.py")


if __name__ == "__main__":
    main()
