# Agent instructions for yt-director

You are working in `xKas3rddd/yt-director`, a skill and schema kit for producing Bloodshot 3D YouTube videos.

## Start here

1. Read `SKILL.md` — it defines the creative house style and the required 5-step pipeline.
2. Read `storyboard.json` — this is the **JSON Schema** (`BloodshotYouTubeStoryboard`, draft 2020-12), not a filled-in storyboard. Do not overwrite it with instance data; create concrete storyboards under `storyboards/<project-name>.json` and validate them against this schema.

## Rules

- **SI metres everywhere** for asset scales and positions (`target_scale_m`, `position_m`, `eye_m`, `target_m`).
- **Fast pacing:** shots 2.0–5.5 s; no static camera longer than 3 s; vary camera rigs and use exaggerated physical gags for abstract beats.
- **Validate JSON** before committing (`python -m json.tool` or `jsonschema`) and keep formatting consistent (2-space indent).
- **Never commit generated or downloaded binaries**: renders, audio, `.glb`/`.gltf` assets, `target/`, `assets/local/`, etc. They are ignored by `.gitignore` on purpose. Reference asset paths in storyboard JSON instead.
- **No secrets** (tokens, passwords, API keys) in any file.
- **Keep changes scoped and reversible.** Prefer working on `agent-work` (or a new feature branch) and opening a PR into `main` rather than pushing unreviewed changes straight to `main`. Never force-push or rewrite history.
- Write short, descriptive commit messages and summarize what you changed and what still needs human verification.

## Repo layout conventions

- `SKILL.md` — skill definition and pipeline rules
- `storyboard.json` — storyboard JSON Schema
- `storyboards/` — concrete storyboard instances
- `scripts/`, `src/`, `assets/` — optional future project code/assets (large or generated files stay local/ignored)
- `README.md` — human-facing overview
