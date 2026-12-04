"""One-time setup: the local models Role 2's library needs to prepare new media.

    python scripts/download_models.py            (docker compose up runs this automatically: service "models")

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

def main() -> None:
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
    from faster_whisper import download_model
    download_model(voice)                       # into the HF cache; already there = no download
    print(f"ok      faster-whisper {voice}")
    print("Done. Failed items can be retried from the library (POST /library/retry) or re-uploaded.")


if __name__ == "__main__":
    import os
    import sys
    if os.environ.get("MEDIAMIND_SKIP_MODEL_DOWNLOAD", "0") not in ("", "0", "false", "off"):
        print("Model download skipped (MEDIAMIND_SKIP_MODEL_DOWNLOAD). Searching works; processing new uploads needs them.")
        sys.exit(0)
    try:
        main()
    except Exception as e:  # noqa: BLE001
        if "--soft" not in sys.argv:
            raise
        # docker compose up: never block the app on a download (offline, proxy...). Searching works; new uploads
        # can't be processed until the models are there (rerun this script, then POST /library/retry).
        print(f"WARNING: model download failed ({type(e).__name__}: {e}). The app starts anyway; "
              "rerun: docker compose run --rm models")
