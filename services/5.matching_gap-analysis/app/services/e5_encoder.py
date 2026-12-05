"""One pinned, CPU-only E5 instance shared by skill and requirement matching."""
import threading
import json
import hashlib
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
                    root = Path(self.model_path).resolve()
                    if not root.is_dir():
                        raise RuntimeError("Pinned model artifact missing")
                    manifest = json.loads((root / "cvision-manifest.json").read_text(encoding="utf-8"))
                    if manifest.get("modelId") != MODEL_ID or manifest.get("revision") != MODEL_REVISION:
                        raise RuntimeError("Model revision mismatch")
                    if not manifest.get("sha256"):
                        raise RuntimeError("Model checksums missing")
                    for name, digest in manifest["sha256"].items():
                        artifact = (root / name).resolve()
                        if not artifact.is_relative_to(root) or hashlib.sha256(artifact.read_bytes()).hexdigest() != digest:
                            raise RuntimeError("Model checksum mismatch")
                    self.model = SentenceTransformer(self.model_path, device="cpu", local_files_only=True)
                else:
                    raise RuntimeError("Prepare MODEL_PATH before starting Matcher")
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
