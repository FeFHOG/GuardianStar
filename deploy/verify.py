"""Verify the published artifacts from any working directory, offline."""
from hashlib import file_digest
from pathlib import Path
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
V3 = ROOT / "hardware/edge_router/v3"


def main():
    lines = (ROOT / "deploy/SHA256SUMS").read_text(encoding="utf-8").splitlines()
    errors = []
    for line in lines:
        expected, path = line.split("  ", 1)
        try:
            with (ROOT / path).open("rb") as stream:
                if file_digest(stream, "sha256").hexdigest() != expected:
                    errors.append(f"SHA256 mismatch: {path}")
        except OSError as exc:
            errors.append(str(exc))
    if errors:
        sys.exit("\n".join(errors))
    with ZipFile(V3 / "v3.zip") as archive:
        for model in ("q25", "q35"):
            for file in ("model.json", "trainable.safetensors"):
                name = f"{model}/{file}"
                if archive.read(name) != (V3 / "weights" / name).read_bytes():
                    sys.exit(f"Weight package mismatch: {name}")
    print(f"OK: {len(lines)} files verified. q25 and q35 match v3.zip.")


if __name__ == "__main__":
    main()
