"""Command-line wrapper for the Assam river-stage research experiment."""

from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parents[3]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from ml.experiments.assam_river_stage.assam_experiment import main

if __name__ == "__main__":
    raise SystemExit(main())
