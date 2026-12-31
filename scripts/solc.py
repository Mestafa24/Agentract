"""Install the pinned Linux x86-64 compiler, checking the official release hash."""
import hashlib
import sys
import urllib.request
from pathlib import Path

NAME = "solc-linux-amd64-v0.8.30+commit.73712a01"
CHECKSUM = "f3e987dc6ecebd4bd350c48edcbc320b46cf9e3109bd3fc3d88f1acaf4c428f7"
LOCATIONS = [
    "https://raw.githubusercontent.com/ethereum/solc-bin/gh-pages/linux-amd64/",
    "https://binaries.soliditylang.org/linux-amd64/",
]
dest = Path(sys.argv[1])
if dest.exists() and hashlib.sha256(dest.read_bytes()).hexdigest() == CHECKSUM:
    dest.chmod(0o755)
    sys.exit(0)
for base in LOCATIONS:
    try:
        with urllib.request.urlopen(base + NAME, timeout=90) as response:
            binary = response.read()
    except OSError as exc:
        print(f"Compiler mirror unavailable: {exc}", file=sys.stderr)
        continue
    if hashlib.sha256(binary).hexdigest() != CHECKSUM:
        raise SystemExit("Unexpected compiler checksum")
    dest.write_bytes(binary)
    dest.chmod(0o755)
    break
else:
    raise SystemExit("Neither compiler mirror responded. Check network access.")
