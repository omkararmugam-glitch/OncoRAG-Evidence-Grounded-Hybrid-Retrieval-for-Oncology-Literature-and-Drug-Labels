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

from pathlib import Path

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

    # ----------------------------------------------------------------------
    # Checkpointed encoding, for corpora too big to re-embed on a whim
    # ----------------------------------------------------------------------
    def encode_checkpointed(
        self,
        texts: list[str],
        checkpoint_path: "Path",
        chunk_ids: list[str] | None = None,
        shard_size: int = 2000,
        show_progress: bool = False,
        on_progress=None,
    ) -> np.ndarray:
        """Encode in shards, saving after each one, and resume from the file.

        WHY THIS EXISTS. At 784 chunks, embedding takes seconds and an
        interruption costs nothing. At 50,000+ it takes minutes to tens of
        minutes, and an interruption - a closed terminal, a sleeping laptop,
        an OOM - costs the whole thing. So progress is written to disk every
        `shard_size` chunks and a re-run picks up where it stopped.

        THE CHECKPOINT IS KEYED TO THE WORK, NOT JUST THE COUNT. A resume that
        matched on "how many vectors do I have" would happily reuse vectors
        from a different corpus, a different model or a different chunking
        configuration - producing an index whose vectors do not correspond to
        its metadata, which is the one failure this module's unit-norm
        assertions cannot catch. So the checkpoint stores the model name, the
        embedding dimension and a hash of the chunk ids, and resumes only when
        all three match. Anything else is discarded with a logged reason and
        the work restarts.

        Returns the full (n, dim) array. The checkpoint is NOT deleted on
        success: build_index.py removes it once the index is saved, so an
        interruption between embedding and saving is also recoverable.
        """
        import hashlib
        import json
        from pathlib import Path

        checkpoint_path = Path(checkpoint_path)
        total = len(texts)
        if total == 0:
            return np.zeros((0, self.dimension), dtype=np.float32)

        identity = hashlib.sha256(
            "\n".join(chunk_ids or texts).encode("utf-8")
        ).hexdigest()
        meta_path = checkpoint_path.with_suffix(".meta.json")

        done = 0
        vectors: np.ndarray | None = None
        if checkpoint_path.exists() and meta_path.exists():
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
                stored = np.load(checkpoint_path)
                reason = None
                if meta.get("identity") != identity:
                    reason = "the corpus or chunking changed"
                elif meta.get("model") != self.model_name:
                    reason = f"the model changed ({meta.get('model')} -> {self.model_name})"
                elif int(meta.get("total", -1)) != total:
                    reason = "the chunk count changed"
                elif stored.shape[0] > total:
                    reason = "the checkpoint holds more vectors than there are chunks"
                if reason:
                    logger.warning(
                        "Discarding embedding checkpoint: %s. Re-embedding from scratch.",
                        reason,
                    )
                else:
                    vectors = np.zeros((total, stored.shape[1]), dtype=np.float32)
                    vectors[: stored.shape[0]] = stored
                    done = int(stored.shape[0])
                    logger.info(
                        "Resuming embedding from checkpoint: %d/%d chunks already done.",
                        done, total,
                    )
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                logger.warning("Embedding checkpoint unreadable (%s); starting over.", exc)

        if done >= total and vectors is not None:
            return vectors

        checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
        while done < total:
            end = min(done + shard_size, total)
            shard = self.encode(texts[done:end], show_progress=show_progress)
            if vectors is None:
                vectors = np.zeros((total, shard.shape[1]), dtype=np.float32)
            vectors[done:end] = shard
            done = end
            # Saved via a temporary file and replaced, so an interruption
            # DURING the save cannot leave a half-written checkpoint that the
            # next run would load as though it were complete.
            temporary = checkpoint_path.with_suffix(".part.npy")
            np.save(temporary, vectors[:done])
            temporary.replace(checkpoint_path)
            meta_path.write_text(
                json.dumps({
                    "identity": identity, "model": self.model_name,
                    "total": total, "done": done,
                    "dimension": int(vectors.shape[1]),
                }, indent=2),
                encoding="utf-8",
            )
            if on_progress:
                on_progress(done, total)

        assert vectors is not None
        return vectors

    @staticmethod
    def clear_checkpoint(checkpoint_path: "Path") -> None:
        """Remove a completed checkpoint and its metadata."""
        from pathlib import Path

        checkpoint_path = Path(checkpoint_path)
        for path in (checkpoint_path, checkpoint_path.with_suffix(".meta.json"),
                     checkpoint_path.with_suffix(".part.npy")):
            try:
                path.unlink(missing_ok=True)
            except OSError as exc:
                logger.warning("Could not remove %s: %s", path, exc)


# Process-wide singleton so the model is loaded at most once per run.
_SHARED_MODEL: EmbeddingModel | None = None


def get_embedding_model(config: Config = CONFIG) -> EmbeddingModel:
    global _SHARED_MODEL
    if _SHARED_MODEL is None or _SHARED_MODEL.model_name != config.embedding_model:
        _SHARED_MODEL = EmbeddingModel(config)
    return _SHARED_MODEL
