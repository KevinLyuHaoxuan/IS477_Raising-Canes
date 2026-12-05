import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
MANIFEST = ROOT / "data" / "source_manifest.json"
REPORT = ROOT / "outputs" / "provenance" / "checksums.csv"


def read_manifest():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def get_sha256(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def verify(path, expected):
    if not path.is_file():
        raise FileNotFoundError(f"{path.name} is missing. Run python run_all.py --download.")
    digest = get_sha256(path)
    size = path.stat().st_size
    if digest != expected["sha256"] or size != expected["size_bytes"]:
        raise ValueError(f"Integrity check failed for {path.name}: received {size} bytes with SHA-256 "
                         f"{digest}; expected {expected['size_bytes']} bytes with SHA-256 "
                         f"{expected['sha256']}.")
    return {"file": path.name, "size_bytes": size, "sha256": digest}


def main():
    rows = [verify(RAW / name, expected) for name, expected in read_manifest().items()]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    with REPORT.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=["file", "size_bytes", "sha256"], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Verified SHA-256 for {len(rows)} inputs.")


if __name__ == "__main__":
    main()
