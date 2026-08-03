from dataclasses import dataclass
from typing import Any


@dataclass
class ParsedDocument:
    title: str
    content: str
    metadata: dict[str, Any]


class BaseParser:
    def parse(self, content: bytes, filename: str | None = None) -> ParsedDocument:
        raise NotImplementedError
