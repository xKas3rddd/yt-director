# yt-director

A skill/prompt kit for turning a narrated audio file + word-level transcript into a fast-cut, playful 3D YouTube video rendered in **Bloodshot**.

## What's in this repo

| File | Purpose |
| --- | --- |
| `SKILL.md` | The `bloodshot-yt-director` skill: creative house style and the 5-step pipeline (discover APIs → storyboard → film → lint/verify → render/mux/QA) |
| `storyboard.json` | JSON Schema (draft 2020-12) for `BloodshotYouTubeStoryboard` — the contract for shot, asset, camera, and animation data |
| `AGENTS.md` | Rules and conventions for AI agents working in this repo |

## Working on this project

- `storyboard.json` is a **schema**, not an example storyboard. Put concrete storyboards in `storyboards/<project-name>.json`.
- Edit `SKILL.md` to change the creative rules or pipeline steps.
- Validate any JSON you add or edit: `python -m json.tool <file>.json` (or `jsonschema` against `storyboard.json`).
- Generated output is intentionally **not** tracked — see `.gitignore` (`target/`, `assets/local/`, `*.mp4`, `*.wav`, etc.).

## With Arena.ai Agent Mode

1. Open https://arena.ai/agent and enable the **GitHub** connector (sign in with GitHub OAuth).
2. Pick `xKas3rddd/yt-director` and a branch (`agent-work` is set up for experimental changes; `main` is the stable branch).
3. Prompt the agent, review changes in the diff panel, then commit / push / open a PR.

Pull your local copy back with `git pull` after the agent pushes.
