"""Run the local MVP acceptance checks that are implemented in this checkout."""

from subprocess import run
from sys import executable


CHECKS = [
    "tests/test_contract.py",
    "tests/test_supports.py",
    "tests/test_merchants.py",
]


def main() -> int:
    print("Running local acceptance checks with synthetic SQLite data.", flush=True)
    result = run([executable, "-m", "pytest", "-q", *CHECKS], check=False)
    if result.returncode == 0:
        print("Implemented API acceptance checks passed.")
        print(
            "Import, duplicate review, and public-summary checks remain pending "
            "their implementation issues (#6, #7, and #9)."
        )
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
