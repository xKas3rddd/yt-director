#!/usr/bin/env python3
"""One-shot pipeline for the 60-second blockbuster.

The repo's SKILL.md documents a Bloodshot-binary pipeline, but no Bloodshot
build is available in this environment, so the film is produced with the
in-house software renderer (src/render3d.py + src/raster.c) instead:

  1. validate the storyboard instance against the kit schema
  2. build the narration + SFX audio bed (skipped if already present)
  3. render all 1800 frames and mux the final MP4

Usage: .venv/bin/python scripts/render_video.py [--skip-validation]
Output: target/blockbuster-in-60-seconds.mp4 (1920x1080, H.264 + AAC, 60 s)
"""
import argparse
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--skip-validation", action="store_true",
                    help="skip jsonschema validation of the storyboard instance")
    args = ap.parse_args()

    py = os.path.join(ROOT, ".venv", "bin", "python")
    if not os.path.exists(py):
        py = sys.executable

    if not args.skip_validation:
        print("[1/3] validating storyboard instance against storyboard.json schema")
        subprocess.run([py, "-c", """\
import json, jsonschema, sys
schema = json.load(open('storyboard.json'))
inst = json.load(open('storyboards/blockbuster-in-60-seconds.json'))
jsonschema.validate(inst, schema)
prev, dur = 0, 0
for s in inst['shots']:
    assert s['start_ms'] == prev, s['id'] + ': shots must be contiguous'
    d = s['end_ms'] - s['start_ms']
    assert 2000 <= d <= 5500, s['id'] + ': shot duration out of house range'
    assert s['camera']['rig_type'] != 'static', s['id'] + ': no static camera'
    prev = s['end_ms']; dur = max(dur, prev)
assert dur == 60000, 'storyboard must span exactly 60 s'
print('storyboard OK: %d shots, 0..60000 ms' % len(inst['shots']))
"""], cwd=ROOT, check=True)
    else:
        print("[1/3] skipping storyboard validation")

    audio = os.path.join(ROOT, "target", "audio", "narration.wav")
    if os.path.exists(audio):
        print("[2/3] audio bed already present:", os.path.relpath(audio, ROOT))
    else:
        print("[2/3] building narration + SFX audio bed")
        subprocess.run([py, os.path.join("scripts", "build_audio.py")], cwd=ROOT, check=True)

    print("[3/3] rendering 1800 frames + muxing final MP4 (this takes ~15 min on 2 cores)")
    subprocess.run([py, os.path.join("src", "film.py"), "--render"], cwd=ROOT, check=True)
    print("DONE ->", os.path.join("target", "blockbuster-in-60-seconds.mp4"))


if __name__ == "__main__":
    main()
