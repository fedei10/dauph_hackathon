"""Say a word into this machine's microphone and see what the speech coach decides.

    python -m scripts.practice_mic ماء                 # 3 s from the default microphone
    python -m scripts.practice_mic عاوني --seconds 4
    python -m scripts.practice_mic ماء --save take.ogg   # keep it: ffplay -nodisp -autoexit take.ogg
    python -m scripts.practice_mic ماء --file take.ogg   # judge a saved recording again
    python -m scripts.practice_mic ماء --device "-f pulse -i <source>"  # see: pactl list short sources

ffmpeg captures as Opus/Ogg, like a browser, then the app's own pipeline runs: ffmpeg
conversion, quality checks, Azure recognition (ar-TN), exact match, AI judge. Nothing is
stored; what Azure heard is printed only on this terminal. Run from backend/.
"""

import argparse
import asyncio
import shlex
import subprocess
import sys
from pathlib import Path

MICROPHONES = {"linux": "-f pulse -i default", "darwin": "-f avfoundation -i :0"}


def capture(seconds: float, device: str) -> bytes:
    print(f"🎙  Speak now ({seconds:g} s)…", flush=True)
    return subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", *shlex.split(device),
         "-t", str(seconds), "-ac", "1", "-c:a", "libopus", "-f", "ogg", "pipe:1"],
        capture_output=True, check=True,
    ).stdout  # fmt: skip


async def main():
    from app.core.exceptions import AppError
    from app.services import speech_practice_service as practice

    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("target", help="the word the child should say, e.g. ماء")
    p.add_argument("--seconds", type=float, default=3.0)
    p.add_argument("--file", help="judge this recording instead of the microphone")
    p.add_argument("--save", help="also write the microphone capture to this .ogg file")
    p.add_argument("--device", default=MICROPHONES.get(sys.platform), help="ffmpeg input options")
    a = p.parse_args()
    if a.file:
        if not Path(a.file).is_file():
            sys.exit(f"✗ No such recording: {a.file} (make one with --save {a.file})")
        audio = Path(a.file).read_bytes()
    elif a.device:
        audio = capture(a.seconds, a.device)
        if a.save:
            Path(a.save).write_bytes(audio)
            print(f"saved   : {a.save}")
    else:
        sys.exit("Pass --device with ffmpeg input options for this platform, or --file.")
    try:
        outcome, judge, q, heard = await practice.assess(a.target, audio)
    except AppError as e:  # e.g. Azure rate limit (429) or an unreadable file
        sys.exit(f"✗ {e.message}")
    print(f"quality : {q['seconds']} s, loudest {q['peak_db']} dBFS, clipped {q['clipped']:.1%}")
    if q["clipped"] > 0.001:
        print("          ⚠ input is clipping (distorted): lower the mic volume to ~60–70%")
    print(f"azure   : {heard or '—'}")
    print(f"outcome : {outcome}  (decided by {judge})")


if __name__ == "__main__":
    asyncio.run(main())
