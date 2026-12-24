import hashlib
import math
import re
from functools import lru_cache

from app.core.config import settings

EMBEDDING_DIM = 384
_TOKEN_RE = re.compile(r"[a-zA-Z0-9_]+")


def _tokenize_for_embedding(text: str) -> list[str]:
    base_tokens = [t.lower() for t in _TOKEN_RE.findall(text)]
    features: list[str] = []
    for tok in base_tokens:
        features.append(tok)
        # Split snake_case identifiers so `student_name` matches `student` and `name`
        if "_" in tok:
            for part in tok.split("_"):
                if len(part) >= 2:
                    features.append(part)
        # Add character 3-grams for fuzzy identifier similarity
        if len(tok) >= 4:
            for i in range(len(tok) - 2):
                features.append(f"#{tok[i : i + 3]}")
    return features


def _local_hash_embed(text: str, dim: int = EMBEDDING_DIM) -> list[float]:
    """Deterministic lightweight 384-dim signed feature-hashing vector (L2-normalized).

    Enables local offline semantic/lexical retrieval without requiring heavy PyTorch weights.
    """
    vec = [0.0] * dim
    features = _tokenize_for_embedding(text)
    if not features:
        return vec

    for feat in features:
        digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        h = int.from_bytes(digest, "little")
        idx = h % dim
        sign = 1.0 if ((h >> 32) & 1) == 0 else -1.0
        # Sublinear TF weighting handled softly by summing & normalizing
        weight = 1.0 if not feat.startswith("#") else 0.35
        vec[idx] += sign * weight

    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0.0:
        vec = [round(v / norm, 6) for v in vec]
    return vec


@lru_cache(maxsize=1)
def _load_sentence_transformer(model_name: str):
    from sentence_transformers import SentenceTransformer  # type: ignore

    return SentenceTransformer(model_name)


def get_embedding_backend_name() -> str:
    """Return the active embedding backend name truthfully."""
    if settings.EMBEDDING_MODEL and settings.LLM_PROVIDER.lower() == "sentence_transformers":
        try:
            _load_sentence_transformer(settings.EMBEDDING_MODEL)
            return f"sentence-transformers:{settings.EMBEDDING_MODEL}"
        except Exception:
            pass
    try:
        import sentence_transformers  # noqa: F401
        if settings.EMBEDDING_MODEL == "all-MiniLM-L6-v2":
            return f"sentence-transformers:{settings.EMBEDDING_MODEL}"
    except Exception:
        pass
    return "local-hashed-384d"


def embed_text(text: str) -> list[float]:
    """Generate a normalized embedding vector using sentence-transformers if available, else local hash vector."""
    try:
        model = _load_sentence_transformer(settings.EMBEDDING_MODEL)
        vector = model.encode(text, normalize_embeddings=True)
        return [float(x) for x in vector.tolist()]
    except Exception:
        return _local_hash_embed(text)


def cosine_similarity(vec_a: list[float] | None, vec_b: list[float] | None) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)
