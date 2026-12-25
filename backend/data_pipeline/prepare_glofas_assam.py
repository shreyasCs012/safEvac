"""Download and clip JRC CEMS-GloFAS RP100 GeoTIFF for the Assam corridor."""

from __future__ import annotations

import argparse
import sys
import urllib.request
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.flood_hazard import (
    DEFAULT_META_PATH,
    DEFAULT_NPZ_PATH,
    DEFAULT_RAW_TIF_PATH,
    extract_assam_from_geotiff,
)

GLOFAS_RP100_URL = (
    "https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/CEMS-GLOFAS/"
    "flood_hazard/RP100/ID200_N30_E90_RP100_depth_reclass.tif"
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tif", type=Path, default=DEFAULT_RAW_TIF_PATH)
    parser.add_argument("--npz", type=Path, default=DEFAULT_NPZ_PATH)
    parser.add_argument("--meta", type=Path, default=DEFAULT_META_PATH)
    parser.add_argument("--url", default=GLOFAS_RP100_URL)
    args = parser.parse_args()

    if not args.tif.is_file():
        args.tif.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(args.url, headers={"User-Agent": "safEvac-research/0.1"})
        with urllib.request.urlopen(req, timeout=120) as response:
            args.tif.write_bytes(response.read())

    sub, meta = extract_assam_from_geotiff(args.tif, args.npz, args.meta)
    print(f"Saved {args.npz} shape={sub.shape} bounds={meta['bounds']}")


if __name__ == "__main__":
    main()
