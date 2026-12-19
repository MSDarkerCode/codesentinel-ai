"""Download the CodeBERT tokenizer files at the pinned revision and verify sha256 (T-MLD-005).

Usage: uv run python data/download_codebert_tokenizer.py [--record]
Files go to data/raw/codebert_base/ (git-ignored). The 498 MB weights file is not downloaded here:
the GPU notebook fetches it and checks it against `weights_file.sha256` in sources.yaml.
"""

import sys

from _acquire import cli


def main(argv: list[str] | None = None) -> int:
    return cli("codebert_base", __doc__, argv)


if __name__ == "__main__":
    sys.exit(main())
