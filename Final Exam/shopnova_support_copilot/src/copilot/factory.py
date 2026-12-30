"""Factory (Chapter 11 §§11.55–11.56): build the whole service once per artifact version.

The page passes in the policies it read from the database; tests and the evaluation use the project files.
"""
from __future__ import annotations

import json
from pathlib import Path

from .baseline import KeywordBaseline
from .kb_backend import KBRAGService, chunks_from_policies, load_policies
from .memory import JSONMemoryStore, MemoryRetriever
from .service import SupportAppService

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "configs" / "app_config.json"


def load_config(path: Path = CONFIG) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def build_service(config_path: Path = CONFIG, *, memory_path: str | Path | None = None,
                  policies: list[dict] | None = None, store=None) -> SupportAppService:
    """From the project files (tests, evaluation), or from policies and a note store that the caller read from the database."""
    cfg = load_config(config_path)
    if policies is None:
        kb = ROOT / cfg["kb_path"]
        if not kb.is_file():
            raise FileNotFoundError("Required knowledge-base artifact is missing")
        policies = load_policies(kb)
    policies = [p for p in policies if p.get("approved", False)]
    chunks = chunks_from_policies(policies)
    backend = KBRAGService(chunks, abstain_threshold=cfg["abstain_threshold"], max_chunks=cfg["max_chunks"],
                           max_sentences_per_chunk=cfg["max_sentences_per_chunk"])
    if store is None:
        store = JSONMemoryStore(memory_path or ROOT / cfg["memory_path"])
    service = SupportAppService(backend, memory_retriever=MemoryRetriever(store), article_catalog=backend.articles,
                                policies={p["kb_id"]: p for p in policies})
    service.memory_store = store                   # exposed for the inspector / save form
    return service


def build_baseline(config_path: Path = CONFIG) -> KeywordBaseline:
    """The keyword baseline used only for the comparison in eval/run_final_eval.py."""
    return KeywordBaseline(load_policies(ROOT / load_config(config_path)["kb_path"]))
