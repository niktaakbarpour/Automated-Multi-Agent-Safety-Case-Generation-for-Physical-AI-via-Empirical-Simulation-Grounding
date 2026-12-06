"""Build the flat file layout used for the final Zenodo upload."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from scripts.zenodo_flat_package import FLAT_CONFIG, build_flat_upload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="verified original 60-file dataset directory")
    parser.add_argument("--output", type=Path, required=True, help="new flat Zenodo upload directory")
    parser.add_argument("--config", type=Path, default=FLAT_CONFIG, help="write upload manifest/config here")
    args = parser.parse_args(argv)
    try:
        config = build_flat_upload(args.source, args.output, output_config_path=args.config)
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"PASS: created {config['record_file_count']} upload files ({config['total_bytes']} bytes)")
    print(f"PASS: flat upload configuration written to {args.config}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
