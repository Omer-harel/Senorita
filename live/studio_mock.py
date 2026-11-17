#!/usr/bin/env python3
# שרת דמה לבדיקת הדף של הסטודיו בלי Supabase ובלי כניסה (רק 127.0.0.1): מגיש את hub/studio.html ועונה ל-/api/studio
# עם נתונים מומצאים בזיכרון. לא נוגע ב-Meta, לא ב-Supabase, לא בקבצים. preview_start studio-mock (פורט 8772).
import datetime as dt
import json
import re
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "live"))
import clients  # noqa: E402
CDIR = clients.by_slug(clients.DEFAULT_SLUG).dir      # נתוני הדמה - מהתמונות של מדפסה
HUB = CDIR / "hub"
ORGANIC = CDIR / "organic"
TZ = ZoneInfo("Asia/Jerusalem")
now = dt.datetime.now(TZ).replace(tzinfo=None)
day = lambda n, hm: (now + dt.timedelta(days=n)).strftime("%Y-%m-%d") + "T" + hm
iso = lambda: dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
POSTS = [
    {"id": 1, "title": "הגיעה המדפסת", "caption_facebook": "ארבע שנים חיכינו לארגז הזה. מדפסת DTF חדשה, ישר מהמשאית לסדנה.\nhttps://wa.me/972502327660",
     "caption_instagram": None, "same_caption": True, "platforms": ["facebook", "instagram"], "time": day(2, "12:30"), "alt_text": "ארגז גדול בסדנה",
     "images": [{"path": "1/aaaaaa.jpg", "processed": "1/p-aaaaaa.jpg"}, {"path": "1/bbbbbb.jpg"}], "status": "draft",
     "check": {"hash": "x", "ok": True, "errors": [], "warnings": ["יש קישור בכיתוב של אינסטגרם - הוא לא לחיץ שם."], "at": iso()}, "result": None, "error": None, "cancel_requested": False},
    {"id": 2, "title": "תודה לצוות של אקמה", "caption_facebook": "תודה לצוות של אקמה על הביקור בסדנה היום.", "caption_instagram": None, "same_caption": True,
     "platforms": ["facebook"], "time": day(1, "08:30"), "alt_text": None, "images": [{"path": "2/cccccc.jpg", "processed": "2/p-cccccc.jpg"}], "status": "scheduled",
     "check": {"ok": True, "errors": [], "warnings": [], "at": iso()}, "result": {"fb": True, "ig": False, "pushed": True, "key": "organic/studio/p2#p2", "lines": ["✅ פייסבוק · מחר 08:30 · תודה לצוות - מתוזמן"]}, "error": None, "cancel_requested": False},
    {"id": 3, "title": None, "caption_facebook": "טיוטה בלי שעה", "caption_instagram": None, "same_caption": True, "platforms": ["facebook", "instagram"], "time": None,
     "alt_text": None, "images": [], "status": "draft", "check": None, "result": None, "error": None, "cancel_requested": False},
    {"id": 4, "title": "נכשל לדוגמה", "caption_facebook": "פוסט שהמק דחה", "caption_instagram": None, "same_caption": True, "platforms": ["instagram"], "time": day(3, "12:30"),
     "alt_text": None, "images": [{"path": "4/dddddd.jpg", "processed": "4/p-dddddd.jpg"}], "status": "failed", "check": {"ok": False, "errors": ["לדף לא מקושר חשבון אינסטגרם."], "warnings": [], "at": iso()},
     "result": None, "error": "לדף לא מקושר חשבון אינסטגרם.", "cancel_requested": False},
    {"id": 5, "kind": "story", "cta": "שלחו לנו הודעה", "title": "סטורי: תרמוס", "caption_facebook": None, "caption_instagram": None, "same_caption": True,
     "platforms": ["facebook", "instagram"], "time": day(1, "09:00"), "alt_text": None, "images": [{"path": "5/eeeeee.jpg", "processed": "5/p-eeeeee.jpg", "fmt": "story:שלחו לנו הודעה"}],
     "video": None, "status": "draft", "check": {"hash": "x", "ok": True, "errors": [], "warnings": [], "at": iso()}, "result": None, "error": None, "cancel_requested": False},
    {"id": 6, "kind": "reel", "cta": None, "title": "ריל: רקמה על כובע", "caption_facebook": "מכונת הרקמה בעבודה על כובע לצוות.", "caption_instagram": None, "same_caption": True,
     "platforms": ["facebook", "instagram"], "time": day(3, "12:30"), "alt_text": None, "images": [],
     "video": {"path": "6/ffffff.mov", "name": "IMG_4411.MOV", "size": 38000000, "kind": "mov", "processed": "6/p-ffffff.mp4", "cover": "6/p-ffffff-cover.jpg", "duration": 38.2},
     "status": "scheduled", "check": {"ok": True, "errors": [], "warnings": [], "at": iso()},
     "result": {"fb": True, "ig": True, "fb_queue": False, "kind": "reel", "pushed": True, "key": "organic/studio/p6#p6", "lines": ["✅ פייסבוק · ריל - מתוזמן", "✅ אינסטגרם · ריל - בתור"]}, "error": None, "cancel_requested": False},
    {"id": 7, "kind": "story", "cta": "", "title": "סטורי וידאו", "caption_facebook": None, "caption_instagram": None, "same_caption": True, "platforms": ["instagram"], "time": day(2, "10:00"),
     "alt_text": None, "images": [], "video": {"path": "7/gggggg.mp4", "name": "clip.mp4", "size": 9000000, "kind": "mp4", "error": "סטורי: עד 60 שניות (הסרטון 74)"},
     "status": "draft", "check": {"hash": "y", "ok": False, "errors": ["סטורי: עד 60 שניות (הסרטון 74)"], "warnings": [], "at": iso(), "local": True}, "result": None, "error": None, "cancel_requested": False},
]
for p in POSTS:
    p.update(created_at=iso(), updated_at=iso(), ready_at=None)
    p.setdefault("kind", "post"); p.setdefault("video", None); p.setdefault("cta", None); p.setdefault("publish_now", False)
BOARD = {"posts": [{"date": (now + dt.timedelta(days=d)).strftime("%Y-%m-%d"), "time": t, "title": n, "image": f"organic/2026-11-15/{im}", "state": s, "warn": False, "link": None, "campaign": None}
                   for d, t, n, im, s in ((0, "08:30", "תרמוס לגיבוש", "post-thermos.jpg", "פייסבוק מתוזמן · אינסטגרם פורסם"),
                                          (2, "12:30", "unboxing מדפסת DTF", "post-coffee-kit.jpg", "פייסבוק מתוזמן · אינסטגרם בתור"),
                                          (4, "12:30", "חולצה לאירוע", "post-event-shirt.jpg", "מוכן לתזמון"))]
                  + [{"date": (now + dt.timedelta(days=1)).strftime("%Y-%m-%d"), "time": "09:00", "kind": "story", "title": "סטורי: תרמוס לגיבוש", "image": "organic/2026-11-15/story-thermos.jpg", "state": "פייסבוק בתור · אינסטגרם בתור", "warn": False, "link": None, "campaign": None}],
         "facebook_scheduled": [{"when": "שלישי 17/11 12:30", "text": "מתי התרגשתם מארגז בפעם האחרונה?"}], "instagram_queue": []}
IMG = {"1/aaaaaa.jpg": "post-brewing.jpg", "1/p-aaaaaa.jpg": "post-brewing.jpg", "1/bbbbbb.jpg": "post-backgammon.jpg", "2/p-cccccc.jpg": "post-coffee-kit.jpg", "4/p-dddddd.jpg": "post-thermos.jpg",
       "5/p-eeeeee.jpg": "story-thermos.jpg", "6/p-ffffff-cover.jpg": "story-event-shirt.jpg"}
NEXT = [10]


class H(BaseHTTPRequestHandler):
    def out(self, code, body, ctype="application/json; charset=utf-8"):
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

    def js(self, code, obj):
        self.out(code, json.dumps(obj, ensure_ascii=False).encode())

    def do_GET(self):
        u = urllib.parse.urlsplit(self.path); q = urllib.parse.parse_qs(u.query)
        if u.path == "/hub/studio.html":
            return self.out(200, (HUB / "studio.html").read_bytes(), "text/html; charset=utf-8")
        if u.path == "/api/studio":
            return self.js(200, {"posts": POSTS, "board": BOARD, "board_at": iso(), "runner": {"online": True}, "now_il": dt.datetime.now(TZ).strftime("%Y-%m-%dT%H:%M"),
                                 "limits": {"min_lead_min": 60, "max_ahead_days": 30, "max_images": 10, "caption_max": 2200, "max_video_mb": 50, "story_sec": 60, "reel_sec": 90}})
        if u.path == "/api/studio/file":
            f = ORGANIC / "2026-11-15" / IMG.get((q.get("p") or [""])[0], "post-thermos.jpg")
            return self.out(200, f.read_bytes(), "image/jpeg")
        if u.path.startswith("/organic/"):
            f = CDIR / urllib.parse.unquote(u.path.lstrip("/"))
            return self.out(200, f.read_bytes(), "image/jpeg") if f.exists() else self.js(404, {})
        self.js(404, {"error": "not found"})

    def do_POST(self):
        u = urllib.parse.urlsplit(self.path); q = urllib.parse.parse_qs(u.query)
        n = int(self.headers.get("Content-Length") or 0); raw = self.rfile.read(n)
        if u.path == "/api/studio/upload":
            p = next(x for x in POSTS if x["id"] == int(q["id"][0]))
            if raw[4:8] == b"ftyp" and raw[8:12] not in (b"heic", b"heix", b"mif1", b"heif"):
                p["video"] = {"path": f"{p['id']}/v{len(raw) % 97}.mp4", "name": q.get("name", [""])[0], "size": len(raw), "kind": "mp4"}
            else:
                p["images"].append({"path": f"{p['id']}/new{len(p['images'])}.jpg", "name": q.get("name", [""])[0]})
            return self.js(201, {"ok": True, "item": p})
        d = json.loads(raw.decode())
        if u.path == "/api/studio/image/remove":
            p = next(x for x in POSTS if x["id"] == int(d["id"]))
            if p.get("video") and p["video"]["path"] == d["path"]:
                p["video"] = None
            else:
                p["images"] = [i for i in p["images"] if i["path"] != d["path"]]
            return self.js(200, {"ok": True, "item": p})
        if u.path == "/api/studio/post":
            a = d.get("action", "save")
            if not d.get("id"):
                NEXT[0] += 1
                p = {"id": NEXT[0], "kind": "post", "video": None, "cta": None, "publish_now": False, "images": [], "status": "draft", "check": None, "result": None, "error": None, "cancel_requested": False, "created_at": iso()}
                POSTS.append(p)
            else:
                p = next((x for x in POSTS if x["id"] == int(d["id"])), None)
                if not p:
                    return self.js(404, {"error": "הפוסט לא נמצא"})
            if a == "delete":
                POSTS.remove(p); return self.js(200, {"ok": True})
            for k in ("title", "caption_facebook", "caption_instagram", "same_caption", "platforms", "time", "alt_text", "kind", "cta", "publish_now"):
                if k in d:
                    p[k] = d[k] or None if k != "same_caption" else d[k]
            p["status"] = {"save": "draft", "ready": "ready", "unready": "draft", "cancel": "cancelled"}[a]
            p["updated_at"] = iso()
            return self.js(200, {"ok": True, "item": p})
        self.js(404, {"error": "not found"})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print("studio-mock על 127.0.0.1:8772 - http://127.0.0.1:8772/hub/studio.html", flush=True)
    ThreadingHTTPServer(("127.0.0.1", 8772), H).serve_forever()
