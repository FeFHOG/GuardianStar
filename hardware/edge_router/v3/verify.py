import hashlib, json, pathlib
from pathlib import Path
for name, expected in json.loads(Path("manifest.json").read_text("utf8")).items():
    if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=expected:
        raise ValueError("SHA256 mismatch: "+name)
print("GuardianStar V3 archive and inputs verified")
