"""Run the Thursday supply simulation and save the option comparison."""

import csv
import json
from pathlib import Path

if __package__:
    from .simulate import simulate_options
else:
    from simulate import simulate_options


def main():
    # Locate the case inputs relative to the repository root.
    root = Path(__file__).resolve().parents[3]
    with (root / "data/demo/thursday_case.json").open(encoding="utf-8") as source:
        case = json.load(source)

    # Select the pressure for the region named in the case.
    pressure_path = root / "data/processed/region_pressure.csv"
    with pressure_path.open(encoding="utf-8-sig", newline="") as source:
        for row in csv.DictReader(source):
            if int(row["system_id"]) == case["region_system_id"]:
                pressure = float(row["pressure"])
                break
        else:
            raise ValueError(f"No pressure found for system {case['region_system_id']}")

    # Save the full simulation output.
    comparison = simulate_options(case, pressure)
    output = root / "reports/option_comparison.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as destination:
        json.dump(comparison, destination, indent=2)
        destination.write("\n")

    # Print a short comparison for the terminal.
    print(f"{'Option':<15} {'Status':<18} {'P(shortage)':>12} {'Mean expired':>13} {'Cost':>8}")
    for option in comparison["options"]:
        shortage = option["p_shortage"]
        expired = option["mean_expired_total"]
        cost = option["cost"]
        shortage_text = "n/a" if shortage is None else f"{shortage:.1%}"
        expired_text = "n/a" if expired is None else f"{expired:.2f}"
        cost_text = "n/a" if cost is None else f"{cost:g}"
        print(
            f"{option['option_id']:<15} {option['status']:<18} "
            f"{shortage_text:>12} {expired_text:>13} {cost_text:>8}"
        )


if __name__ == "__main__":
    main()
