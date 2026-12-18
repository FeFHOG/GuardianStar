"""Replay candidate queue selection only. No broker, no side effects."""
import json
import tomllib
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parent
REGISTRY = tomllib.loads((ROOT.parent / "voice/applications.toml").read_text("utf8"))
LABELS = json.loads((ROOT / "artifacts/report.json").read_text("utf8"))["labels"]
assert set(LABELS) == set(REGISTRY) | {"UNSUPPORTED", "CLARIFY"}


def simulate(row, threshold):
    name = row["prediction"]
    if name not in REGISTRY or max(row["prob"]) < threshold:
        return None
    return (REGISTRY[name]["queue"], name)


if __name__ == "__main__":
    for tag in ("base", "lora", "reload"):
        rows = json.loads((ROOT / f"artifacts/{tag}.json").read_text("utf8"))
        for threshold in (0, 0.85):
            counts = Counter()
            for row in rows:
                target = simulate(row, threshold)
                actual = row["label"]
                if target:
                    counts["correct" if actual == target[1] else "wrong"] += 1
                    if actual not in REGISTRY:
                        counts["false_dispatch"] += 1
                elif actual in REGISTRY:
                    counts["missed"] += 1
                else:
                    counts["blocked"] += 1
            print(tag, threshold, dict(counts))
