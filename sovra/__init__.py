"""SOVRA — Know your share of voice before the answer is written.

Alias package for the ``ragevda`` import path, which is kept for backward
compatibility.
"""

from ragevda import __version__
from ragevda.analysis.advanced import run_advanced
from ragevda.analysis.citation_gap import analyze_citation_gap
from ragevda.analysis.context import build_context
from ragevda.analysis.invisibility import analyze_invisibility
from ragevda.analysis.proximity import analyze_proximity
from ragevda.analysis.recommendations import generate as generate_recommendations
from ragevda.cli import main
from ragevda.config import RunConfig
from ragevda.nlp.cooccurrence import CoOccurrenceGraph
from ragevda.nlp.embedder import Embedder
from ragevda.nlp.ner import NER
from ragevda.storage.duckdb_store import CorpusStore

__all__ = [
    "Embedder",
    "NER",
    "CoOccurrenceGraph",
    "build_context",
    "analyze_proximity",
    "analyze_citation_gap",
    "analyze_invisibility",
    "generate_recommendations",
    "run_advanced",
    "RunConfig",
    "CorpusStore",
    "__version__",
    "main",
]
