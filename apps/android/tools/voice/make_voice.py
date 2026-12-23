#!/usr/bin/env python3
"""Cuts one ElevenLabs recording into the words the buttons say.

    python3 tools/voice/make_voice.py recording.mp3 uz

Needs ffmpeg. Writes app/src/main/assets/voice/<language>/<cue>.ogg, and writes nothing at all when the number of phrases
found is not the number expected: a wrong word on a button is worse than none.
"""
import json
import pathlib
import re
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).parent
ASSETS = HERE.parents[1] / "app/src/main/assets/voice"
SILENCE_DB = -40
# A pause inside "Kuzatuvga qo'shildi" is far shorter than the long pause between two phrases
PAUSES = (0.6, 0.5, 0.45, 0.4, 0.35, 0.7, 0.8, 0.3)
MARGIN = 0.04


def run(*command):
    return subprocess.run(command, capture_output=True, text=True, check=True).stderr


def phrases(source, pause):
    log = run("ffmpeg", "-hide_banner", "-nostats", "-i", source, "-af", f"silencedetect=noise={SILENCE_DB}dB:d={pause}", "-f", "null", "-")
    hours, minutes, seconds = re.search(r"Duration: (\d+):(\d+):([\d.]+)", log).groups()
    total = int(hours) * 3600 + int(minutes) * 60 + float(seconds)
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", log)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log)]
    speech, position = [], 0.0
    for start, end in zip(starts, ends + [total]):
        if start - position > 0.1:
            speech.append((position, start))
        position = end
    if total - position > 0.1 and len(starts) == len(ends):
        speech.append((position, total))
    return speech


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    source, language = sys.argv[1:]
    plan = json.loads((HERE / "phrases.json").read_text(encoding="utf-8"))
    cues, words = plan["cues"], plan.get(language)
    if not isinstance(words, list) or len(words) != len(cues):
        sys.exit(f"No complete list of phrases for '{language}'")
    found = next((parts for parts in (phrases(source, pause) for pause in PAUSES) if len(parts) == len(cues)), None)
    if found is None:
        sys.exit(f"Expected {len(cues)} phrases, found {[len(phrases(source, pause)) for pause in PAUSES]}. Nothing was written.")
    folder = ASSETS / language
    with tempfile.TemporaryDirectory() as temporary:
        for cue, (start, end) in zip(cues, found):
            start, end = max(0.0, start - MARGIN), end + MARGIN
            length = end - start
            shape = f"afade=t=in:d=0.02,afade=t=out:st={max(0.0, length - 0.05):.3f}:d=0.05,loudnorm=I=-18:TP=-2:LRA=7"
            run("ffmpeg", "-hide_banner", "-y", "-ss", f"{start:.3f}", "-t", f"{length:.3f}", "-i", source, "-af", shape, "-ac", "1", "-ar", "44100",
                "-map_metadata", "-1", "-c:a", "libvorbis", "-q:a", "3", f"{temporary}/{cue}.ogg")
        folder.mkdir(parents=True, exist_ok=True)
        for cue in cues:
            (folder / f"{cue}.ogg").write_bytes(pathlib.Path(temporary, f"{cue}.ogg").read_bytes())
    for cue, word, (start, end) in zip(cues, words, found):
        print(f"{cue:15} {end - start:4.1f} s  {word}")


if __name__ == "__main__":
    main()
