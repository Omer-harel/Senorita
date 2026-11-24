#!/usr/bin/env python3
# מעדכן את דף הבית וחדר הצוות אונליין (hub.madpesa.co.il). איתן מריץ בסוף כל משימה, במקום build_hub.py.
# מתן אישר מראש (02/11/2026): זה לא מפרסם שום דבר לציבור ולא עולה כסף - האתר מאחורי הכניסה שלו.
#
# מה קורה:
#   1. build_hub.py בונה את index.html ואת team.html (כרגיל).
#   2. commit רק של הדפים: clients/<לקוח>/hub/... של כל לקוח (או --client אחד) ו-machine/hub/... (המשותפים) - נבנה ישר על הגרסה האחרונה ב-GitHub
#      (origin/main) באינדקס זמני, בלי לגעת בתיקיית העבודה ובלי למשוך. כך עבודה פתוחה של סשנים אחרים
#      לא נכנסת, ו-commit-ים של שעון האינסטגרם (queue.json) לא מתנגשים.
#   3. push ל-main ← DigitalOcean פורס את madpesa-hub (כ-2 דקות).
# עצירות בטיחות: לא על main, או שיש ב-main המקומי commit שלא נדחף ושאינו של דף הבית - עוצר ומבקש ממתן.
#
# שימוש: python3 .claude/skills/campaign-hub/publish_hub.py [--client madpesa] [--no-push]   (בלי --client: כל הלקוחות)

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
AUTO_MSG = "דף הבית: עדכון אוטומטי"


def git(*args, env=None, check=True):
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, env=env)
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args[:2])}: {r.stderr.strip()[:300]}")
    return r.stdout.strip()


def main():
    ap = argparse.ArgumentParser(description="עדכון דף הבית וחדר הצוות אונליין")
    ap.add_argument("--client")
    ap.add_argument("--no-push", action="store_true", help="רק לבנות ולהראות מה היה נדחף")
    a = ap.parse_args()

    # נתונים חיים לדף המנויים (קריאה בלבד מ-Meta, DigitalOcean, GitHub ו-Supabase). כשל לא עוצר את העדכון.
    if subprocess.run([sys.executable, str(HERE / "subscriptions.py"), "refresh"], cwd=ROOT).returncode != 0:
        print("הערה: הנתונים החיים לדף המנויים לא התעדכנו - הדף ייבנה מתמונת המצב הקודמת.")
    build = [sys.executable, str(HERE / "build_hub.py")] + (["--client", a.client] if a.client else [])
    r = subprocess.run(build, cwd=ROOT)
    if r.returncode != 0:
        sys.exit("הבנייה נכשלה - לא מעדכן אונליין.")
    # מה נדחף: הדפים של כל לקוח שנבנה (clients/<לקוח>/hub/...) + הדפים המשותפים (machine/hub/...)
    sys.path.insert(0, str(ROOT / "live"))
    import clients as reg
    targets = [reg.resolve(a.client)] if a.client else reg.all_clients()
    paths = []
    for c in targets:
        hub = f"clients/{c.dirname}/hub"
        paths += [f"{hub}/{n}" for n in ("index.html", "studio.html", "radar.html", "radar-weeks", "landings.html",
                                          "approvals.html", "portal.html", "leads.html", "board.html", "thumbs")]
    paths += [f"machine/hub/{n}" for n in ("portal.html", "team.html", "control.html", "subscriptions.html", "assets", "thumbs")]
    paths = [p for p in paths if (ROOT / p).exists()]   # radar-weeks/ קיים רק מהשבוע השני של הרדאר

    try:
        if git("rev-parse", "--abbrev-ref", "HEAD") != "main":
            sys.exit("לא על main - לא מעדכן אונליין. (הדפים נבנו מקומית.)")
        git("fetch", "-q", "origin", "main")
        local_only = git("log", "--format=%s", "origin/main..HEAD")
        foreign = [s for s in local_only.splitlines() if s and s != AUTO_MSG]
        if foreign:
            sys.exit("יש ב-main המקומי commit שעוד לא נדחף ושאינו של דף הבית:\n  " + "\n  ".join(foreign[:5]) +
                     "\nלא דוחף, כדי לא לפרסם עבודה של סשן אחר. מתן מחליט: לדחוף אותו קודם, או לחכות.")

        base = git("rev-parse", "origin/main")
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index"))
            git("read-tree", base, env=env)
            git("add", "--", *paths, env=env)
            tree = git("write-tree", env=env)
        if tree == git("rev-parse", f"{base}^{{tree}}"):
            print("אונליין כבר מעודכן - אין שינוי בדפים.")
            return
        changed = git("diff", "--stat", base, tree, "--", "clients", "machine").splitlines()
        print("ישתנה אונליין:\n  " + "\n  ".join(changed[-6:]))
        if a.no_push:
            print("(--no-push: לא נדחף)")
            return
        commit = git("commit-tree", tree, "-p", base, "-m", AUTO_MSG)
        push = subprocess.run(["git", "-C", str(ROOT), "push", "-q", "origin", f"{commit}:refs/heads/main"],
                              capture_output=True, text=True)
        if push.returncode != 0:
            sys.exit(f"ה-push נכשל (אולי GitHub התעדכן באותו רגע) - להריץ שוב. {push.stderr.strip()[:200]}")
        print("✅ נדחף. hub.madpesa.co.il יתעדכן בעוד כ-2 דקות.")

        # להביא את ה-main המקומי לאותה נקודה, אם אפשר בלי לגעת בעבודה פתוחה
        git("fetch", "-q", "origin", "main")
        git("add", "--", *paths)   # כך האינדקס תואם ל-commit ו-fast-forward לא נתקע על הקבצים האלה
        ff = subprocess.run(["git", "-C", str(ROOT), "merge", "-q", "--ff-only", "origin/main"], capture_output=True, text=True)
        if ff.returncode != 0:
            git("reset", "-q", "--", *paths, check=False)   # לא להשאיר אותם staged לסשן אחר
            print("הערה: ה-main במק נשאר מאחורי GitHub (יש קבצים פתוחים בדרך). git pull כשנוח - שום דבר לא אבד.")
    except RuntimeError as e:
        sys.exit(f"לא עודכן אונליין: {e}")


if __name__ == "__main__":
    main()
