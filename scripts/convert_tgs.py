"""Convert Telegram gift .tgs files into Lottie JSON for the Vue frontend.

.tgs is gzip-compressed Lottie JSON. This script decompresses every file from
the source folder, writes `<slug>.json` into `frontend/public/assets/animations`,
and copies the original `.tgs` next to it for archival.
"""

from __future__ import annotations

import gzip
import json
import re
import shutil
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = Path(r"C:\Users\илюша моноси\Downloads\__Gifts_эмодзи")
DST = ROOT / "frontend" / "public" / "assets" / "animations"


def slugify(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).strip().lower()
    value = re.sub(r"[^\w\-]+", "-", value, flags=re.UNICODE)
    return value.strip("-") or "gift"


def main() -> int:
    if not SRC.is_dir():
        print(f"source not found: {SRC}", file=sys.stderr)
        return 1
    DST.mkdir(parents=True, exist_ok=True)
    converted = 0
    copied = 0
    for path in sorted(SRC.glob("*.tgs")):
        raw = gzip.decompress(path.read_bytes())
        data = json.loads(raw)
        slug = slugify(path.stem)
        target = DST / f"{slug}.json"
        target.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        shutil.copy2(path, DST / path.name)
        converted += 1
        copied += 1
        print(f"{path.name} -> {target.name}")
    print(f"converted={converted} copied_tgs={copied} -> {DST}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
