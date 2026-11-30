"""Write one pressure score per region to the processed data directory."""

import sys
from pathlib import Path

import pandas as pd

# Resolve paths from the repository so the script can run from any directory.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from careloop.evidence.pressure import pressure_index


def main():
    # Read the cleaned data and calculate the regional pressure scores.
    processed = ROOT / "data" / "processed"
    data = pd.read_csv(processed / "cleaned_region_by_quarter.csv", encoding="utf-8-sig")
    pressure = pressure_index(data)

    # Save the requested columns without a pandas index.
    pressure.to_csv(processed / "region_pressure.csv", index=False)


if __name__ == "__main__":
    main()
