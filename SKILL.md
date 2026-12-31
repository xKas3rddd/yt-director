---
name: bloodshot-yt-director
description: Turn a narrated audio file + transcript into a fast-cut, playful 3D YouTube video rendered in Bloodshot using mixed-style glTF free assets (Sketchfab, Poly Haven, BlendKit, CGTrader, FreeGameAssets).
---

# Bloodshot YouTube Director

## Goal
Take an input narration audio file and its word-level transcript, build a snappy, self-aware 3D storyboard (`storyboard.json`), assemble the scenes in Bloodshot with mixed 3D assets and energetic camera cuts, verify every shot via Bloodshot's CPU linter and still renders, and output a final MP4 synced to the narration.

## Creative Rules (Playful House Style)
- **Never take it too seriously.** Deliberately juxtapose styles (e.g., a hyper-realistic statue next to a low-poly duck) when it heightens the narration's humor.
- **Fast pacing:** Keep shots between **2.0 s and 5.5 s**. Never hold a static camera for more than 3 seconds.
- **Camera variety:** Alternate between wide establishing shots, tight prop close-ups (`0.050–0.085 m` focal length), Dutch tilts, crash zooms, and whip pans on beat transitions.
- **Visual gags over literalism:** Whenever the narrator mentions an abstract concept or punchline, stage it with an exaggerated physical gag (`slam_in`, `scale_pop`, `yeet_out`, `spring` overshoot) or Bloodshot kinetic type (`TextReveal`).
- **SI metres everywhere:** Normalize every imported `.glb` / `.gltf` model so `1.0 = 1 m` before placing it, ensuring lights, shadows, and camera focal distances behave consistently.

## Pipeline Steps

### Step 1: Discover Bloodshot APIs First
Before writing code, query the local repo so you never hallucinate outdated Bloodshot syntax:
- Run `./scripts/bloodshot list --names` and `./scripts/bloodshot probe --json` to inspect available films and live limits.
- Run `./scripts/bloodshot catalog "<Symbol>" --limit 3 --json` whenever you need signatures for `BeatGrid`, `Seq`, `Camera3D`, `CameraRig`, `TextReveal`, `Scene3D.area_light`, or `glTF` loading.

### Step 2: Build `storyboard.json`
1. Transcribe the input audio with word-level timestamps (using Whisper or equivalent).
2. Break the transcript into short beats (2–5.5 s each) and emit a valid `storyboard.json` matching the project schema.
3. For each shot, pick 1–4 visual assets:
   - **Automated primary sources:** Sketchfab and Poly Haven (prefer `.glb`/`.gltf`).
   - **Secondary sources:** CGTrader, BlendKit, FreeGameAssets — look for pre-downloaded/converted `.glb` files in `./assets/local/`. If an asset is `.blend`/`.fbx`/`.obj`, convert it to `.glb` first or swap in a procedural Bloodshot prop (`Mesh3D`).
   - Log every asset's target scale in metres (`target_scale_m`).

### Step 3: Write the Bloodshot Film
1. Scaffold the film inside `src/examples/flagship/<project_name>/`.
2. Wire the shot timeline onto Bloodshot's **`BeatGrid`** and **`Seq`** so cuts, camera switches, springs, and `TextReveal` captions snap cleanly to narration beats.
3. Use proper 3-point lighting for every set (`Scene3D.area_light` / `softbox` key, fill or negative `bounce_card`, and rim `silk`, plus `Environment3D` HDRI) and apply `CinemaGrade.studio_neutral()` so highlights do not clip through AgX.
4. Keep camera shots crisp using `Camera3D.photograph(eye, target, focus, sensor_height, focal, stop)` with `focus_distance` locked on the hero asset edge.

### Step 4: Verify & Lint (Mandatory Before Rendering)
1. Build and run the CPU checker:
   `./scripts/bloodshot verify <project_name>`
2. Run the linter across the full frame range:
   `./target/<project_name> --lint --json`
   Fix every reported defect (floating props, off-scale assets, flat lighting, collisions) until the output reaches **`CLEAN`**.
3. Inspect key frames using `--dump-layout f<frame> --json` and render preview stills:
   `./target/<project_name> --stills target/pass --at f0,f60,f120`
   (Generate a contact strip with `./scripts/bloodshot sheet` to inspect camera variety and framing across shots.)

### Step 5: Render, Mux & QA
1. Render the video:
   `./scripts/bloodshot render target/cut.mp4`
2. If the narration track is separate, mux it cleanly onto `target/cut.mp4` with FFmpeg (`-c:v copy -c:a aac -shortest`).
3. Run `./scripts/bloodshot qa` and report:
   - Which shots passed `CLEAN`
   - Any assets that fell back to procedural `Mesh3D` shapes
   - Exact output path and duration