"""OPTIONAL semantic similarity using a sentence-embedding model already on disk.

Never downloads anything. Used only when the caller passes a local model
directory and ``sentence-transformers`` is installed; otherwise returns ``None``
and the engine falls back to its lightweight lexical matching. Not shipped in
the Agensi skill scripts (keeps them dependency-free and network-free).
"""
from __future__ import annotations

import os
from typing import Callable, Optional


def load_semantic_scorer(model_dir: Optional[str]) -> Optional[Callable[[str, str], Optional[float]]]:
    if not model_dir or not os.path.isdir(model_dir):
        return None
    try:
        from sentence_transformers import SentenceTransformer, util  # type: ignore
    except ImportError:
        return None
    try:
        model = SentenceTransformer(model_dir, device="cpu", local_files_only=True)
    except TypeError:  # older versions without local_files_only
        model = SentenceTransformer(model_dir, device="cpu")
    except Exception:
        return None

    def score(job_text: str, resume_text: str) -> Optional[float]:
        embeddings = model.encode([job_text[:5000], resume_text[:5000]], convert_to_tensor=True)
        return float(util.cos_sim(embeddings[0], embeddings[1]).item())

    return score
