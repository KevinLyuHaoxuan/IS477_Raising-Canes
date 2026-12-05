import argparse
import csv
import io
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from checksums import RAW, read_manifest, verify


def places_export(data):
    """Convert the API CSV's display formatting to the archived GIS export."""
    records = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""))
    headers = next(records)
    population_cols = [headers.index(name) for name in ("TotalPopulation", "TotalPop18plus")]

    def quote(value):
        return '"' + value.replace('"', '""') + '"' if value else ""

    lines = [",".join(map(quote, headers))]
    for row in records:
        for i in population_cols:
            if row[i]:
                row[i] = f"{int(row[i].replace(',', '')):,}"
        lines.append(",".join(map(quote, row)))
    return ("\n".join(lines) + "\n").encode("utf-8")


def download_sources(manifest, names):
    RAW.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=RAW) as folder:
        staging = Path(folder)
        for name in names:
            expected = manifest[name]
            target = staging / name
            subprocess.run(
                ["curl", "--fail", "--silent", "--show-error", "--location", "--retry", "2",
                 "--max-time", "60", "--output", str(target), expected["url"]],
                check=True,
            )
            if name.endswith(".csv"):
                content = target.read_bytes().replace(b"\r\n", b"\n")
                if name == "places_county_2024.csv":
                    content = places_export(content)
                target.write_bytes(content)
            verify(target, expected)
        for name in names:
            (staging / name).replace(RAW / name)


def main():
    parser = argparse.ArgumentParser(description="Stage the three pinned input snapshots.")
    parser.add_argument("--download", action="store_true", help="Retrieve all three from their publishers.")
    args = parser.parse_args()
    manifest = read_manifest()
    names = [name for name in manifest if args.download or not (RAW / name).exists()]
    if names:
        download_sources(manifest, names)
        print(f"Downloaded and verified {len(names)} source files.")
    else:
        print("Using the three source snapshots bundled with the repository.")


if __name__ == "__main__":
    main()
