"""Unpinned encoder for offline comparison only (e.g. a fine-tuned E5). Never used by runtime."""
from common import SERVICE  # noqa: F401  (puts the service on sys.path)
from app.services.e5_encoder import E5Encoder


class PlainEncoder(E5Encoder):
    def warmup(self):
        with self.lock:
            if self.model is None:
                import torch
                from sentence_transformers import SentenceTransformer
                torch.set_num_threads(self.threads)
                self.model = SentenceTransformer(self.model_path, device='cpu', local_files_only=True)
                self.model.max_seq_length = 512
