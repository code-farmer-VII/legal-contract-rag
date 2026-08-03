from typing import Any

try:
    from sentence_transformers import CrossEncoder
except ImportError:  # pragma: no cover
    CrossEncoder = None

from app.config import get_settings

settings = get_settings()


class RerankerService:
    def __init__(self, model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2") -> None:
        self.model_name = model_name
        if CrossEncoder is not None:
            try:
                self.local_model = CrossEncoder(model_name)
            except Exception:
                self.local_model = None
        else:
            self.local_model = None

    def rerank(self, query: str, documents: list[str], top_k: int = 5) -> list[tuple[int, float]]:
        if not documents:
            return []

        if self.local_model is not None:
            try:
                scores = self.local_model.predict([(query, doc) for doc in documents])
                ranked = sorted(enumerate(scores), key=lambda x: x[1], reverse=True)
                return [(idx, float(score)) for idx, score in ranked[:top_k]]
            except Exception:
                pass

        ranked = sorted(
            enumerate(documents),
            key=lambda item: sum(1 for token in query.lower().split() if token in item[1].lower()),
            reverse=True,
        )
        return [(idx, float(min(len(query) / (len(doc) + 1), 1.0))) for idx, doc in ranked[:top_k]]
