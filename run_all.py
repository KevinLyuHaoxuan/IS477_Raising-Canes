import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STAGES = (
    "acquire",
    "checksums",
    "profile_sources",
    "clean",
    "integrate",
    "validate",
    "analyze",
)


def main():
    parser = argparse.ArgumentParser(description="Reproduce the county data curation and analysis.")
    parser.add_argument("--download", action="store_true", help="Reacquire the pinned snapshots first.")
    args = parser.parse_args()
    for stage in STAGES:
        command = [sys.executable, str(ROOT / "src" / f"{stage}.py")]
        if stage == "acquire" and args.download:
            command.append("--download")
        subprocess.run(command, cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
