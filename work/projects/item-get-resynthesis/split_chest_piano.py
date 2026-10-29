"""Cut the opening suspense jingle from the selected treasure-chest cover."""

from pathlib import Path
import re
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[4]
SOURCE = Path(__file__).resolve().parent / "renders/chest-suspense-n070_1.wav"
OUT = ROOT / "simulation_of_boring_things/resources/sound/music/item-reveal/reveal-suspense.mp3"
DURATION = 7.6


def command(*args: str) -> subprocess.CompletedProcess[str]:
    """Run FFmpeg with captured output and fail on error."""
    return subprocess.run(args, capture_output=True, text=True, check=True)


def main() -> None:
    """Extract the complete suspense phrase, peak-set it and encode the game cue."""
    with tempfile.TemporaryDirectory() as temp:
        wav = Path(temp) / "cue.wav"
        filters = (
            "atrim=start=0:duration=7.6,asetpts=PTS-STARTPTS,"
            "pan=mono|c0=0.5*c0+0.5*c1,"
            "afade=t=in:st=0:d=0.005,afade=t=out:st=7.57:d=0.03"
        )
        command("ffmpeg", "-v", "error", "-y", "-i", str(SOURCE), "-af", filters,
                "-ar", "48000", str(wav))
        measured = command("ffmpeg", "-i", str(wav), "-af", "volumedetect", "-f", "null", "-")
        match = re.search(r"max_volume: ([\d.-]+) dB", measured.stderr)
        if match is None:
            raise RuntimeError("Could not measure the suspense cue's peak")
        gain = -6.5 - float(match.group(1))
        command("ffmpeg", "-v", "error", "-y", "-i", str(wav),
                "-af", f"volume={gain}dB", "-codec:a", "libmp3lame", "-b:a", "128k",
                str(OUT))


if __name__ == "__main__":
    main()
