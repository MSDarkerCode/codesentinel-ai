"""Download Devign (CodeXGLUE defect detection) at its pinned revision and verify sha256.

Usage: uv run python data/download_devign.py [--yes] [--record]
Raw files go to data/raw/devign/ (git-ignored). Refuses until sources.yaml approves the source.
"""

import sys

from _acquire import cli


def main(argv: list[str] | None = None) -> int:
    return cli("devign", __doc__, argv)


if __name__ == "__main__":
    sys.exit(main())
