"""רישום הלקוחות של המכונה - מקור אחד לכל הכלים, הדפים והשרת.

כל לקוח = תיקייה ב-clients/ (בלי _ בהתחלה) עם client.json:
  slug   - מזהה לכתובות ול-Supabase (madpesa, liraz-swisa). בלי רווחים.
  name   - שם תצוגה בעברית.
  meta   - {"env": "default"} = משתמש במפתחות Meta שב-.env (היום: רק מדפסה).
           null = אין חיבור Meta: הכלים הנעולים לא מתזמנים ולא מעלים עבורו.
תיקייה בלי client.json עדיין נחשבת לקוח, עם slug שנגזר מהשם ו-meta=null (הכי בטוח).
"""
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CLIENTS_DIR = REPO_ROOT / "clients"
DEFAULT_SLUG = "madpesa"   # שורות ישנות ב-Supabase ובקשות בלי client - שייכות למדפסה


def slugify(name):
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s or "client"


class Client:
    def __init__(self, path, data):
        self.dir = path
        self.dirname = path.name
        self.data = data
        self.slug = data.get("slug") or slugify(path.name)
        self.name = data.get("name") or path.name
        self.title = data.get("title") or self.name
        self.eyebrow = data.get("eyebrow") or path.name.upper()
        self.tagline = data.get("tagline") or ""
        self.handle = data.get("handle") or self.slug
        self.links = data.get("links") or []
        self.meta = data.get("meta")

    @property
    def has_meta(self):
        return bool(self.meta)

    @property
    def hub_dir(self):
        return self.dir / "hub"

    @property
    def url(self):
        """כתובת השער של הלקוח באתר המכונה."""
        return f"/c/{self.slug}/"

    def __repr__(self):
        return f"Client({self.slug!r}, {self.dirname!r})"


def _load(path):
    f = path / "client.json"
    data = {}
    if f.is_file():
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except ValueError as e:
            sys.exit(f"client.json לא תקין ב-{path.name}: {e}")
    return Client(path, data)


def all_clients():
    """כל הלקוחות, מדפסה ראשונה ואז לפי שם התיקייה (סדר קבוע)."""
    if not CLIENTS_DIR.is_dir():
        return []
    out = [_load(p) for p in sorted(CLIENTS_DIR.iterdir())
           if p.is_dir() and not p.name.startswith((".", "_"))]
    out.sort(key=lambda c: (c.slug != DEFAULT_SLUG, c.dirname.lower()))
    return out


def by_slug(slug):
    for c in all_clients():
        if c.slug == slug:
            return c
    return None


def by_dir(path):
    """לקוח לפי נתיב (תיקיית הלקוח או כל קובץ בתוכה)."""
    p = Path(path).resolve()
    for c in all_clients():
        d = c.dir.resolve()
        if p == d or d in p.parents:
            return c
    return None


def resolve(arg=None, default=None):
    """לקוח לפי שם תיקייה או slug. arg ריק: default (slug), או הלקוח היחיד אם יש רק אחד.
    לא נמצא / לא חד-משמעי - יוצא עם הודעה בעברית (חוק הניתוב: לא מנחשים)."""
    clients = all_clients()
    if arg:
        for c in clients:
            if arg in (c.slug, c.dirname) or arg.lower() == c.dirname.lower():
                return c
        sys.exit(f"לא מצאתי לקוח '{arg}'. יש: " + ", ".join(f"{c.slug} ({c.dirname})" for c in clients))
    if default:
        c = by_slug(default)
        if c:
            return c
    if len(clients) == 1:
        return clients[0]
    sys.exit("יש כמה לקוחות - צריך לציין לקוח (--client). יש: " + ", ".join(c.slug for c in clients))


def slug_of_row(row):
    """הלקוח של שורה מ-Supabase (שורות מלפני עמודת client - מדפסה)."""
    return (row or {}).get("client") or DEFAULT_SLUG


if __name__ == "__main__":
    for c in all_clients():
        print(f"{c.slug:14} {c.dirname:16} meta={'כן' if c.has_meta else 'לא'}  {c.name}")
