"""Instalador opcional para a mesma venv do Z Flow. Sem chaves de API."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".env"
ASR = "Systran/faster-whisper-tiny"
LLM = "qwen2.5:0.5b"
OLLAMA = "http://127.0.0.1:11434"


def save(key, value):
    from dotenv import dotenv_values, set_key
    current = os.environ.get(key) or dotenv_values(ENV, interpolate=False).get(key)
    if current and current != value:
        raise SystemExit(f"{key} já definido com outro valor. Mantive a configuração. Confira AI.md.")
    set_key(str(ENV), key, value, quote_mode="always")
    print(f"{key} configurado.")


def whisper():
    os.environ.update(HF_HUB_DISABLE_TELEMETRY="1", HF_HUB_DISABLE_IMPLICIT_TOKEN="1",
                      HF_HUB_DISABLE_XET="1", DO_NOT_TRACK="1")
    subprocess.run([sys.executable, "-m", "pip", "install", "--only-binary=:all:",
                    "--disable-pip-version-check", "faster-whisper==1.2.1", "av==16.0.1"], check=True)
    from huggingface_hub import snapshot_download
    from faster_whisper import WhisperModel
    folder = snapshot_download(repo_id=ASR, token=False, max_workers=2,
                               allow_patterns=["*.json", "model.bin", "vocabulary.*"])
    if not (Path(folder) / "tokenizer.json").is_file():
        raise SystemExit("Modelo incompleto. Execute novamente para retomar o download.")
    WhisperModel(folder, device="cpu", compute_type="int8", cpu_threads=2, local_files_only=True)
    save("ZFLOW_WHISPER_MODEL", Path(folder).as_posix())
    save("HF_HUB_DISABLE_TELEMETRY", "1")


def ollama():
    import httpx
    try:
        with httpx.Client(base_url=OLLAMA, trust_env=False, timeout=300) as client:
            def installed():
                models = client.get("/api/tags").raise_for_status().json()["models"]
                return any(item["name"] == LLM for item in models)
            if not installed():
                print("Baixando o modelo local pelo Ollama…", flush=True)
                client.post("/api/pull", json={"model": LLM, "stream": False}).raise_for_status()
            if not installed():
                raise SystemExit("Modelo local indisponível. Confira o armazenamento.")
    except httpx.HTTPError as e:
        raise SystemExit("Confira o Ollama em 127.0.0.1:11434 e o acesso ao registro de modelos. Veja AI.md.") from e
    save("ZFLOW_OLLAMA", LLM)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("modulo", choices=["legendas", "texto", "ambos"])
    args = parser.parse_args()
    if args.modulo in {"legendas", "ambos"}:
        whisper()
    if args.modulo in {"texto", "ambos"}:
        ollama()
    print("Reinicie o Z Flow Studio para carregar os novos ajustes.")
