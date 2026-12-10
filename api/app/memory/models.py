"""Models for Memory (free local ones by default), behind small interfaces so tests can swap them.

FastEmbed runs ONNX models on the CPU (no PyTorch, no GPU, no paid API). The first use
downloads the model to the FastEmbed cache. Tests use the hash models below instead,
which need no download.
"""

import hashlib
import math
import re
from typing import Protocol

from qdrant_client import models

# bge v1.5 models search better when the query (not the passage) carries this instruction.
BGE_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


class DenseModel(Protocol):
    name: str
    size: int

    def passages(self, texts: list[str]) -> list[list[float]]: ...
    def query(self, text: str) -> list[float]: ...


class SparseModel(Protocol):
    name: str

    def passages(self, texts: list[str]) -> list[models.SparseVector]: ...
    def query(self, text: str) -> models.SparseVector: ...


class Reranker(Protocol):
    name: str

    def scores(self, query: str, texts: list[str]) -> list[float]: ...


class FastEmbedDense:
    def __init__(self, name: str) -> None:
        from fastembed import TextEmbedding

        self.name = name
        self._model = TextEmbedding(name)
        self.size = len(next(iter(self._model.embed(["size probe"]))))

    def passages(self, texts: list[str]) -> list[list[float]]:
        return [vector.tolist() for vector in self._model.embed(texts)]

    def query(self, text: str) -> list[float]:
        prefix = BGE_QUERY_PREFIX if "bge" in self.name.lower() else ""
        return next(iter(self._model.embed([prefix + text]))).tolist()


class OpenAIDense:
    """OpenAI embeddings (paid). The SDK reads OPENAI_API_KEY from the environment."""

    def __init__(self, name: str) -> None:
        from openai import OpenAI

        self.name = name
        self._model = name.removeprefix("openai/")
        # Report rule 7: 60 s timeout, at most 2 retries.
        self._client = OpenAI(timeout=60, max_retries=2)
        self.size = len(self.query("size probe"))

    def passages(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), 100):  # keep each request small
            batch = texts[start : start + 100]
            response = self._client.embeddings.create(model=self._model, input=batch)
            vectors.extend(item.embedding for item in response.data)
        return vectors

    def query(self, text: str) -> list[float]:
        return self.passages([text])[0]


def make_dense(name: str) -> DenseModel:
    """ "openai/<model>" uses the OpenAI API; any other name is a free local FastEmbed model."""
    if name.startswith("openai/"):
        return OpenAIDense(name)
    return FastEmbedDense(name)


class FastEmbedBm25:
    """BM25 term weights. Qdrant adds the IDF part (the collection uses Modifier.IDF)."""

    name = "Qdrant/bm25"

    def __init__(self) -> None:
        from fastembed import SparseTextEmbedding

        self._model = SparseTextEmbedding(self.name)

    def passages(self, texts: list[str]) -> list[models.SparseVector]:
        return [_sparse(item) for item in self._model.embed(texts)]

    def query(self, text: str) -> models.SparseVector:
        return _sparse(next(iter(self._model.query_embed(text))))


class FastEmbedReranker:
    def __init__(self, name: str) -> None:
        from fastembed.rerank.cross_encoder import TextCrossEncoder

        self.name = name
        self._model = TextCrossEncoder(name)

    def scores(self, query: str, texts: list[str]) -> list[float]:
        return [float(score) for score in self._model.rerank(query, texts)]


class HashDense:
    """Bag of hashed words: deterministic, instant, and good enough for tests."""

    name = "hash-dense"
    size = 256

    def passages(self, texts: list[str]) -> list[list[float]]:
        return [self.query(text) for text in texts]

    def query(self, text: str) -> list[float]:
        vector = [0.0] * self.size
        for word in _words(text):
            vector[_hash(word) % self.size] += 1.0
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]


class HashSparse:
    name = "hash-sparse"

    def passages(self, texts: list[str]) -> list[models.SparseVector]:
        return [self.query(text) for text in texts]

    def query(self, text: str) -> models.SparseVector:
        counts: dict[int, float] = {}
        for word in _words(text):
            index = _hash(word) % 100_000
            counts[index] = counts.get(index, 0.0) + 1.0
        return models.SparseVector(indices=list(counts), values=list(counts.values()))


def _sparse(embedding) -> models.SparseVector:
    return models.SparseVector(indices=embedding.indices.tolist(), values=embedding.values.tolist())


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _hash(word: str) -> int:
    return int.from_bytes(hashlib.blake2b(word.encode(), digest_size=4).digest(), "big")
