"""
Dense embeddings.

Thin wrapper around a sentence-transformers bi-encoder. Two things matter here:

  1. The model is loaded lazily and cached. Loading MiniLM takes a few seconds
     and the interactive query loop must not pay that cost per question.

  2. Every vector is L2-normalized. This is what makes it valid to use FAISS
     IndexFlatIP (inner product) as a cosine-similarity index - see
     vector_index.py for why that pairing is deliberate.

Queries and documents go through the same encoder, so an asymmetric prefix is
not needed for this model (unlike E5/BGE-style models, which expect
"query: " / "passage: " prefixes).
"""

from __future__ import annotations

import numpy as np

from .config import CONFIG, Config
from .logging_config import get_logger

logger = get_logger(__name__)


class ModelLoadError(RuntimeError):
    """A transformer model could not be loaded or downloaded."""


class EmbeddingModel:
    """Lazily-loaded sentence-transformers encoder producing unit-norm vectors."""

    def __init__(self, config: Config = CONFIG) -> None:
        self.config = config
        self.model_name = config.embedding_model
        self._model = None  # loaded on first use

    @property
    def model(self):
        if self._model is None:
            # Imported here rather than at module import time so that scripts
            # which only touch config/ingestion do not pay the torch import cost.
            try:
                from sentence_transformers import SentenceTransformer
            except ImportError as exc:
                raise ModelLoadError(
                    "sentence-transformers is not installed. Run:\n"
                    "    pip install -r requirements.txt"
                ) from exc

            logger.info("Loading embedding model: %s", self.model_name)
            print(f"[embeddings] loading model: {self.model_name} ...")
            try:
                self._model = SentenceTransformer(self.model_name)
            except Exception as exc:
                # The first run downloads ~90 MB from Hugging Face. Offline
                # machines, proxies and typo'd model names all land here, and
                # the raw stack trace does not say which - so name the causes.
                raise ModelLoadError(
                    f"Could not load the embedding model {self.model_name!r}.\n"
                    f"  Cause: {type(exc).__name__}: {exc}\n"
                    "  Common reasons:\n"
                    "    - No internet on first run (the model is downloaded from "
                    "Hugging Face and cached in ~/.cache/huggingface).\n"
                    "    - A proxy or firewall is blocking huggingface.co.\n"
                    "    - EMBEDDING_MODEL in .env names a model that does not exist.\n"
                    "  If the model was cached previously, set HF_HUB_OFFLINE=1 to "
                    "use the cache without contacting the network."
                ) from exc

            dimension = self._dimension_of(self._model)
            logger.info("Embedding model loaded: dimension=%d", dimension)
            print(f"[embeddings] loaded. dimension = {dimension}")
        return self._model

    @staticmethod
    def _dimension_of(model) -> int:
        """Read the embedding dimension across sentence-transformers versions.

        v5 renamed `get_sentence_embedding_dimension` to `get_embedding_dimension`
        and warns on the old name, so prefer the new one when it exists.
        """
        getter = getattr(model, "get_embedding_dimension", None) or getattr(
            model, "get_sentence_embedding_dimension"
        )
        return int(getter())

    @property
    def dimension(self) -> int:
        return self._dimension_of(self.model)

    def encode(
        self,
        texts: list[str],
        show_progress: bool = False,
    ) -> np.ndarray:
        """Encode texts into an (n, dim) float32 array of L2-normalized vectors.

        `normalize_embeddings=True` is not optional here: the FAISS index is an
        inner-product index, and inner product only equals cosine similarity on
        unit vectors.
        """
        if not texts:
            return np.zeros((0, self.dimension), dtype=np.float32)

        vectors = self.model.encode(
            texts,
            batch_size=self.config.embedding_batch_size,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=show_progress,
        )
        return np.asarray(vectors, dtype=np.float32)

    def encode_query(self, query: str) -> np.ndarray:
        """Encode a single query into a (1, dim) float32 array."""
        return self.encode([query])


# Process-wide singleton so the model is loaded at most once per run.
_SHARED_MODEL: EmbeddingModel | None = None


def get_embedding_model(config: Config = CONFIG) -> EmbeddingModel:
    global _SHARED_MODEL
    if _SHARED_MODEL is None or _SHARED_MODEL.model_name != config.embedding_model:
        _SHARED_MODEL = EmbeddingModel(config)
    return _SHARED_MODEL
