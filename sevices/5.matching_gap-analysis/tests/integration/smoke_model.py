import sys
import time
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


from app.core.config import settings
from app.core.config import Settings

service_root = Path(__file__).resolve().parents[2]
settings = Settings(_env_file=service_root / ".env")
print("STEP 1: python started", flush=True)
started_at = time.perf_counter()

print("STEP 2: importing sentence_transformers", flush=True)
import sentence_transformers
print("STEP 3: sentence_transformers imported", flush=True)

from sentence_transformers import SentenceTransformer

print("STEP 4: loading model", settings.bert_model_name, flush=True)
model = SentenceTransformer(settings.bert_model_name, local_files_only=True)
print("STEP 5: model constructor returned", flush=True)
print("model loaded: true", flush=True)

embeddings = model.encode(
	["Python", "Python programming"],
	convert_to_tensor=True,
)
similarity = float(sentence_transformers.util.cos_sim(embeddings[0], embeddings[1]).item())
elapsed_seconds = time.perf_counter() - started_at

print("embedding shape:", tuple(embeddings.shape), flush=True)
print("similarity score:", f"{similarity:.6f}", flush=True)
print("elapsed time seconds:", f"{elapsed_seconds:.3f}", flush=True)
