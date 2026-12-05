"""Measure sequential addition and math.fsum against an exact rational reference."""

import argparse
import json
import math
import platform
import random
import tempfile
from fractions import Fraction
from pathlib import Path


def sequential_sum(values):
    total = 0.0
    for value in values:
        total += value
    return total


def run(output):
    if output.exists():
        raise ValueError(f"Use a new output directory: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        result = Path(tmp) / "result"
        raw = result / "raw"
        raw.mkdir(parents=True)
        with (result / "measurements.jsonl").open("w", encoding="utf-8") as ledger:
            for seed in range(5):
                rng = random.Random(seed)
                middle = [float(rng.randint(1, 7)) for _ in range(32)]
                for dataset, scale in (("small-scale", 16.0), ("large-scale", 2.0**54)):
                    values = [x for m in middle for x in (scale, m, -scale)]
                    reference = sum(map(Fraction.from_float, values), Fraction())
                    for method, compute in (("sequential", sequential_sum), ("fsum", math.fsum)):
                        estimate = compute(values)
                        error = float(abs(Fraction.from_float(estimate) - reference))
                        name = f"{dataset}-{method}-{seed}.json"
                        record = {
                            "inputs": values,
                            "exact_sum": str(reference),
                            "estimate": estimate,
                            "absolute_error": error,
                            "python": platform.python_version(),
                        }
                        (raw / name).write_text(json.dumps(record) + "\n", encoding="utf-8")
                        row = {
                            "dataset": dataset,
                            "split": "evaluation",
                            "condition": method,
                            "metric": "absolute_error",
                            "unit": "input-units",
                            "replicate": str(seed),
                            "value": error,
                            "kind": "measured",
                            "status": "ok",
                            "source": "raw/" + name,
                            "locator": "absolute_error",
                        }
                        ledger.write(json.dumps(row) + "\n")
        result.rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory to receive the ledger and raw records")
    args = parser.parse_args()
    try:
        run(args.output)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
