from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass
class Chunk:
    content: str
    index: int
    metadata: dict[str, Any]
    token_count: int | None = None
    parent_id: str | None = None


class BaseChunker(ABC):
    @abstractmethod
    def chunk(self, text: str, metadata: dict[str, Any] | None = None) -> list[Chunk]:
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        pass
