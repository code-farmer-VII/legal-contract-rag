from typing import Any

from app.chunking.base import BaseChunker
from app.chunking.parent_child.parent_child_chunker import ParentChildChunker
from app.chunking.recursive.recursive_chunker import RecursiveChunker
from app.chunking.semantic.semantic_chunker import SemanticChunker


class ChunkerFactory:
    _chunkers: dict[str, type[BaseChunker]] = {
        "recursive": RecursiveChunker,
        "semantic": SemanticChunker,
        "parent_child": ParentChildChunker,
        "fixed": RecursiveChunker,
        "sliding_window": RecursiveChunker,
        "markdown": RecursiveChunker,
    }

    @classmethod
    def get_chunker(cls, strategy: str, **kwargs: Any) -> BaseChunker:
        if strategy not in cls._chunkers:
            raise ValueError(f"Unknown chunking strategy: {strategy}")
        return cls._chunkers[strategy](**kwargs)
