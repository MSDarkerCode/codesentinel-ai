"""A tiny RoBERTa-style byte-level BPE tokenizer built offline from synthetic text (tests only)."""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path

from tokenizers import ByteLevelBPETokenizer

SPECIAL = ["<s>", "<pad>", "</s>", "<unk>", "<mask>"]  # ids 0..4 as in codebert-base
VOCAB_SIZE = 500


def build_tiny_tokenizer(folder: Path, corpus: Iterable[str]) -> Path:
    """Write the tokenizer files; ids 0, 1, 2 are `<s>`, `<pad>`, `</s>` as in codebert-base."""
    folder.mkdir(parents=True, exist_ok=True)
    trainer = ByteLevelBPETokenizer()
    trainer.train_from_iterator(
        corpus, vocab_size=VOCAB_SIZE, min_frequency=1, special_tokens=SPECIAL
    )
    trainer.save_model(str(folder))
    (folder / "config.json").write_text(json.dumps({"model_type": "roberta"}), encoding="utf-8")
    (folder / "tokenizer_config.json").write_text(
        json.dumps({"tokenizer_class": "RobertaTokenizer", "model_max_length": 512}),
        encoding="utf-8",
    )
    (folder / "special_tokens_map.json").write_text(
        json.dumps(
            {
                "bos_token": "<s>",
                "eos_token": "</s>",
                "unk_token": "<unk>",
                "sep_token": "</s>",
                "cls_token": "<s>",
                "pad_token": "<pad>",
                "mask_token": "<mask>",
            }
        ),
        encoding="utf-8",
    )
    return folder
