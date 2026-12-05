"""Download the approved revision once and record its content hashes."""
import argparse
import hashlib
import json
from pathlib import Path
from huggingface_hub import snapshot_download

MODEL_ID = "intfloat/multilingual-e5-small"
REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    # Optional CPU wheel cache used by the Docker build, never model/runtime data.
    (args.output.parent.parent / "wheels").mkdir(exist_ok=True)
    snapshot_download(MODEL_ID, revision=REVISION, local_dir=args.output,
        allow_patterns=["config.json", "modules.json", "sentence_bert_config.json",
                        "config_sentence_transformers.json", "tokenizer.json", "tokenizer_config.json",
                        "special_tokens_map.json", "sentencepiece.bpe.model", "model.safetensors",
                        "1_Pooling/config.json"], max_workers=2)
    files = {str(p.relative_to(args.output)).replace("\\", "/"): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in args.output.rglob("*") if p.is_file() and ".cache" not in p.parts
             and p.name != "cvision-manifest.json"}
    (args.output / "cvision-manifest.json").write_text(json.dumps({
        "modelId": MODEL_ID, "revision": REVISION, "sha256": files}, indent=2), encoding="utf-8")
    print(f"Prepared {MODEL_ID} revision={REVISION} files={len(files)}")


if __name__ == "__main__":
    main()
