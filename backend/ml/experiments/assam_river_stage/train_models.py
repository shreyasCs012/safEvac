"""Build separate local inference artifacts without overwriting experiment reports."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .inference import train_artifacts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    result = train_artifacts(args.input, args.output_dir)
    print(json.dumps({"output_dir": str(args.output_dir.resolve()), "dataset_sha256": result["dataset_sha256"], "models": len(result["models"])}, indent=2))


if __name__ == "__main__":
    main()
