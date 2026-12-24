"""Check that a local copy of the real dataset is the one the project was built on.

    python data/verify_raw.py [path]    default: data/raw/ai_jobs_market_2025_2026.csv
    python data/verify_raw.py --fetch   download it first, unless a file is already there

The file is not in the repository (data/README.md says why). The expected SHA-256, size and row
count were measured on the file used by the original project.
"""

import hashlib
import http.client
import sys
import urllib.request
from pathlib import Path

DEFAULT = Path(__file__).parent / "raw" / "ai_jobs_market_2025_2026.csv"
# Public download of Kaggle: no account, no token.
URL = (
    "https://www.kaggle.com/api/v1/datasets/download/"
    "alitaqishah/ai-jobs-market-2025-2026-salaries/ai_jobs_market_2025_2026.csv"
)
SHA256 = "6ae7bc7bf724250cd8c977f86b620128318070a23cb0b17340e58d2321f7864e"
BYTES = 383_900
LINES = 1_501  # header + 1500 offers


def problems_of(data: bytes) -> list[str]:
    digest = hashlib.sha256(data).hexdigest()
    lines = data.count(b"\n")
    problems = []
    if digest != SHA256:
        problems.append(f"SHA-256 is {digest}, expected {SHA256}")
    if len(data) != BYTES or lines != LINES:
        problems.append(f"{len(data)} bytes and {lines} lines, expected {BYTES} and {LINES}")
    return problems


def check(path: Path) -> int:
    if not path.is_file():
        print(f"{path}: not found, run: task data:raw:fetch", file=sys.stderr)
        return 1
    problems = problems_of(path.read_bytes())
    for problem in problems:
        print(f"{path}: {problem}", file=sys.stderr)
    if not problems:
        print(f"{path}: OK ({BYTES} bytes, {LINES} lines, SHA-256 matches)")
    return 1 if problems else 0


def fetch(path: Path, url: str = URL) -> int:
    """Write the file only when its content is the expected one. Never replace a file."""
    if path.exists():
        return check(path)
    try:
        with urllib.request.urlopen(url, timeout=60) as response:
            data = response.read(BYTES + 1)
    except (OSError, http.client.HTTPException) as error:
        print(f"{url}: {error}. See data/README.md for the other ways.", file=sys.stderr)
        return 1
    problems = problems_of(data)
    if problems:
        print(f"{url}: refused, {problems[0]}", file=sys.stderr)
        return 1
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".partial")
    partial.write_bytes(data)
    partial.replace(path)  # an interrupted write never leaves a truncated file under the real name
    return check(path)


def main(argv: list[str]) -> int:
    if argv[1:] == ["--fetch"]:
        return fetch(DEFAULT)
    return check(Path(argv[1]) if len(argv) > 1 else DEFAULT)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
