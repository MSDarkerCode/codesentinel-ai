"""Download Big-Vul (authors' release) and verify sha256.

Usage: uv run python data/download_bigvul.py [--yes] [--record]
Raw files go to data/raw/bigvul/ (git-ignored). Refuses until sources.yaml approves the source.
The authors' release has no revision to pin: integrity rests on the sha256 recorded at the first
approved download.
"""

import sys

from _acquire import cli


def main(argv: list[str] | None = None) -> int:
    return cli("bigvul", __doc__, argv)


if __name__ == "__main__":
    sys.exit(main())
