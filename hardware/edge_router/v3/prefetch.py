"""Cache the exact upstream model used by network.py for later offline inference."""
import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=("q25", "q35"))
    args = parser.parse_args()
    from huggingface_hub import snapshot_download
    from network import BASES

    name, revision, _ = BASES[args.model]
    path = Path(__file__).resolve().parent / "weights" / args.model / "model.json"
    meta = json.loads(path.read_text(encoding="utf-8"))
    if (meta["key"], meta["base"], meta["revision"]) != (args.model, name, revision):
        raise SystemExit("Model metadata does not match the loader")
    print(snapshot_download(repo_id=name, revision=revision,
                            allow_patterns=["*.json", "*.txt", "*.safetensors",
                                            "*.model", "*.jinja", "*.tiktoken"]))


if __name__ == "__main__":
    main()
