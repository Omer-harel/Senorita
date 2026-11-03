#!/usr/bin/env python3
# דיווח אוטומטי לחדר הצוות החי. רשום ב-.claude/settings.local.json (live/install.py) - לא ב-settings.json הנעול.
#
# כל hook: קורא את ה-JSON מ-stdin, מחליט איזה סוכן ובאיזה מצב, ומעביר לתהליך-בן מנותק ששולח ל-Supabase.
# הסוכן אף פעם לא מחכה לרשת: ההורה יוצא מיד, תמיד עם 0. כל כשל נבלע.
#
# מי הסוכן: AGENT_NAME (ה-runner מגדיר) ← agent_type מה-payload (קריאה מתוך סוכן משנה) ← manager (הסשן הראשי = איתן).
# כשאיתן מפעיל סוכן משנה (כלי Agent), הסוכן הזה מסומן "עובד" עם תיאור המשימה, ו-SubagentStop מחזיר אותו לפנוי.
#
# מקומית (logs/agent-status.jsonl, הפורמט של team.py): רק מעברי מצב של סוכני משנה ושל ריצות runner -
# לא כל סבב שיחה של הסשן הראשי, כדי שהפיד של הדף הסטטי לא יתמלא ב"כן" ו"תודה".

import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOGS = ROOT / "logs"
STATUS_LOG = LOGS / "agent-status.jsonl"
STATE_FILE = LOGS / "live-state.json"
SENT_FILE = LOGS / "live-sent.json"
LOCAL = {"working": "working", "waiting_approval": "waiting", "error": "failed"}   # idle אחרי עבודה → done


def known_agents():
    return {p.stem for p in (ROOT / ".claude" / "agents").glob("*.md")}


def short(s, n):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    return s if len(s) <= n else s[: n - 1] + "…"


def tool_brief(name, ti):
    ti = ti if isinstance(ti, dict) else {}
    for k in ("description", "file_path", "command", "pattern", "url", "query", "prompt"):
        if ti.get(k):
            return short(f"{name}: {ti[k]}", 200)
    return name


def decide(d, agents):
    """מחזיר רשימת עדכונים: (agent, status, task|None, tool|None, message, log_row)."""
    ev = d.get("hook_event_name", "")
    tool = d.get("tool_name") or ""
    ti = d.get("tool_input") if isinstance(d.get("tool_input"), dict) else {}
    env_agent = os.environ.get("AGENT_NAME", "")
    sub = d.get("agent_type") if d.get("agent_type") in agents else ""
    me = env_agent if env_agent in agents else (sub or "manager")
    out = []
    if ev in ("SessionStart",):
        out.append((me, "idle", None, None, "סשן נפתח", True))
    elif ev == "UserPromptSubmit":
        out.append((me, "working", short(d.get("prompt"), 140), None, short(d.get("prompt"), 200), True))
    elif ev == "PreToolUse":
        out.append((me, "working", None, tool, tool_brief(tool, ti), True))
        spawned = ti.get("subagent_type")
        if tool in ("Agent", "Task") and spawned in agents:
            out.append((spawned, "working", short(ti.get("description") or ti.get("prompt"), 140), None,
                        "קיבל משימה: " + short(ti.get("description") or ti.get("prompt"), 160), True))
    elif ev == "PostToolUse":
        out.append((me, "working", None, "", None, False))
    elif ev == "Notification":
        msg = str(d.get("message") or "")
        kind = str(d.get("notification_type") or "")
        waiting = "permission" in kind or "permission" in msg.lower() or "אישור" in msg
        heb = "מבקש את האישור שלך בסשן במק" if waiting else ("מחכה לתשובה שלך" if "waiting for your input" in msg or "idle" in kind else msg)
        out.append((me, "waiting_approval" if waiting else "idle", None, "", short(heb, 200) or kind, True))
    elif ev in ("Stop", "SessionEnd"):
        out.append((me, "idle", "", "", "סיים" if ev == "Stop" else "סשן נסגר", True))
    elif ev == "SubagentStop":
        if sub:
            out.append((sub, "idle", "", "", "סיים את המשימה", True))
    return out


def read_json(p):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def local_status(updates, from_runner):
    """שורות ל-agent-status.jsonl רק במעבר מצב, וכשיש משימה בעלת משמעות."""
    state = read_json(STATE_FILE)
    now = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    lines = []
    for agent, status, task, _tool, _msg, _log in updates:
        prev = state.get(agent, {})
        if task:
            prev["task"] = task
        tracked = from_runner or agent != "manager"
        local = LOCAL.get(status) or ("done" if prev.get("status") in ("working", "waiting_approval") else None)
        if tracked and local and local != prev.get("local") and prev.get("task"):
            lines.append({"at": now, "agent": agent, "state": local, "task": prev["task"], "note": "דיווח אוטומטי"})
            prev["local"] = local
        prev["status"] = status
        state[agent] = prev
    LOGS.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    if lines:
        with STATUS_LOG.open("a", encoding="utf-8") as fh:
            fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in lines)


def send(job):
    """רץ בתהליך-הבן: שולח ל-Supabase. נעילה + חותמת זמן לכל סוכן, כדי שעדכון ישן לא ידרוס חדש."""
    import fcntl
    sys.path.insert(0, str(ROOT / "live"))
    import supa
    cfg = supa.config()
    if not cfg:
        return
    LOGS.mkdir(parents=True, exist_ok=True)
    with (LOGS / "live-send.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        sent = read_json(SENT_FILE)
        for u in job["updates"]:
            agent, status, task, tool, msg, log = u
            if job["at"] >= sent.get(agent, ""):
                row = {"name": agent, "status": status, "session_id": job["session"], "updated_at": job["at"]}
                if task is not None:
                    row["current_task"] = task or None
                if tool is not None:
                    row["current_tool"] = tool or None
                try:
                    supa.upsert_agent(row, timeout=3, cfg=cfg)
                    sent[agent] = job["at"]
                except supa.SupaError:
                    pass
            if log:
                try:
                    supa.add_event({"agent_name": agent, "session_id": job["session"], "event": job["event"],
                                    "tool_name": job["tool"] or None, "message": msg,
                                    "payload": {"status": status, "runner": job["runner"]}, "created_at": job["at"]},
                                   timeout=3, cfg=cfg)
                except supa.SupaError:
                    pass
        SENT_FILE.write_text(json.dumps(sent), encoding="utf-8")


def main():
    if "--send" in sys.argv:
        try:
            send(json.loads(sys.stdin.read()))
        except Exception:
            pass
        return
    try:
        d = json.loads(sys.stdin.read() or "{}")
        updates = decide(d, known_agents())
        if not updates:
            return
        from_runner = bool(os.environ.get("AGENT_NAME"))
        try:
            local_status(updates, from_runner)
        except Exception:
            pass
        job = {"updates": updates, "event": d.get("hook_event_name", ""), "tool": d.get("tool_name") or "",
               "session": d.get("session_id") or "", "runner": from_runner,
               "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="microseconds")}
        p = subprocess.Popen([sys.executable, __file__, "--send"], stdin=subprocess.PIPE,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        p.stdin.write(json.dumps(job, ensure_ascii=False).encode())
        p.stdin.close()
    except Exception:
        pass


if __name__ == "__main__":
    main()
    sys.exit(0)
