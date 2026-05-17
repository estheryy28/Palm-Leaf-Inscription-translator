# -*- coding: utf-8 -*-
"""
Download real Tamil palm leaf manuscript scans from Internet Archive.
Items: UVSL Tamil manuscript collection (U.V. Swaminatha Iyer Library)
       - uvsl-237: Purananooru palm leaf manuscript
       - uvsl-707: Purananooru palm leaf manuscript

These are actual Tamil palm leaf JP2 scans, freely accessible.

Run:
    python download_test_images.py
"""

import os
import sys
import time
import urllib.request
import urllib.parse
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

OUTPUT_DIR = Path(os.getenv("PALMLEAF_IMAGE_DIR", "sample_images_highres"))
OUTPUT_DIR.mkdir(exist_ok=True)
IMAGE_WIDTH = int(os.getenv("PALMLEAF_IMG_WIDTH", "2048"))

HEADERS = {
    "User-Agent": "Antigravity-PalmLeaf-OCR/1.0 (Research)"
}

# Real Tamil palm leaf manuscript items on Internet Archive
# UVSL = U.V. Swaminatha Iyer Library — Tamil palm leaf scans
# The _jp2.zip contains individual page scans, accessible via IA book reader
ITEMS = [
    {
        "id": "uvsl-237",
        "name": "UVSL-237 Purananooru (Tamil palm leaf)",
        "pages": [1, 5, 10, 15, 20, 25]  # page numbers to download
    },
    {
        "id": "uvsl-707",
        "name": "UVSL-707 Purananooru (Tamil palm leaf)",
        "pages": [1, 3, 6, 10, 15]
    },
]


def build_ia_page_url(item_id, page_num):
    """
    Internet Archive book reader image URL.
    Format: https://archive.org/download/{id}/page/n{page}_w{width}.jpg
    """
    return f"https://archive.org/download/{item_id}/page/n{page_num}_w{IMAGE_WIDTH}.jpg"


def download_file(url, dest_path, desc):
    print(f"  -> {desc}")
    print(f"     {url}")
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=30) as response:
            data = response.read()
        if len(data) < 5000:
            print(f"     Too small ({len(data)} bytes) — page may not exist.\n")
            return False
        with open(dest_path, "wb") as f:
            f.write(data)
        print(f"     OK  {dest_path.name}  ({len(data)/1024:.0f} KB)\n")
        return True
    except urllib.error.HTTPError as e:
        print(f"     HTTP {e.code} error\n")
        if dest_path.exists():
            dest_path.unlink()
        return False
    except Exception as e:
        print(f"     Error: {e}\n")
        if dest_path.exists():
            dest_path.unlink()
        return False


def main():
    print("=" * 62)
    print("  Antigravity Palm Leaf - Test Image Downloader")
    print("  Source: Internet Archive — UVSL Tamil Manuscript Collection")
    print("  (U.V. Swaminatha Iyer Library, Tamil palm leaf scans)")
    print("=" * 62)
    print(f"  Saving to: {OUTPUT_DIR.resolve()}\n")

    success, failed = 0, 0
    idx = 1

    for item in ITEMS:
        print(f"  Item: {item['name']}\n")
        for page in item["pages"]:
            filename = f"palm_leaf_{idx:02d}.jpg"
            dest = OUTPUT_DIR / filename

            if dest.exists() and dest.stat().st_size > 5000:
                print(f"  SKIP  {filename} already exists.\n")
                success += 1
                idx += 1
                continue

            url = build_ia_page_url(item["id"], page)
            desc = f"{item['name']} — page {page}"

            if download_file(url, dest, desc):
                success += 1
            else:
                failed += 1

            idx += 1
            time.sleep(1.5)  # be polite

    print("=" * 62)
    total = sum(len(i["pages"]) for i in ITEMS)
    print(f"  Done: {success} downloaded  |  {failed} failed  |  {total} total")
    print(f"  Folder: {OUTPUT_DIR.resolve()}")
    print("=" * 62)
    print(f"\n  Upload images at: http://localhost:8000\n")

    # List what we have
    files = sorted(OUTPUT_DIR.glob("palm_leaf_*.jpg"))
    if files:
        print(f"  Files in {OUTPUT_DIR.name}/:")
        for f in files:
            print(f"    {f.name}  ({f.stat().st_size / 1024:.0f} KB)")
        print()


if __name__ == "__main__":
    main()
