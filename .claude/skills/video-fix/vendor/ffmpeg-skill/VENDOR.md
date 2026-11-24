# Vendored: kajisho5/ffmpeg-skill

- Source: https://github.com/kajisho5/ffmpeg-skill
- Version: 4.7.1, commit `c8bc12fd57f6ddd39bb6bdf50800f9af012a2bb4` (2026-11-24)
- License: MIT (see `LICENSE`)
- Copied: `scripts/`, `LICENSE`, `package.json` only. No `SKILL.md`, on purpose: the
  upstream skill says "use whenever the user mentions a video", which would compete with
  `generate-video`. Here it runs only through `../../vf.py`, which allows three jobs.
- Audited before vendoring: no network imports, no `eval`/`exec`/`os.system`; deletions
  touch only its own temp files and outputs; refuses to overwrite a source file.

Do not edit these files. To update: re-clone, re-audit, replace the folder, update this
file and `docs/video-fix.md`.
