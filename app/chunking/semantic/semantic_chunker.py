from typing import Any

from app.chunking.base import BaseChunker, Chunk

try:
    from sentence_transformers import SentenceTransformer
    import numpy as np
    import spacy
except ImportError:  # pragma: no cover
    SentenceTransformer = None
    np = None
    spacy = None


class SemanticChunker(BaseChunker):
    def __init__(
        self,
        chunk_size: int = 512,
        similarity_threshold: float = 0.85,
        model_name: str = "all-MiniLM-L6-v2",
    ) -> None:
        self.chunk_size = chunk_size
        self.similarity_threshold = similarity_threshold
        self.model_name = model_name

        if SentenceTransformer is not None:
            self.model = SentenceTransformer(model_name)
        else:
            self.model = None

    @property
    def name(self) -> str:
        return "semantic"

    def chunk(self, text: str, metadata: dict | None = None) -> list[Chunk]:
        meta = metadata or {}
        if self.model is None or spacy is None or np is None:
            lines = [line.strip() for line in text.splitlines() if line.strip()]
            if not lines:
                return [Chunk(content=text, index=0, metadata=meta.copy())]
            chunks = []
            current = []
            current_len = 0
            for line in lines:
                if current_len + len(line) > self.chunk_size and current:
                    chunks.append(Chunk(content=" ".join(current), index=len(chunks), metadata=meta.copy()))
                    current = [line]
                    current_len = len(line)
                else:
                    current.append(line)
                    current_len += len(line)
            if current:
                chunks.append(Chunk(content=" ".join(current), index=len(chunks), metadata=meta.copy()))
            return chunks

        nlp = spacy.load("en_core_web_sm")
        doc = nlp(text)
        sentences = [sent.text.strip() for sent in doc.sents if len(sent.text.strip()) > 10]
        if len(sentences) <= 1:
            return [Chunk(content=text, index=0, metadata=meta.copy())]

        embeddings = self.model.encode(sentences)
        chunks: list[Chunk] = []
        current_chunk = [sentences[0]]
        current_emb = embeddings[0]

        for i in range(1, len(sentences)):
            sim = np.dot(current_emb, embeddings[i]) / (
                np.linalg.norm(current_emb) * np.linalg.norm(embeddings[i])
            )
            if sim >= self.similarity_threshold and len(" ".join(current_chunk)) < self.chunk_size:
                current_chunk.append(sentences[i])
                current_emb = np.mean([current_emb, embeddings[i]], axis=0)
            else:
                chunks.append(Chunk(content=" ".join(current_chunk), index=len(chunks), metadata=meta.copy()))
                current_chunk = [sentences[i]]
                current_emb = embeddings[i]

        if current_chunk:
            chunks.append(Chunk(content=" ".join(current_chunk), index=len(chunks), metadata=meta.copy()))

        return chunks
