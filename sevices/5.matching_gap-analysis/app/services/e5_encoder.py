"""One pinned, CPU-only E5 instance shared by skill and requirement matching."""
import threading
from pathlib import Path

MODEL_ID = "intfloat/multilingual-e5-small"
MODEL_REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"


class E5Encoder:
    def __init__(self, model_path: str | None = None, threads: int = 2):
        self.model_path = model_path
        self.threads = threads
        self.model = None
        self.lock = threading.Lock()

    def warmup(self):
        with self.lock:
            if self.model is None:
                import torch
                from sentence_transformers import SentenceTransformer
                torch.set_num_threads(self.threads)
                if self.model_path:
                    if not Path(self.model_path).is_dir():
                        raise RuntimeError("Pinned model artifact missing")
                    self.model = SentenceTransformer(self.model_path, device="cpu", local_files_only=True)
                else:
                    self.model = SentenceTransformer(MODEL_ID, revision=MODEL_REVISION, device="cpu",
                                                     trust_remote_code=False)
                self.model.max_seq_length = 512
                self.model.encode(["query: readiness", "passage: readiness"], normalize_embeddings=True)

    def similarities(self, queries: list[str], passages: list[str]):
        self.warmup()
        with self.lock:
            query_vectors = self.model.encode(["query: " + text for text in queries],
                batch_size=16, normalize_embeddings=True, show_progress_bar=False)
            passage_vectors = self.model.encode(["passage: " + text for text in passages],
                batch_size=16, normalize_embeddings=True, show_progress_bar=False)
            return query_vectors @ passage_vectors.T

    def chunks(self, text: str) -> list[str]:
        self.warmup()
        # Offsets preserve contiguous original substrings for exact source citations.
        with self.lock:
            offsets = self.model.tokenizer(text, add_special_tokens=False,
                return_offsets_mapping=True, truncation=False)["offset_mapping"]
        return [text[offsets[i][0]:offsets[min(i + 380, len(offsets)) - 1][1]]
                for i in range(0, len(offsets), 320) if offsets[i][0] < offsets[min(i + 380, len(offsets)) - 1][1]]
