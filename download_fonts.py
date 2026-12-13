"""Downloads the Noto fonts used in PDF files (SIL Open Font License). Run at build time."""
import sys
import urllib.request
from pathlib import Path

BASE = "https://raw.githubusercontent.com/notofonts/noto-fonts/main/hinted/ttf"
FONTS = {
    "NotoSans-Regular.ttf": "NotoSans",
    "NotoSans-Bold.ttf": "NotoSans",
    "NotoSansBengali-Regular.ttf": "NotoSansBengali",
    "NotoSansBengali-Bold.ttf": "NotoSansBengali",
}


def main() -> int:
    target = Path(__file__).resolve().parent / "fonts"
    target.mkdir(exist_ok=True)
    failed = 0
    for name, family in FONTS.items():
        path = target / name
        if path.exists() and path.stat().st_size > 10_000:
            continue
        try:
            with urllib.request.urlopen(f"{BASE}/{family}/{name}", timeout=60) as response:
                data = response.read()
            if data[:4] not in (b"\x00\x01\x00\x00", b"true"):
                raise ValueError("downloaded data is not a TrueType font")
            path.write_bytes(data)
            print("downloaded", name)
        except Exception as exc:
            failed += 1
            print(f"FAILED {name}: {exc}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
