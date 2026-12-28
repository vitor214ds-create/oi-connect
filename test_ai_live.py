"""Teste opt-in com modelos locais reais, banco efêmero e fala sintética."""
import hashlib
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import tempfile
import unicodedata


def live():
    from dotenv import load_dotenv
    from fastapi.testclient import TestClient
    load_dotenv(Path(__file__).with_name(".env"))
    if os.getenv("ZFLOW_OLLAMA") != "qwen2.5:0.5b":
        raise SystemExit("Configure o modelo de teste local com setup_ai.py antes de continuar.")
    voice = shutil.which("espeak-ng") or shutil.which("espeak")
    if not voice:
        try:
            from espeakng import Speaker
        except ImportError:
            raise SystemExit("Instale espeak-ng ou espeakng[loader] para sintetizar a amostra em português.") from None
    with tempfile.TemporaryDirectory() as td:
        os.environ.update(ZFLOW_DATA=td, ZFLOW_URL="http://127.0.0.1:8000",
                          HF_HUB_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")
        import app
        wav = Path(td) / "sample.wav"
        mp4 = Path(td) / "sample.mp4"
        phrase="Bom dia. Hoje vamos falar sobre o Brasil. O Brasil é um país muito bonito."
        if voice:
            subprocess.run([voice, "-v", "pt-br", "-s", "138", "-w", str(wav), phrase],
                           check=True, timeout=20)
        else:
            speaker=Speaker(backend="loader")
            speaker.voice="pt-br"
            speaker.wpm=138
            speaker.say(phrase,export_path=str(wav))
            speaker.wait()
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=320x180:r=12",
                        "-i", str(wav), "-c:v", "libx264", "-c:a", "aac", "-shortest", str(mp4)],
                       check=True, timeout=30)
        buf = mp4.read_bytes()
        key = hashlib.sha256(buf).hexdigest()
        with TestClient(app.app) as client:
            def post(url, **kwargs):
                return client.post(url, **kwargs).raise_for_status().json()
            post("/api/auth/register", json={"email":"teste@example.org","password":secrets.token_urlsafe(24)})
            post(f"/api/upload/{key}?offset=0&total={len(buf)}", files={"file":("sample.mp4",buf)})
            item = post("/api/finish/"+key, json={"size":len(buf),"name":"sample.mp4","authorized":True})
            srt = post("/api/transcribe", json={"id":item["id"],"language":"pt"})["srt"]
            assert re.search(r"\d{2}:\d{2}:\d{2},\d{3} --> \d{2}:\d{2}:\d{2},\d{3}",srt)
            normalized = unicodedata.normalize("NFKD",srt.lower()).encode("ascii","ignore").decode()
            assert any(w in normalized for w in ["brasil", "hoje", "pais", "bonito", "bom dia", "falar"])
            print("Whisper local produziu SRT temporizado com vocabulário da fala sintética.", flush=True)
            out = post("/api/draft",json={"rede":"YouTube","tom":"educativo","texto":srt})["text"]
            assert isinstance(out,str) and len(out.strip()) >= 12 and any(c.isalpha() for c in out)
            print("Ollama local retornou texto pela API autenticada.")


if __name__ == "__main__":
    live()

