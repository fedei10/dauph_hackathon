"""Cuts one recording of several words into the app's sound files. Needs ffmpeg.
Usage, from frontend/: python3 scripts/cut-audio.py recording.mp3 "word 1" "word 2" ...
"""
import array
import json
import math
import re
import subprocess
import sys

RATE = 44100
LEVEL = -17.5  # loudness shared by all the recordings, in dB


def run(*args, data=None):
    return subprocess.run(["ffmpeg", "-hide_banner", *args], input=data, capture_output=True, check=True)


def db(x):
    return 20 * math.log10(max(x, 1e-9) / 32768)


def pieces(file, count, length):
    """Tries several silences until the recording falls into the right number of words."""
    for noise in (-45, -42, -48, -38):
        for gap in (0.35, 0.3, 0.4, 0.25, 0.5, 0.2, 0.6):
            log = run("-i", file, "-af", f"silencedetect=n={noise}dB:d={gap}", "-f", "null", "-").stderr.decode()
            starts = [float(x) for x in re.findall(r"silence_start: ([-\d.]+)", log)]
            ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log)]
            found = [(a, b) for a, b in zip([0, *ends], [*starts, length]) if b - a > 0.06]
            if len(found) == count:
                return found
    sys.exit(f"Could not find {count} words in {file}.")


def trim(a):
    step, limit = RATE // 200, 10 ** (-52 / 20) * 32768
    loud = [i for i in range(0, len(a) - step, step) if max(abs(x) for x in a[i : i + step]) > limit]
    return a[max(0, loud[0] - int(0.05 * RATE)) : loud[-1] + step]


def level(a):
    """Average of the louder half."""
    n = RATE // 50
    v = sorted((math.sqrt(sum(x * x for x in a[i : i + n]) / n) for i in range(0, len(a) - n, n)), reverse=True)
    v = v[: max(1, len(v) // 2)]
    return db(sum(v) / len(v))


def main(file, *words):
    names = json.load(open("lib/audio-manifest.json"))
    unknown = [w for w in words if w not in names]
    if not words or unknown:
        sys.exit(f"Not in lib/audio-manifest.json: {unknown}. Run node scripts/audio-list.mjs first.")
    sound = array.array("h", run("-i", file, "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-").stdout)
    length = len(sound) / RATE
    found = pieces(file, len(words), length)
    for i, (word, (start, end)) in enumerate(zip(words, found)):
        low = max(found[i - 1][1] + 0.1 if i else 0, start - 0.06)
        high = min(found[i + 1][0] - 0.1 if i + 1 < len(found) else length, end + 0.15)
        a = trim(sound[int(low * RATE) : int(high * RATE)])
        gain = 10 ** (min(LEVEL - level(a), -1 - db(max(abs(x) for x in a))) / 20)
        fade = min(int(0.008 * RATE), len(a))
        a = array.array("h", [int(x * gain * min(1, k / fade, (len(a) - 1 - k) / fade)) for k, x in enumerate(a)])
        a.extend([0] * int(0.08 * RATE))
        out = f"public/audio/yasmin/{names[word]}.mp3"
        run("-y", "-f", "s16le", "-ar", str(RATE), "-ac", "1", "-i", "-", "-b:a", "64k", "-map_metadata", "-1", out, data=a.tobytes())
        print(word, out, f"{len(a) / RATE:.2f} s")


main(*sys.argv[1:])
