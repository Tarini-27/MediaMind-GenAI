"""One-time setup: the local models Role 2's library needs to prepare new media.

    python scripts/download_models.py

Downloads into data/models/ (gitignored, about 1.1 GB), where the library looks for them:
    clip-vit-base-patch32   image/frame embeddings (visual search)
    multilingual-minilm     multilingual text embeddings
Docker uses the same files: ./data is mounted into the API container.
Speech-to-text (faster-whisper) downloads its own weights on the first video with audio;
set FASTER_WHISPER_MODEL=small in .env for a smaller, faster model.
"""
from pathlib import Path

from huggingface_hub import snapshot_download

ROOT = Path(__file__).resolve().parents[1]
MODELS = {
    "clip-vit-base-patch32": "openai/clip-vit-base-patch32",
    "multilingual-minilm": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
}
# Weights in one format are enough; skip the duplicate TensorFlow/Flax/ONNX copies.
SKIP = ["*.h5", "*.msgpack", "*.ot", "onnx/*", "openvino/*", "tf_model*", "flax_model*", "rust_model*"]

if __name__ == "__main__":
    for folder, repo in MODELS.items():
        target = ROOT / "data" / "models" / folder
        if (target / "config.json").exists():
            print(f"ok      {folder} (already there)")
            continue
        print(f"get     {repo} -> {target}")
        snapshot_download(repo, local_dir=target, ignore_patterns=SKIP)
        print(f"ok      {folder}")
    print("Done. Restart the API; failed items can be retried from the library (or re-uploaded).")
