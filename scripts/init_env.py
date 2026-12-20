"""Create or complete ``.env`` from ``.env.example``, generating the local secrets.

Used by `make env`. Existing values are never changed.
"""

import base64
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

GENERATORS = {
    "WAREHOUSE_PASSWORD": lambda: secrets.token_hex(16),
    "AIRFLOW_ADMIN_PASSWORD": lambda: secrets.token_hex(8),
    "AIRFLOW_DB_PASSWORD": lambda: secrets.token_hex(16),
    "AIRFLOW_JWT_SECRET": lambda: secrets.token_hex(32),
    # Fernet key (encrypts Airflow connections): 32 random bytes, URL-safe base64.
    "AIRFLOW_FERNET_KEY": lambda: base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(),
}


def parse(lines: list[str]) -> dict[str, str]:
    pairs = (line.split("=", 1) for line in lines if "=" in line and not line.startswith("#"))
    return {key.strip(): value.strip() for key, value in pairs}


def complete(example: str, current: str) -> str:
    """Return ``current`` with every variable of ``example`` present and secrets filled."""
    lines = current.splitlines()
    present = parse(lines)

    for key, default in parse(example.splitlines()).items():
        if key not in present:
            lines.append(f"{key}={default}")

    for index, line in enumerate(lines):
        key, separator, value = line.partition("=")
        if separator and key in GENERATORS and not value.strip():
            lines[index] = f"{key}={GENERATORS[key]()}"

    return "\n".join(lines) + "\n"


def main() -> None:
    env = ROOT / ".env"
    example = (ROOT / ".env.example").read_text(encoding="utf-8")
    current = env.read_text(encoding="utf-8") if env.exists() else example
    updated = complete(example, current)
    if not env.exists() or updated != current:
        env.write_text(updated, encoding="utf-8", newline="\n")
        print(".env created/updated")


if __name__ == "__main__":
    main()
