#!/usr/bin/env python3
# ה-runner: לוקח משימות מהממשק (טבלת commands ב-Supabase) ומריץ את הסוכן המתאים ב-Claude Code.
# רץ ברקע במק (live/install.py --runner). אפשר גם ידנית: python3 live/runner.py [--once]
#
# בטיחות - הסוכן רץ בלי אף אחד מול המסך, ולכן:
#   - --permission-mode dontAsk: כל מה שלא ברשימה של הסוכן ב-live/agents.json נדחה. שום חלון לא נפתח.
#   - --setting-sources project: בלי ההרשאות שנצברו ב-settings.local.json ובהגדרות המשתמש. שער המדיה
#     (settings.json) כן נטען, וה-hooks של הדיווח מגיעים ב---settings.
#   - --strict-mcp-config בלי שרתים: אין Runway, אין ElevenLabs. ו-blocked חוסם --confirm, push ופרסום.
#   - בלי ANTHROPIC_API_KEY בסביבה: הריצה על המנוי, לא על חשבון API.
# כשהסוכן צריך "כן" - הוא מסיים, כותב מה מחכה, והסטטוס שלו "ממתין לאישור". מתן מאשר בסשן במק.
# הסטודיו (live/studio.py, מ-04/11/2026): thread נפרד שמריץ כל דקה את הפוסטים של מתן עצמו דרך הכלי הנעול - לא סוכן.
# כפתורי הקמפיינים (live/ads.py, מ-18/11/2026): עוד thread, לבקשות השהיה / תאריך סיום מהדף - דרך tools/meta-ads-control.py.
# פעולות של איתן (live/actions.py, מ-18/11/2026): עוד thread - dry-run לבקשות של הסוכנים, וביצוע רק של מה שמתן אישר בדף.

import argparse
import datetime as dt
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import supa  # noqa: E402
import clients  # noqa: E402
from install import hooks_block  # noqa: E402

CONF = json.loads((HERE / "agents.json").read_text(encoding="utf-8"))
STRIP_ENV = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "CLAUDECODE",
             "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_SSE_PORT")
HEARTBEAT_S = 15
KEEP_EVENTS_DAYS = 30
GUIDE = (
    "אתה מופעל מחדר הצוות אונליין, בלי מתן מול המסך. "
    "אסור לך לבצע שום דבר שעולה כסף, מפרסם או נוגע ב-Meta: בלי --confirm, בלי push, בלי פרסום דפים. "
    "dry-run מותר. כשמשהו דורש אישור של מתן - עצור, וכתוב בשורה הראשונה של התשובה: "
    "\"מחכה לאישור: <מה בדיוק ואיזו פקודה>\". מתן יאשר בסשן במק. "
    "ענה בעברית פשוטה וקצרה, כמו הודעה למתן."
)

PUBLISH_EVERY_S = 60     # לכל היותר עדכון אחד של האתר בדקה, גם אם כמה משימות נגמרו יחד
stop = threading.Event()
dirty = threading.Event()    # משימה הסתיימה ← לבנות ולפרסם את דף הבית וחדר הצוות (publish_hub.py)
running = {}          # command id -> (agent, Popen|None)
lock = threading.Lock()


def now():
    return dt.datetime.now(dt.timezone.utc)


def iso(t=None):
    return (t or now()).isoformat(timespec="seconds")


def log(msg):
    print(f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {msg}", flush=True)


def tools_for(agent):
    a = CONF["agents"][agent]
    return CONF["base_allowed"] + a.get("extra", []), CONF["blocked"] + a.get("blocked", [])


def last_session(agent):
    rows = supa.rest("GET", "commands", {"select": "session_id", "agent_name": f"eq.{agent}",
                                         "session_id": "not.is.null", "order": "finished_at.desc.nullslast",
                                         "limit": "1"})
    return rows[0]["session_id"] if rows else None


def build_cmd(c):
    allowed, blocked = tools_for(c["agent_name"])
    prompt = c["prompt"]
    cl = clients.by_slug(c["client"]) if c.get("client") else None      # עמודת client (schema_clients.sql) - הלקוח של המשימה
    if cl is not None:
        prompt = f"לקוח: {cl.name} (clients/{cl.dirname}/). עובדים רק על הלקוח הזה.\n\n{prompt}"
    prompt = prompt if not prompt.startswith("-") else " " + prompt   # לא שיתפרש כאפשרות
    cmd = [shutil.which("claude") or "claude", "-p", prompt, "--agent", c["agent_name"],
           "--output-format", "json", "--permission-mode", "dontAsk",
           "--setting-sources", "project", "--settings", json.dumps({"hooks": hooks_block()}),
           "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}',
           "--append-system-prompt", GUIDE,
           "--allowedTools", *allowed, "--disallowedTools", *blocked]
    if c.get("resume"):
        sid = last_session(c["agent_name"])
        if sid:
            cmd += ["--resume", sid]
    return cmd


def child_env(agent):
    env = {k: v for k, v in os.environ.items() if k not in STRIP_ENV and not k.startswith("SUPABASE_")}
    env["AGENT_NAME"] = agent
    env["CLAUDE_PROJECT_DIR"] = str(ROOT)
    return env


def finish(c, status, result, session_id=None, cost=None):
    body = {"status": status, "result": (result or "")[:20000], "finished_at": iso()}
    if session_id:
        body["session_id"] = session_id
    if cost is not None:
        body["cost_usd"] = cost
    try:
        supa.rest("PATCH", "commands", {"id": f"eq.{c['id']}"}, body, "return=minimal")
    except supa.SupaError as e:
        log(f"#{c['id']}: לא הצלחתי לשמור תוצאה: {e}")


def set_agent(agent, status, task=None, message=None):
    row = {"name": agent, "status": status, "updated_at": iso(), "current_tool": None}
    if task is not None:
        row["current_task"] = task
    try:
        supa.upsert_agent(row)
        if message:
            supa.add_event({"agent_name": agent, "event": "Runner", "message": message[:500],
                            "payload": {"status": status, "runner": True}})
    except supa.SupaError:
        pass


def run(c):
    agent, cid = c["agent_name"], c["id"]
    log(f"#{cid} {agent}: מתחיל")
    try:
        p = subprocess.Popen(build_cmd(c), cwd=ROOT, env=child_env(agent), stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True, start_new_session=True)
    except (OSError, supa.SupaError) as e:
        with lock:
            running.pop(cid, None)
        finish(c, "failed", f"לא הצלחתי להפעיל את הסוכן: {e}")
        set_agent(agent, "error", message=f"לא הופעל: {e}")
        return
    with lock:
        running[cid] = (agent, p)
    try:
        out, err = p.communicate(timeout=CONF["timeout_minutes"] * 60)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGTERM)
        p.communicate()
        finish(c, "failed", f"נעצר אחרי {CONF['timeout_minutes']} דקות בלי לסיים.")
        set_agent(agent, "error", "", f"משימה #{cid} נעצרה (זמן)")
        return
    finally:
        with lock:
            running.pop(cid, None)
    if stop.is_set():
        finish(c, "failed", "ה-runner נעצר באמצע (המק כובה או הופעל מחדש). אפשר לשלוח שוב.")
        return
    try:
        d = json.loads(out)
    except ValueError:
        finish(c, "failed", "הסוכן לא החזיר תשובה תקינה. " + (err or out)[-600:])
        set_agent(agent, "error", "", f"משימה #{cid} נכשלה")
        return
    result = d.get("result") or ""
    denied = d.get("permission_denials") or []
    if denied:
        names = sorted({x.get("tool_name", "?") for x in denied})
        result += "\n\n(נחסם כי דורש אישור או לא מותר מהממשק: " + ", ".join(names) + ")"
    failed = d.get("is_error") or d.get("subtype") not in (None, "success")
    finish(c, "failed" if failed else "done", result, d.get("session_id"), d.get("total_cost_usd"))
    first = result.strip().splitlines()[0] if result.strip() else ""
    if failed:
        set_agent(agent, "error", "", f"משימה #{cid} נכשלה: {first[:200]}")
    elif first.startswith("מחכה לאישור") or denied:
        set_agent(agent, "waiting_approval", first[:140] or "מחכה לאישור שלך", f"משימה #{cid}: {first[:300]}")
    else:
        set_agent(agent, "idle", "", f"משימה #{cid} הושלמה")
    log(f"#{cid} {agent}: {'נכשל' if failed else 'הסתיים'}")
    dirty.set()


def claim(limit):
    busy = {a for a, _ in running.values()}
    rows = supa.rest("GET", "commands", {"select": "*", "status": "eq.pending", "order": "created_at.asc",
                                         "limit": str(limit + len(busy) + 5)})
    got = []
    for c in rows or []:
        if len(got) >= limit:
            break
        if c["agent_name"] not in CONF["agents"]:
            supa.rest("PATCH", "commands", {"id": f"eq.{c['id']}", "status": "eq.pending"},
                      {"status": "failed", "result": "אין סוכן בשם הזה.", "finished_at": iso()}, "return=minimal")
            continue
        if c["agent_name"] in busy:
            continue          # משימה אחת בכל פעם לכל סוכן - השאר מחכות בתור
        # תפיסה מותנית: רק אם עדיין pending. אם runner אחר הקדים - חוזרת רשימה ריקה.
        won = supa.rest("PATCH", "commands", {"id": f"eq.{c['id']}", "status": "eq.pending"},
                        {"status": "running", "started_at": iso()}, "return=representation")
        if won:
            got.append(won[0])
            busy.add(c["agent_name"])
    return got


def publisher():
    """אחרי שמשימה הסתיימה: publish_hub.py - בונה את הדפים ודוחף רק אותם ל-hub (מאחורי הכניסה, אושר מראש 02/11).
    ה-runner מריץ את זה, לא הסוכן - לסוכן מהממשק אסור לדחוף. publish_hub עוצר בעצמו אם יש commit זר שלא נדחף."""
    while not stop.is_set():
        if not dirty.wait(5):
            continue
        dirty.clear()
        for attempt in range(3):          # רשת שנופלת לרגע (git fetch/push) - עוד ניסיון בעוד דקה
            try:
                r = subprocess.run([sys.executable, str(ROOT / ".claude/skills/campaign-hub/publish_hub.py")], cwd=ROOT,
                                   capture_output=True, text=True, timeout=300, env=child_env("manager"))
                ok, out = r.returncode == 0, (r.stderr.strip() or r.stdout.strip()) if r.returncode else r.stdout.strip()
            except subprocess.TimeoutExpired:
                ok, out = False, "נתקע יותר מ-5 דקות"
            log(f"עדכון האתר: {'✓' if ok else '✗'} {(out.splitlines() or [''])[-1][:160]}")
            if ok or stop.wait(PUBLISH_EVERY_S):
                break
        stop.wait(PUBLISH_EVERY_S)


STUDIO_TICK_S, STUDIO_SYNC_S = 60, 3600


def studio():
    """הסטודיו (live/studio.py): כל דקה סבב - תמונות, dry-run, ותזמון הפוסטים של מתן דרך הכלי הנעול; פעם בשעה
    (וגם אחרי סבב ששינה משהו) תמונת המצב של הלוח. רץ כסקריפט נפרד, לא כסוכן - בלי claude, בלי agents.json."""
    last_sync = 0.0
    while not stop.is_set():
        force_sync = False
        for cmd, timeout in (("tick", 900),):
            try:
                r = subprocess.run([sys.executable, str(HERE / "studio.py"), cmd], cwd=ROOT, capture_output=True,
                                   text=True, timeout=timeout)
                out = (r.stdout or "").strip().splitlines()
                for line in out:
                    if line not in ("changed", "quiet"):
                        log(line)
                if r.returncode != 0:
                    log(f"סטודיו ({cmd}): {(r.stderr.strip() or r.stdout.strip()).splitlines()[-1:][0][:200] if (r.stderr or r.stdout).strip() else 'נכשל'}")
                force_sync = "changed" in out
            except subprocess.TimeoutExpired:
                log(f"סטודיו ({cmd}): לא סיים בזמן")
        if force_sync or time.time() - last_sync >= STUDIO_SYNC_S:
            try:
                r = subprocess.run([sys.executable, str(HERE / "studio.py"), "sync"], cwd=ROOT, capture_output=True,
                                   text=True, timeout=300)
                log((r.stdout.strip() or r.stderr.strip()).splitlines()[-1][:200] if (r.stdout or r.stderr).strip() else "סטודיו (sync): בלי פלט")
            except subprocess.TimeoutExpired:
                log("סטודיו (sync): לא סיים בזמן")
            last_sync = time.time()
            if force_sync:
                dirty.set()      # דף הבית מציג את לוח התוכן - שיתעדכן גם הוא
        stop.wait(STUDIO_TICK_S)


ADS_TICK_S, ADS_SYNC_S = 20, 900


def ads():
    """כפתורי הקמפיינים (live/ads.py, מ-18/11/2026): כל 20 שניות הבקשות שמתן לחץ בדף (השהיה / תאריך סיום) דרך הכלי
    הנעול; כל 15 דקות, ומיד אחרי ביצוע, המצב ב-Meta לדף. thread נפרד מהסטודיו - סבב שלו יכול לקחת 15 דקות (וידאו),
    והשהיה לא מחכה לזה. רץ כסקריפט, לא כסוכן."""
    last_sync = 0.0
    while not stop.is_set():
        force = False
        try:
            r = subprocess.run([sys.executable, str(HERE / "ads.py"), "tick"], cwd=ROOT, capture_output=True,
                               text=True, timeout=600)
            out = (r.stdout or "").strip().splitlines()
            for line in out:
                if line not in ("changed", "quiet"):
                    log(line)
            if r.returncode != 0:
                err = (r.stderr or r.stdout or "").strip().splitlines()
                log(f"קמפיינים (tick): {err[-1][:200] if err else 'נכשל'}")
            force = "changed" in out
        except subprocess.TimeoutExpired:
            log("קמפיינים (tick): לא סיים בזמן")
        if force or time.time() - last_sync >= ADS_SYNC_S:
            try:
                r = subprocess.run([sys.executable, str(HERE / "ads.py"), "sync"], cwd=ROOT, capture_output=True,
                                   text=True, timeout=600)
                for line in ((r.stdout or "") + (r.stderr or "")).strip().splitlines()[-3:]:
                    log(line[:200])
            except subprocess.TimeoutExpired:
                log("קמפיינים (sync): לא סיים בזמן")
            last_sync = time.time()
        stop.wait(ADS_TICK_S)


ACTIONS_TICK_S = 20


def actions():
    """פעולות של איתן (live/actions.py, docs/eitan-actions.md): כל 20 שניות - dry-run לבקשות חדשות של הסוכנים, וביצוע
    דרך הכלי הנעול רק של מה שמתן אישר בדף ("לאשר ולבצע"). thread נפרד: העלאת סרטונים ל-Meta יכולה לקחת דקות.
    רץ כסקריפט, לא כסוכן."""
    while not stop.is_set():
        try:
            r = subprocess.run([sys.executable, str(HERE / "actions.py"), "tick"], cwd=ROOT, capture_output=True,
                               text=True, timeout=3600)
            out = (r.stdout or "").strip().splitlines()
            for line in out:
                if line not in ("changed", "quiet"):
                    log(line)
            if r.returncode != 0:
                err = (r.stderr or r.stdout or "").strip().splitlines()
                log(f"פעולות (tick): {err[-1][:200] if err else 'נכשל'}")
            if "changed" in out:
                dirty.set()      # דף הבית מציג סטטוס וקישורים - שיתעדכן
        except subprocess.TimeoutExpired:
            log("פעולות (tick): לא סיים בזמן")
        stop.wait(ACTIONS_TICK_S)


def heartbeat():
    with lock:
        n = len(running)
    supa.upsert_agent({"name": "runner", "status": "working" if n else "idle", "updated_at": iso(),
                       "current_task": f"{n} משימות רצות" if n else None, "session_id": os.uname().nodename})


def recover():
    """פקודות שנשארו running יותר מהזמן המרבי - ה-runner נפל באמצען (כיבוי מסודר כבר מסמן אותן בעצמו).
    לפי זמן ולא "הכל", כדי ש-runner שעולה לא יפיל משימה שרצה עכשיו."""
    old = iso(now() - dt.timedelta(minutes=CONF["timeout_minutes"] + 2))
    supa.rest("PATCH", "commands", {"status": "eq.running", "started_at": f"lt.{old}"},
              {"status": "failed", "result": "ה-runner נפל באמצע המשימה. אפשר לשלוח שוב.", "finished_at": iso()},
              "return=minimal")


def cleanup():
    old = iso(now() - dt.timedelta(days=KEEP_EVENTS_DAYS))
    supa.rest("DELETE", "agent_events", {"created_at": f"lt.{old}"}, None, "return=minimal")


def main():
    ap = argparse.ArgumentParser(description="ה-runner של חדר הצוות החי")
    ap.add_argument("--once", action="store_true", help="סבב אחד ויציאה (לבדיקה)")
    a = ap.parse_args()
    if not supa.config():
        sys.exit("Supabase לא מוגדר: חסרים SUPABASE_URL / SUPABASE_SERVICE_KEY ב-.env")
    if not shutil.which("claude"):
        sys.exit("לא מצאתי את claude ב-PATH.")

    def on_signal(*_):
        stop.set()
        with lock:
            procs = [p for _, p in running.values() if p]
        for p in procs:
            try:
                os.killpg(p.pid, signal.SIGTERM)
            except OSError:
                pass
    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)

    log(f"runner עלה ({os.uname().nodename}), עד {CONF['max_parallel']} במקביל")
    last_beat = last_clean = last_recover = 0.0
    threading.Thread(target=publisher, daemon=True).start()
    threading.Thread(target=studio, daemon=True).start()
    threading.Thread(target=ads, daemon=True).start()
    threading.Thread(target=actions, daemon=True).start()
    threads = []
    while not stop.is_set():
        t = time.time()
        try:
            if t - last_beat >= HEARTBEAT_S:
                heartbeat()
                last_beat = t
            if t - last_clean >= 86400:
                cleanup()
                last_clean = t
            if t - last_recover >= 300:
                recover()
                last_recover = t
            with lock:
                free = CONF["max_parallel"] - len(running)
            for c in claim(free) if free > 0 else []:
                with lock:
                    running[c["id"]] = (c["agent_name"], None)   # תפוס מיד, לפני שהתהליך עולה
                th = threading.Thread(target=run, args=(c,), daemon=False)
                th.start()
                threads.append(th)
        except supa.SupaError as e:
            log(f"אין חיבור ל-Supabase ({e}). מנסה שוב.")
        threads = [th for th in threads if th.is_alive()]
        if a.once:
            for th in threads:
                th.join()
            heartbeat()
            break
        stop.wait(CONF["poll_seconds"])
    for th in threads:
        th.join(timeout=10)
    try:
        supa.upsert_agent({"name": "runner", "status": "offline", "updated_at": iso(), "current_task": None})
    except supa.SupaError:
        pass
    log("runner ירד")


if __name__ == "__main__":
    main()
