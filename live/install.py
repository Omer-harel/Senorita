#!/usr/bin/env python3
# התקנת חדר הצוות החי על המק הזה (וגם על מק חדש, אחרי clone).
#
#   python3 live/install.py                  # מה ישתנה (בלי לכתוב)
#   python3 live/install.py --confirm        # ממזג את ה-hooks לתוך .claude/settings.local.json
#   python3 live/install.py --runner --confirm   # + מתקין את ה-runner כשירות רקע (launchd), שעולה לבד אחרי הפעלה מחדש
#   python3 live/install.py --uninstall --confirm  # מסיר את ה-hooks ואת שירות הרקע
#
# ה-hooks נכנסים ל-settings.local.json (מקומי, לא ב-git) - לא ל-settings.json הנעול עם שער המדיה.
# המיזוג לא נוגע בשום דבר אחר בקובץ, ולא מוסיף כפילות אם כבר הותקן.

import argparse
import json
import os
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".claude" / "settings.local.json"
MARK = "live_report.py"
EVENTS = ["SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "Notification", "Stop",
          "SubagentStop", "SessionEnd"]
LABEL = "com.madpesa.live-runner"
PLIST = Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"


def hooks_block():
    cmd = 'python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/live_report.py"'
    out = {}
    for ev in EVENTS:
        entry = {"hooks": [{"type": "command", "command": cmd, "timeout": 5}]}
        if ev in ("PreToolUse", "PostToolUse"):
            entry["matcher"] = "*"
        out[ev] = [entry]
    return out


def is_ours(entry):
    return any(MARK in h.get("command", "") for h in entry.get("hooks", []))


def merged(settings, remove=False):
    s = json.loads(json.dumps(settings))
    hooks = s.setdefault("hooks", {})
    for ev in list(hooks):
        hooks[ev] = [e for e in hooks[ev] if not is_ours(e)]
        if not hooks[ev]:
            del hooks[ev]
    if not remove:
        for ev, entries in hooks_block().items():
            hooks.setdefault(ev, []).extend(entries)
    if not hooks:
        del s["hooks"]
    return s


def plist_data():
    claude = shutil.which("claude")
    if not claude:
        sys.exit("לא מצאתי את claude ב-PATH. להתקין את Claude Code ולהריץ שוב.")
    path = os.pathsep.join(dict.fromkeys([str(Path(claude).resolve().parent), str(Path(claude).parent),
                                          "/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin"]))
    return {
        "Label": LABEL,
        "ProgramArguments": [sys.executable, str(ROOT / "live" / "runner.py")],
        "WorkingDirectory": str(ROOT),
        "EnvironmentVariables": {"PATH": path, "PYTHONUNBUFFERED": "1"},
        "RunAtLoad": True,
        "KeepAlive": True,
        "ThrottleInterval": 30,
        "StandardOutPath": str(ROOT / "logs" / "live-runner.log"),
        "StandardErrorPath": str(ROOT / "logs" / "live-runner.log"),
    }


def launchctl(*args):
    return subprocess.run(["launchctl", *args], capture_output=True, text=True)


def main():
    ap = argparse.ArgumentParser(description="התקנת חדר הצוות החי")
    ap.add_argument("--runner", action="store_true", help="גם שירות הרקע שמריץ משימות מהממשק")
    ap.add_argument("--uninstall", action="store_true")
    ap.add_argument("--confirm", action="store_true")
    a = ap.parse_args()

    cur = json.loads(LOCAL.read_text(encoding="utf-8")) if LOCAL.exists() else {}
    new = merged(cur, remove=a.uninstall)
    changed = new != cur
    verb = "יוסרו" if a.uninstall else "יתווספו"
    print(f"hooks ב-.claude/settings.local.json: {verb if changed else 'אין שינוי'}"
          + (f" ({len(EVENTS)} אירועים, שאר הקובץ נשאר כמו שהוא)" if changed else ""))
    if a.runner or a.uninstall:
        print(f"שירות רקע {LABEL}: " + ("יוסר" if a.uninstall else ("יותקן מחדש" if PLIST.exists() else "יותקן")))

    if not a.confirm:
        print("\n(בדיקה בלבד - להריץ שוב עם --confirm)")
        return
    if changed:
        LOCAL.parent.mkdir(parents=True, exist_ok=True)
        LOCAL.write_text(json.dumps(new, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("✅ ה-hooks עודכנו.")
    uid = str(os.getuid())
    if a.uninstall and PLIST.exists():
        launchctl("bootout", f"gui/{uid}", str(PLIST))
        PLIST.unlink()
        print("✅ שירות הרקע הוסר.")
    elif a.runner and not a.uninstall:
        (ROOT / "logs").mkdir(exist_ok=True)
        if PLIST.exists():
            launchctl("bootout", f"gui/{uid}", str(PLIST))
        PLIST.parent.mkdir(parents=True, exist_ok=True)
        with PLIST.open("wb") as fh:
            plistlib.dump(plist_data(), fh)
        r = launchctl("bootstrap", f"gui/{uid}", str(PLIST))
        if r.returncode != 0:
            sys.exit(f"launchctl נכשל: {r.stderr.strip()[:200]}")
        print("✅ ה-runner רץ ברקע. לוג: logs/live-runner.log")


if __name__ == "__main__":
    main()
