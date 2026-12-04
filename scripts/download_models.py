"""One-time setup: the local models Role 2's library needs to prepare new media.

    python scripts/download_models.py

Downloads into data/models/ (gitignored, about 1.1 GB), where the library looks for them:
    clip-vit-base-patch32   image/frame embeddings (visual search)
    multilingual-minilm     multilingual text embeddings
Docker uses the same files: ./data is mounted into the API container.
Also downloads the faster-whisper model for voice questions (VOICE_WHISPER_MODEL, default small, ~460 MB) into the
Hugging Face cache (Docker: the mediamind-state volume). The library's speech-to-text for videos downloads its own
weights on the first video with audio; set FASTER_WHISPER_MODEL=small in .env for a smaller, faster model.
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
    # Whisper for voice questions (and the library's speech-to-text): faster-whisper fetches it into HF_HOME,
    # which in Docker is the mediamind-state volume, so the API finds it there.
    import os
    voice = os.environ.get("VOICE_WHISPER_MODEL", "small")
    print(f"get     faster-whisper {voice} (voice questions) -> HF cache {os.environ.get('HF_HOME', '~/.cache/huggingface')}")
    from faster_whisper import WhisperModel
    WhisperModel(voice, device="cpu", compute_type="int8")
    print(f"ok      faster-whisper {voice}")
    print("Done. Restart the API; failed items can be retried from the library (or re-uploaded).")
