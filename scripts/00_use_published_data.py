"""Shortcut: start from the published hourly table instead of downloading everything (steps 1-4 take about an hour
because of the data providers' rate limits).

    python scripts/00_use_published_data.py            # unpack data/published/ -> data/processed/master_hourly.csv
    python scripts/00_use_published_data.py --create   # (maintainer) pack the current table into data/published/

After unpacking, steps 5-12 can be run directly.
"""
import argparse
import gzip
import shutil

from wdpt import config

PUBLISHED = config.ROOT / "data" / "published" / "master_hourly.csv.gz"
TABLE = config.DATA_PROCESSED / "master_hourly.csv"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--create", action="store_true")
    if parser.parse_args().create:
        PUBLISHED.parent.mkdir(parents=True, exist_ok=True)
        with open(TABLE, "rb") as src, gzip.GzipFile(PUBLISHED, "wb", compresslevel=9, mtime=0) as dst:
            shutil.copyfileobj(src, dst)
        print(f"Packed {TABLE.relative_to(config.ROOT)} -> {PUBLISHED.relative_to(config.ROOT)}")
        return
    TABLE.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(PUBLISHED, "rb") as src, open(TABLE, "wb") as dst:
        shutil.copyfileobj(src, dst)
    print(f"Unpacked {PUBLISHED.relative_to(config.ROOT)} -> {TABLE.relative_to(config.ROOT)}")


if __name__ == "__main__":
    main()
