#!/usr/bin/env python3
"""15-second story cut of "מהקטלוג ועד הקרטון" - local, $0.

Takes segments of the captioned picture that build.py rendered (picture + the reel's own SFX),
re-places the voice-over lines that fall inside them, and lays the music bed continuously
(start of the bed, then a short crossfade into its last bars so the final hit lands on the end card).

    python3 video/story.py --name final   # needs ~/code/madpesa-video/out/catalog-to-carton-final-picture.mp4
"""
import argparse
import json
import subprocess
from pathlib import Path

CAMPAIGN = Path(__file__).resolve().parent.parent
VIDEO_REPO = Path.home() / "code" / "madpesa-video"
WHOOSH = CAMPAIGN / "footage/audio/sfx-whoosh.wav"

# [start, end] in the full reel. Each one holds whole voice-over lines only.
SEGMENTS = [
    (0.00, 2.30),    # title - "ככה נראית הזמנה במדפסה."
    (25.10, 27.60),  # send the quote request - "ושולחים בקשה להצעת מחיר." → "הבקשה נשלחה"
    (36.90, 39.60),  # WhatsApp approval - "ורק אחרי שאישרתם, יוצאים לייצור."
    (43.00, 45.40),  # production montage - "לכל מוצר, השיטה שלו." on screen, music only
    (56.20, 57.60),  # packing - "ויוצא אליכם."
    (59.87, 63.53),  # end card - "רוצים הצעת מחיר? הכול באתר של מדפסה."
]


def run(cmd):
    subprocess.run(cmd, check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="final")
    ap.add_argument("--music-db", type=float, default=-10.0)
    args = ap.parse_args()

    picture = VIDEO_REPO / "out" / f"catalog-to-carton-{args.name}-picture.mp4"
    spec = json.loads((CAMPAIGN / "video/captions.json").read_text(encoding="utf-8"))
    vo = CAMPAIGN / spec["voiceover"]
    MUSIC = CAMPAIGN / spec["music"]
    MUSIC_TAIL_AT = spec["music_tail_at"]  # where the bed's ending starts; lines up with the end card
    # input 2 = the main take, 4.. = lines recorded separately
    sources = [spec["voiceover"]] + sorted({ln["source"] for ln in spec["lines"] if "source" in ln})

    # story timeline
    starts, t = [], 0.0
    for a, b in SEGMENTS:
        starts.append(t)
        t += b - a
    total = t

    def to_story(x):
        for (a, b), s in zip(SEGMENTS, starts):
            if a <= x < b:
                return s + (x - a)
        return None

    fc = []
    # picture + SFX per segment (tiny audio fades so the cuts don't click)
    for i, (a, b) in enumerate(SEGMENTS):
        d = b - a
        fc.append(f"[0:v]trim={a}:{b},setpts=PTS-STARTPTS[pv{i}]")
        fc.append(f"[0:a]atrim={a}:{b},asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo,"
                  f"afade=t=in:d=0.02,afade=t=out:st={d - 0.03:.3f}:d=0.03[pa{i}]")
    n = len(SEGMENTS)
    fc.append("".join(f"[pv{i}][pa{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=1[v][sfx0]")

    # whooshes on the story cuts
    cuts = starts[1:]
    fc.append(f"[3:a]aresample=48000,aformat=channel_layouts=stereo,volume=-17dB,asplit={len(cuts)}"
              + "".join(f"[w{i}]" for i in range(len(cuts))))
    for i, c in enumerate(cuts):
        ms = int(round((c - 0.38) * 1000))
        fc.append(f"[w{i}]adelay={ms}|{ms}[wd{i}]")
    fc.append("[sfx0]" + "".join(f"[wd{i}]" for i in range(len(cuts)))
              + f"amix=inputs={len(cuts) + 1}:normalize=0:duration=first,asplit=2[sfx][sfxkey]")

    # voice-over lines that sit inside the segments
    parts = []
    for i, ln in enumerate(spec["lines"]):
        at = to_story(ln["at"])
        end = to_story(ln["at"] + ln["src"][1] - ln["src"][0])
        if at is None or end is None:
            continue
        s, e = max(0.0, ln["src"][0] - 0.04), ln["src"][1] + 0.10
        ms = int(round(at * 1000))
        src_i = sources.index(ln.get("source", spec["voiceover"]))
        idx = 2 if src_i == 0 else 3 + src_i
        fc.append(f"[{idx}:a]atrim={s:.3f}:{e:.3f},asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo,"
                  f"afade=t=in:d=0.02,afade=t=out:st={e - s - 0.06:.3f}:d=0.06,adelay={ms}|{ms}[vo{i}]")
        parts.append(f"[vo{i}]")
        print(f"  {at:5.2f}s  {ln['text']}")
    fc.append(f"{''.join(parts)}amix=inputs={len(parts)}:normalize=0,apad=whole_dur={total:.3f},volume=1.6,asplit=2[vo][vokey]")

    # music: head of the bed, crossfade into its ending under the end card
    tail_start = starts[-1]
    head = tail_start + 0.15
    fc.append(f"[1:a]aresample=48000,aformat=channel_layouts=stereo,asplit=2[mh][mt]")
    fc.append(f"[mh]atrim=0:{head:.3f},asetpts=PTS-STARTPTS[mhead]")
    fc.append(f"[mt]atrim={MUSIC_TAIL_AT - 0.15:.3f},asetpts=PTS-STARTPTS[mtail]")
    fc.append(f"[mhead][mtail]acrossfade=d=0.3:c1=tri:c2=tri,atrim=0:{total:.3f},volume={args.music_db}dB,"
              f"afade=t=in:d=0.2,afade=t=out:st={total - 0.5:.3f}:d=0.5[mus]")
    fc += [
        "[mus][vokey]sidechaincompress=threshold=0.015:ratio=10:attack=15:release=350:makeup=1[m1]",
        "[sfxkey]volume=2.5[k1]",
        "[m1][k1]sidechaincompress=threshold=0.03:ratio=4:attack=5:release=220:makeup=1[mduck]",
        f"[mduck][sfx][vo]amix=inputs=3:normalize=0,atrim=0:{total:.3f}[mix]",
    ]

    base = f"catalog-to-carton-{args.name}-story15"
    tmp_v = VIDEO_REPO / "out" / f"{base}-v.mp4"
    raw = VIDEO_REPO / "out" / f"{base}-mix.wav"
    extra = []
    for src_file in sources[1:]:
        extra += ["-i", str(CAMPAIGN / src_file)]
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(picture), "-i", str(MUSIC), "-i", str(vo),
         "-i", str(WHOOSH), *extra, "-filter_complex", ";".join(fc),
         "-map", "[v]", "-c:v", "libx264", "-crf", "17", "-preset", "slow", "-pix_fmt", "yuv420p", "-r", "30", str(tmp_v),
         "-map", "[mix]", "-c:a", "pcm_s24le", "-ar", "48000", str(raw)])

    meas = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(raw), "-af", "loudnorm=I=-14:TP=-1:LRA=11:print_format=json",
                           "-f", "null", "-"], capture_output=True, text=True).stderr
    m = json.loads(meas[meas.rindex("{"):meas.rindex("}") + 1])
    ln = (f"loudnorm=I=-14:TP=-1:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
          f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    out = CAMPAIGN / "creatives" / f"{base}.mp4"
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(tmp_v), "-i", str(raw),
         "-filter_complex", f"[1:a]{ln},aresample=48000[a]", "-map", "0:v", "-map", "[a]", "-c:v", "copy",
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(out)])
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-sseof", "-1.2", "-i", str(out), "-frames:v", "1",
         "-q:v", "3", str(out.with_suffix(".jpg"))])
    lufs = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(out), "-af", "ebur128", "-f", "null", "-"],
                          capture_output=True, text=True).stderr
    i_line = [l.strip() for l in lufs.splitlines() if l.strip().startswith("I:")]
    print(f"✅ creatives/{out.name}  ({total:.2f} שנ׳)  {i_line[-1] if i_line else ''}")
    (out.with_suffix(".json")).write_text(json.dumps({
        "format": "story 1080x1920", "seconds": round(total, 2), "from": str(picture), "segments": SEGMENTS,
        "audio": "reel SFX + VO lines inside the segments + music bed (head + ending), ducked, -14 LUFS",
        "cost": "$0",
    }, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
