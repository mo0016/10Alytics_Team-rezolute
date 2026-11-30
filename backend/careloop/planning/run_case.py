"""Run the Thursday supply simulation and save the comparison."""

import json
from pathlib import Path

if __package__:
    from .simulate import simulate_options
else:
    from simulate import simulate_options


def main():
    # Read the fixed case and write the complete report.
    root = Path(__file__).resolve().parents[3]
    case = json.loads((root / "data/demo/thursday_case.json").read_text(encoding="utf-8"))
    report = simulate_options(case)
    output = root / "reports/option_comparison.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    # Print the key comparisons and label the expiry columns.
    print(f"{'Option':<15} {'Supply status':<18} {'Gap':>5} {'Shortage':>9} "
          f"{'Incurred':>9} {'Quoted':>7} {'Total':>7} {'Expiry A':>9} {'Expiry B':>9}")
    for row in report["options"]:
        risk = row["p_shortage"]
        values = [
            row["fixed_booking_gap"], "n/a" if risk is None else f"{risk:.0%}",
            row["supply_cost_incurred"], row["supply_cost_quoted"],
            row["total_cost_if_session_runs"], row["projected_expired_at_A"],
            row["projected_expired_at_B"],
        ]
        cells = ["n/a" if value is None else str(value) for value in values]
        print(f"{row['option_id']:<15} {row['supply_status']:<18} "
              f"{cells[0]:>5} {cells[1]:>9} {cells[2]:>9} {cells[3]:>7} "
              f"{cells[4]:>7} {cells[5]:>9} {cells[6]:>9}")
    print("Expiry: " + report["expiry_note"])


if __name__ == "__main__":
    main()
