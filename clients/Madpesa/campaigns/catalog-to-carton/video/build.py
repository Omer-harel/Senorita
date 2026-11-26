#!/usr/bin/env python3
"""Build the "מהקטלוג ועד הקרטון" campaign reel: captions, voice-over placement and the final mix.

Local only, $0. The visuals come from the Remotion project in ~/code/madpesa-video
(composition CatalogToCartonCaptioned = the reel + burned captions from captions.json).

    python3 video/build.py --name v1                # props + .srt, render, mix
    python3 video/build.py --name v1 --skip-render  # re-mix an existing render
    python3 video/build.py --name v1 --no-vo        # music + SFX only, no captions (story / site)

Mix: the reel's own SFX track stays as is; the voice-over lines are cut from the one take and
placed at their `at`; the music sits under both and ducks (sidechain) under the voice deeply and
under the SFX lightly; the whole thing is normalised to -14 LUFS, true peak -1 dB.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

CAMPAIGN = Path(__file__).resolve().parent.parent
VIDEO_REPO = Path.home() / "code" / "madpesa-video"
FPS = 30
MUSIC = CAMPAIGN / "footage/audio/music-bed-48s.mp3"


def run(cmd, **kw):
    print("→", " ".join(str(c) for c in cmd)[:240])
    subprocess.run(cmd, check=True, **kw)


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         check=True, capture_output=True, text=True).stdout
    return float(out.strip())


def srt_time(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def timeline(lines):
    """Caption start/end per line: from `at` until the line ends + a short hold (never into the next line)."""
    out = []
    for i, ln in enumerate(lines):
        start = ln["at"]
        end = start + (ln["src"][1] - ln["src"][0]) + 0.45
        if i + 1 < len(lines):
            end = min(end, lines[i + 1]["at"] - 0.1)
        end = ln.get("end", end)  # explicit caption end, e.g. at a scene cut
        out.append({"start": round(start, 2), "end": round(end, 2), "text": ln["text"], "burn": ln.get("burn", True),
                    "pos": ln.get("pos", "bottom"), **({"y": ln["y"]} if "y" in ln else {})})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True, help="output suffix, e.g. v1")
    ap.add_argument("--skip-render", action="store_true")
    ap.add_argument("--no-vo", action="store_true", help="music + SFX only, uncaptioned reel")
    ap.add_argument("--music-db", type=float, default=-10.0, help="music bed level before ducking (dB)")
    args = ap.parse_args()

    spec = json.loads((CAMPAIGN / "video/captions.json").read_text(encoding="utf-8"))
    lines = spec["lines"]
    caps = timeline(lines)
    base = f"catalog-to-carton-{args.name}" + ("-music" if args.no_vo else "")
    creatives = CAMPAIGN / "creatives"
    creatives.mkdir(exist_ok=True)

    # 1. props for Remotion + the .srt (every line, burned or not)
    props = CAMPAIGN / "video/remotion-props.json"
    props.write_text(json.dumps({"captions": [] if args.no_vo else caps}, ensure_ascii=False, indent=1), encoding="utf-8")
    if not args.no_vo:
        srt = "\n".join(f"{i}\n{srt_time(c['start'])} --> {srt_time(c['end'])}\n{c['text']}\n" for i, c in enumerate(caps, 1))
        (creatives / f"catalog-to-carton-{args.name}.he.srt").write_text(srt, encoding="utf-8")
        print(f"✅ creatives/catalog-to-carton-{args.name}.he.srt ({len(caps)} שורות)")

    # 2. render the picture (+ the reel's own SFX track)
    comp = "CatalogToCarton" if args.no_vo else "CatalogToCartonCaptioned"
    picture = VIDEO_REPO / "out" / f"{base}-picture.mp4"
    if not args.skip_render:
        cmd = ["npx", "remotion", "render", comp, str(picture), "--codec=h264", "--audio-codec=aac"]
        if not args.no_vo:
            cmd.append(f"--props={props}")
        run(cmd, cwd=VIDEO_REPO)
    if not picture.exists():
        sys.exit(f"אין רינדור: {picture}")
    total = duration(picture)

    # 3. the mix
    # SFX pass: the reel's own SFX + soft whooshes on the scene cuts (synthesised locally)
    wh = spec.get("whooshes") or {}
    whoosh = CAMPAIGN / "footage/audio/sfx-whoosh.wav"
    inputs = ["-i", str(picture), "-i", str(MUSIC), "-i", str(whoosh)]
    wh_at = wh.get("at", [])
    fc = []
    if wh_at:
        fc.append(f"[2:a]aresample=48000,aformat=channel_layouts=stereo,volume={wh.get('volume_db', -17)}dB,asplit={len(wh_at)}"
                  + "".join(f"[w{i}]" for i in range(len(wh_at))))
        for i, t in enumerate(wh_at):
            ms = max(0, int(round((t - 0.38) * 1000)))  # whoosh peaks on the cut
            fc.append(f"[w{i}]adelay={ms}|{ms}[wd{i}]")
        fc.append("[0:a]aresample=48000,aformat=channel_layouts=stereo[sfx0]")
        fc.append("[sfx0]" + "".join(f"[wd{i}]" for i in range(len(wh_at)))
                  + f"amix=inputs={len(wh_at) + 1}:normalize=0:duration=first,asplit=3[sfx][sfxkey][sfxkey2]")
    else:
        fc.append("[0:a]aresample=48000,aformat=channel_layouts=stereo,asplit=3[sfx][sfxkey][sfxkey2]")
    fc += [
        f"[1:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:{total:.3f},volume={args.music_db}dB,"
        f"afade=t=in:st=0:d=0.25,afade=t=out:st={total - 0.7:.3f}:d=0.7[mus]",
    ]
    if args.no_vo:
        fc += [
            "[sfxkey]volume=2.5[k1]",
            "[mus][k1]sidechaincompress=threshold=0.03:ratio=4:attack=5:release=220:makeup=1[mduck]",
            "[mduck][sfx]amix=inputs=2:normalize=0[mix]",
        ]
    else:
        sources = [spec["voiceover"]] + sorted({ln["source"] for ln in lines if "source" in ln})
        for src_file in sources:
            inputs += ["-i", str(CAMPAIGN / src_file)]
        parts = []
        for i, ln in enumerate(lines):
            idx = 3 + sources.index(ln.get("source", spec["voiceover"]))
            s, e = max(0.0, ln["src"][0] - 0.04), ln["src"][1] + 0.10
            ms = int(round(ln["at"] * 1000))
            fc.append(f"[{idx}:a]atrim={s:.3f}:{e:.3f},asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo,"
                      f"afade=t=in:d=0.02,afade=t=out:st={e - s - 0.06:.3f}:d=0.06,adelay={ms}|{ms}[v{i}]")
            parts.append(f"[v{i}]")
        fc += [
            f"{''.join(parts)}amix=inputs={len(parts)}:normalize=0,apad=whole_dur={total:.3f},volume=1.6,asplit=2[vo][vokey]",
            # duck under the voice (deep), then under the SFX (light, fast)
            "[mus][vokey]sidechaincompress=threshold=0.015:ratio=10:attack=15:release=350:makeup=1[m1]",
            "[sfxkey]volume=2.5[k1]",
            "[m1][k1]sidechaincompress=threshold=0.03:ratio=4:attack=5:release=220:makeup=1[mduck]",
            "[mduck][sfx][vo]amix=inputs=3:normalize=0[mix]",
        ]
    fc.append(f"[mix]atrim=0:{total:.3f}[out]")
    fc.append("[sfxkey2]anullsink")  # spare split, unused
    raw = VIDEO_REPO / "out" / f"{base}-mix.wav"
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *inputs, "-filter_complex", ";".join(fc),
         "-map", "[out]", "-c:a", "pcm_s24le", "-ar", "48000", str(raw)])

    # 4. two-pass loudness to -14 LUFS / -1 dBTP, then mux with the picture
    meas = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(raw), "-af", "loudnorm=I=-14:TP=-1:LRA=11:print_format=json",
                           "-f", "null", "-"], capture_output=True, text=True).stderr
    m = json.loads(meas[meas.rindex("{"):meas.rindex("}") + 1])
    ln = (f"loudnorm=I=-14:TP=-1:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
          f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    out = creatives / f"{base}.mp4"
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(picture), "-i", str(raw),
         "-filter_complex", f"[1:a]{ln},aresample=48000[a]", "-map", "0:v", "-map", "[a]", "-c:v", "copy",
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(out)])

    # 5. poster + loudness check
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", "45.5", "-i", str(out), "-frames:v", "1", "-q:v", "3",
         str(creatives / f"{base}.jpg")])
    lufs = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(out), "-af", "ebur128", "-f", "null", "-"],
                          capture_output=True, text=True).stderr
    integrated = [l for l in lufs.splitlines() if l.strip().startswith("I:")]
    print(f"✅ creatives/{out.name}  ({total:.2f} שנ׳)  {integrated[-1].strip() if integrated else ''}")
    (creatives / f"{base}.json").write_text(json.dumps({
        "format": "reel 1080x1920", "seconds": round(total, 2), "picture": str(picture),
        "composition": comp, "music": str(MUSIC.relative_to(CAMPAIGN)),
        "voiceover": None if args.no_vo else spec["voiceover"], "captions": None if args.no_vo else "video/captions.json",
        "mix": {"music_db": args.music_db, "duck": "sidechain under VO (10:1) and SFX (4:1)", "loudness": "-14 LUFS, TP -1"},
        "cost": "$0 edit (music 16 Runway credits, VO 319 ElevenLabs credits - already spent)",
    }, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
