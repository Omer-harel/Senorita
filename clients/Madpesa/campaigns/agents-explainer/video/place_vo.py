"""מסנכרן את הקריינות לסצנות של סרטון "הצוות" - $0, מקומי (ffmpeg).

1. גבולות השורות: אם יש ליד הטייק תמלול עם זמן לכל מילה (<טייק>.words.json, מ-creative_transcribe_audio
   של ElevenLabs) - לפי המילים, וזה המדויק. אחרת - לפי ההפסקות (silencedetect) ותכנות דינמי:
   קרוב לזמן הצפוי לפי אורך השורה, עם עדיפות להפסקה ארוכה (עובד רק כשההפסקות בין השורות ארוכות).
2. חותך כל שורה באמצע ההפסקות ושם אותה כך שהדיבור מתחיל בזמן של הסצנה שלה (start ב-team-timings.json).
   כששורה ארוכה מהסצנה - השורות שאחריה זזות קדימה.
3. כותב footage/audio/team-vo2-timed.wav ומעדכן את team-timings.json ל-source=voiceover.

    python3 clients/Madpesa/campaigns/agents-explainer/video/place_vo.py footage/audio/team-vo2-take1.mp3 [--dry]
    (נתיב הטייק יחסית לתיקיית הקמפיין; --dry מדפיס את החלוקה בלי לכתוב)
"""
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
CAMP = HERE.parent
TIMINGS = HERE / "team-timings.json"
OUT = CAMP / "footage" / "audio" / "team-vo2-timed.wav"
MIN_GAP = 0.35  # מרווח מינימלי בין סוף שורה לתחילת הבאה


def plain(s):
    return "".join(c for c in s if not unicodedata.combining(c))


def weight(line):
    """אורך צפוי של שורה: אותיות + תוספת לכל פסיק/נקודתיים/מקף/נקודה פנימית (הפסקות בתוך השורה)."""
    t = plain(line).strip()
    return len(re.sub(r"[^\w]", "", t)) + 5 * len(re.findall(r"[,:\-]|\.(?!$)", t))


def pauses(src):
    err = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(src), "-af", "silencedetect=noise=-32dB:d=0.18",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    st = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", err)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)],
                               capture_output=True, text=True).stdout)
    return list(zip(st, en + [dur] * (len(st) - len(en)))), dur


def align(src, texts):
    ps, dur = pauses(src)
    t0 = ps[0][1] if ps and ps[0][0] < 0.05 else 0.0
    t1 = ps[-1][0] if ps and ps[-1][1] >= dur - 0.05 else dur
    inner = [p for p in ps if p[0] > t0 + 0.1 and p[1] < t1 - 0.1]
    w = [weight(x) for x in texts]
    exp, c = [], 0
    for x in w[:-1]:
        c += x
        exp.append(c / sum(w))
    n, P, INF = len(texts), len(inner), float("inf")
    dp = [[INF] * P for _ in range(n - 1)]
    bk = [[None] * P for _ in range(n - 1)]
    for j, (a, b) in enumerate(inner):
        frac = ((a + b) / 2 - t0) / (t1 - t0)
        for k in range(n - 1):
            cost = ((frac - exp[k]) * 100) ** 2 - 30 * (b - a)
            if k == 0:
                dp[0][j] = cost
                continue
            for i in range(j):
                if dp[k - 1][i] + cost < dp[k][j]:
                    dp[k][j], bk[k][j] = dp[k - 1][i] + cost, i
    j = min(range(P), key=lambda x: dp[n - 2][x])
    sel = []
    for k in range(n - 2, -1, -1):
        sel.append(j)
        j = bk[k][j]
    bounds = [inner[x] for x in reversed(sel)]
    spans = list(zip([t0] + [b[1] for b in bounds], [b[0] for b in bounds] + [t1]))
    return spans, dur


def align_words(words_file, texts, dur):
    """המילים של התמלול לפי הסדר: כל שורה לוקחת את מספר המילים שלה (מקף נספר כמילה, כמו בתמלול)."""
    words = [w for w in json.loads(words_file.read_text(encoding="utf-8"))["words"] if w.get("type") == "word"]
    spans, i = [], 0
    for t in texts:
        n = len(t.split())
        chunk = words[i:i + n]
        spans.append((chunk[0]["start"], chunk[-1]["end"]))
        i += n
    assert i == len(words), f"התמלול לא תואם לתסריט: {i} מילים בתסריט, {len(words)} בתמלול"
    return spans, dur


def main():
    src = CAMP / sys.argv[1]
    T = json.loads(TIMINGS.read_text(encoding="utf-8"))
    texts = [l["text"] for l in T["lines"]]
    words_file = src.with_suffix(".words.json")
    if words_file.exists():
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)],
                                   capture_output=True, text=True).stdout)
        spans, dur = align_words(words_file, texts, dur)
        print("לפי התמלול:", words_file.name)
    else:
        spans, dur = align(src, texts)
    mids = [0.0] + [(spans[i][1] + spans[i + 1][0]) / 2 for i in range(len(spans) - 1)] + [dur]
    placed, fc, last_end = [], [], -1.0
    for i, (s, e) in enumerate(spans):
        target = max(T["lines"][i]["start"], last_end + MIN_GAP)
        a, b = mids[i], mids[i + 1]
        d = int(round((target - (s - a)) * 1000))
        fc.append(f"[0:a]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS,adelay={d}|{d}[s{i}]")
        placed.append((round(target, 2), round(target + e - s, 2)))
        last_end = target + e - s
        print(f"{i + 1:2}. {target:6.2f}-{target + e - s:6.2f} ({e - s:4.1f}ש')  {plain(texts[i])[:46]}")
    if "--dry" in sys.argv:
        return
    fc.append("".join(f"[s{i}]" for i in range(len(spans))) + f"amix=inputs={len(spans)}:normalize=0[o]")
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(src), "-filter_complex", ";".join(fc),
                    "-map", "[o]", "-ar", "44100", "-ac", "2", str(OUT)], check=True)
    for l, (s, e) in zip(T["lines"], placed):
        l["start"], l["end"] = s, e
    T["source"] = "voiceover"
    T["_הסבר"] = (f"שעון הקריינות - הזמנים האמיתיים מ-footage/audio/team-vo2-timed.wav (מתוך {sys.argv[1]}, "
                  "נמרוד, eleven_v3; כל שורה הוצבה בתחילת הסצנה שלה ע\"י place_vo.py). אחרי שינוי - build_team.py.")
    TIMINGS.write_text(json.dumps(T, ensure_ascii=False, indent=2), encoding="utf-8")
    print("✅", OUT.relative_to(CAMP), f"· סוף הדיבור {placed[-1][1]}ש'")


main()
