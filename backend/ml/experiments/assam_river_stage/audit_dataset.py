"""Command-line wrapper for the independent Assam data-quality audit."""

from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parents[3]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from data_pipeline.assam_audit import audit_dataset, main

__all__ = ["audit_dataset", "main"]

if __name__ == "__main__":
    raise SystemExit(main())
