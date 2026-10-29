"""Make the game's timed skimmer cues from the selected piano-cover resynthesis."""

from pathlib import Path
import re
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[4]
GAME = ROOT / "simulation_of_boring_things"
RENDERS = Path(__file__).resolve().parent / "renders"
SUSPENSE_SOURCE = RENDERS / "piano-cover-suspense-n070_1.wav"
FANFARE_SOURCE = RENDERS / "piano-cover-n050_1.wav"
OUT = GAME / "resources/sound/music/item-reveal"


def command(*args: str) -> subprocess.CompletedProcess[str]:
    """Run FFmpeg with captured output and fail on an error."""
    return subprocess.run(args, capture_output=True, text=True, check=True)


def make_cue(name: str, source: Path, source_filter: str, duration: float) -> None:
    """Cut, fade, peak-set and encode one mono MP3 of exact game duration."""
    with tempfile.TemporaryDirectory() as temp:
        wav = Path(temp) / "cue.wav"
        filters = (
            f"{source_filter},asetpts=PTS-STARTPTS,"
            "pan=mono|c0=0.5*c0+0.5*c1,"
            f"apad=pad_dur={duration},atrim=duration={duration},"
            f"afade=t=in:st=0:d=0.005,afade=t=out:st={duration - 0.03}:d=0.03"
        )
        command("ffmpeg", "-v", "error", "-y", "-i", str(source), "-af", filters,
                "-ar", "48000", str(wav))
        measured = command("ffmpeg", "-i", str(wav), "-af", "volumedetect", "-f", "null", "-")
        match = re.search(r"max_volume: ([\d.-]+) dB", measured.stderr)
        if match is None:
            raise RuntimeError(f"Could not measure peak for {name}")
        gain = -6.5 - float(match.group(1))
        command("ffmpeg", "-v", "error", "-y", "-i", str(wav),
                "-af", f"volume={gain}dB", "-codec:a", "libmp3lame", "-b:a", "128k",
                str(OUT / f"{name}.mp3"))


if __name__ == "__main__":
    make_cue("reveal-suspense", SUSPENSE_SOURCE, "atrim=start=8.13:duration=1.10", 1.10)
    make_cue("reveal-fanfare", FANFARE_SOURCE, "atrim=start=10.60:end=13.99,atempo=1.356", 2.5)
