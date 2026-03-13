from __future__ import annotations

from pathlib import Path
import sys

from . import extract_annotations

def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:]) if argv is None else list(argv)
    root = Path(__file__).resolve().parents[2]
    annot = root / 'data' / 'annotations.xml'
    out = root / 'extraction.json'
    # allow override via args: [annotations.xml out.json]
    if len(argv) >= 1:
        annot = Path(argv[0])
    if len(argv) >= 2:
        out = Path(argv[1])

    try:
        extract_annotations(str(annot), str(out))
        print(f"Wrote extraction to {out}")
        return 0
    except Exception as e:
        print(f"Error: {e}")
        return 2

if __name__ == '__main__':
    raise SystemExit(main())