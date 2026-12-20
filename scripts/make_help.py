"""Print the Makefile targets documented with a trailing `## description` comment.

Used by `make help`. Written in Python instead of grep/awk so it also works
when GNU make runs recipes with cmd.exe on Windows.
"""

import re
import sys
from pathlib import Path

TARGET_PATTERN = re.compile(r"^([a-zA-Z0-9_-]+):.*?## (.+)$", re.MULTILINE)


def main(makefile: str) -> None:
    text = Path(makefile).read_text(encoding="utf-8")
    print("Usage: make <target>\n")
    for target, description in TARGET_PATTERN.findall(text):
        print(f"  {target:<18} {description}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "Makefile")
