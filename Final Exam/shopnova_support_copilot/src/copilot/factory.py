"""Factory (Chapter 11 §§11.55–11.56): build the whole service once per artifact version.

The cache key used by the Streamlit page is artifact_version(): a hash of the KB file and the config,
so editing either one rebuilds the service, while ordinary reruns reuse it.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .baseline import KeywordBaseline
from .kb_backend import KBRAGService, load_chunks, load_policies
from .memory import JSONMemoryStore, MemoryRetriever
from .service import SupportAppService

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "configs" / "app_config.json"


def load_config(path: Path = CONFIG) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def artifact_version(config_path: Path = CONFIG) -> str:
    cfg = load_config(config_path)
    h = hashlib.sha256(Path(config_path).read_bytes())
    h.update((ROOT / cfg["kb_path"]).read_bytes())
    return h.hexdigest()[:16]


def build_service(config_path: Path = CONFIG, *, memory_path: str | Path | None = None) -> SupportAppService:
    cfg = load_config(config_path)
    kb = ROOT / cfg["kb_path"]
    if not kb.is_file():
        raise FileNotFoundError("Required knowledge-base artifact is missing")
    chunks = load_chunks(kb)
    backend = KBRAGService(chunks, abstain_threshold=cfg["abstain_threshold"], max_chunks=cfg["max_chunks"],
                           max_sentences_per_chunk=cfg["max_sentences_per_chunk"])
    store = JSONMemoryStore(memory_path or ROOT / cfg["memory_path"])
    service = SupportAppService(backend, memory_retriever=MemoryRetriever(store), article_catalog=backend.articles,
                                policies={p["kb_id"]: p for p in load_policies(kb)})
    service.memory_store = store                   # exposed for the inspector / save form
    return service


def build_baseline(config_path: Path = CONFIG) -> KeywordBaseline:
    """The keyword baseline used only for the comparison in eval/run_final_eval.py."""
    return KeywordBaseline(load_policies(ROOT / load_config(config_path)["kb_path"]))
