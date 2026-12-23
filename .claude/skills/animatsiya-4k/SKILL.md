---
name: animatsiya-4k
description: Make a 3D animation and render it to a real 3840x2160 MP4 in this cloud container (no GPU). Use when the user asks for a 3D animation, 3D video, 4K render, 3D logo or product loop ("3D animatsiya", "4K video"). Picks three.js or Blender and gives tested commands.
---

# 3D animation in 4K

Work in the session scratchpad. Do not add three, bpy or rendered videos to the app or the repository.

## Choose the engine (measured here: 4 CPU cores, no GPU)

| Engine | 4K cost | Use for |
|---|---|---|
| three.js + headless Chromium | about 0.44 s/frame (simple scene) | default: loops, logos, motion graphics |
| Blender Cycles (CPU) | about 90 s/frame at 24 samples | stills, short hero shots, real reflections and shadows |

Blender: 5 s at 24 fps is 120 frames, about 3 hours. Say so before starting; offer three.js or a lower
resolution. Never call an upscaled render "4K" without saying it was upscaled.

## three.js

```bash
mkdir -p "$WORK" && cd "$WORK" && npm init -y && npm i three
cp <repo>/.claude/skills/animatsiya-4k/scripts/{render.js,scene.html} .
node render.js scene.html probe.mp4 0.2 30      # 6 frames: check look and speed first
node render.js scene.html out.mp4 4 30          # seconds, fps, then optional width height
```

Scene contract: set `window.ready = true` when loaded and define `window.renderAt(t)`, `t` in 0..1.
Motion must depend only on `t` (no clock, no `Math.random` per frame); whole turns make a clean loop.
Details: skills `threejs-*`.

## Blender

```bash
python3.13 -m venv "$WORK/blender" && "$WORK/blender/bin/pip" install bpy==5.3.1   # about 1 GB
"$WORK/blender/bin/python" scene.py
```

Set `scene.render.engine = 'CYCLES'`, denoising on, `use_persistent_data = True`. Render a PNG sequence,
not a movie, so an interrupted job can resume; run it in the background; then encode with ffmpeg
(`libx264 -crf 16 -pix_fmt yuv420p`). Details: skills `blender-*`.

## Before delivery

1. Look at a contact sheet: `ffmpeg -i out.mp4 -vf "select='not(mod(n,20))',scale=640:-1,tile=3x2" -frames:v 1 sheet.png`
2. Confirm size, fps and frame count with `ffprobe`.
3. Send the MP4 with SendUserFile.
