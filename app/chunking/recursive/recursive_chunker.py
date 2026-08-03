from app.chunking.base import BaseChunker, Chunk
from app.config import get_settings

settings = get_settings()

try:
    from langchain.text_splitter import RecursiveCharacterTextSplitter
except ImportError:  # pragma: no cover
    RecursiveCharacterTextSplitter = None


class RecursiveChunker(BaseChunker):
    def __init__(self, chunk_size: int | None = None, chunk_overlap: int | None = None) -> None:
        self.chunk_size = chunk_size or settings.default_chunk_size
        self.chunk_overlap = chunk_overlap or settings.default_chunk_overlap
        if RecursiveCharacterTextSplitter is not None:
            self.splitter = RecursiveCharacterTextSplitter(
                chunk_size=self.chunk_size,
                chunk_overlap=self.chunk_overlap,
                length_function=len,
                separators=["\n\n", "\n", ". ", " ", ""],
            )
        else:
            self.splitter = None

    @property
    def name(self) -> str:
        return "recursive"

    def chunk(self, text: str, metadata: dict | None = None) -> list[Chunk]:
        meta = metadata or {}
        if self.splitter is not None:
            docs = self.splitter.create_documents([text], metadatas=[meta])
            return [Chunk(content=doc.page_content, index=i, metadata=doc.metadata or {}) for i, doc in enumerate(docs)]

        chunks: list[Chunk] = []
        start = 0
        index = 0
        while start < len(text):
            end = min(start + self.chunk_size, len(text))
            chunk_text = text[start:end]
            chunks.append(Chunk(content=chunk_text, index=index, metadata=meta.copy()))
            index += 1
            start = max(end - self.chunk_overlap, end)
        return chunks
