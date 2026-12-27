"""Execute python start.py [--no-browser]."""
import argparse
from contextlib import contextmanager
import logging
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import webbrowser

from dotenv import load_dotenv
import uvicorn

ROOT = Path(__file__).resolve().parent


def supervise(server, stop, open_browser):
    while not server.started:
        if stop.wait(.1):
            return
    if open_browser:
        threading.Thread(target=webbrowser.open, args=(os.environ.get(
            "ZFLOW_URL", "http://127.0.0.1:8000"),), daemon=True).start()
    delay = 1
    while not stop.is_set():
        try:
            with subprocess.Popen([sys.executable, "worker.py"], cwd=ROOT) as worker:
                while worker.poll() is None:
                    if stop.wait(.5):
                        worker.terminate()
                        try:
                            worker.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            worker.kill()
                        return
        except OSError:
            logging.exception("Não foi possível iniciar o worker")
        logging.warning("Worker interrompido. Reinício em %s s.", delay)
        stop.wait(delay)
        delay = min(delay * 2, 30)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true", help="Iniciar sem abrir o navegador")
    args = parser.parse_args()
    os.chdir(ROOT)
    load_dotenv(ROOT / ".env")
    if not all(shutil.which(cmd) for cmd in ("ffmpeg", "ffprobe")):
        sys.exit("Instale FFmpeg com FFprobe e adicione ambos ao PATH.")
    private=os.getenv("ZFLOW_CONTAINER")=="1"
    if private:
        from urllib.parse import urlsplit
        origin=urlsplit(os.getenv("ZFLOW_URL",""))
        if not origin.hostname or origin.username or origin.query or origin.fragment or origin.path not in ("","/"):
            sys.exit("Defina a origem do estúdio em ZFLOW_URL.")
        if origin.scheme!="https" and not (origin.scheme=="http" and origin.hostname in {"127.0.0.1","localhost"}):
            sys.exit("Para acesso externo use HTTPS.")
        if len(os.getenv("ZFLOW_INVITE","").strip())<24:
            sys.exit("Defina ZFLOW_INVITE privado com 24 caracteres ou mais.")
    stop = threading.Event()

    class StudioServer(uvicorn.Server):
        @contextmanager
        def capture_signals(self):
            # Uvicorn replays SIGTERM on context exit. Reap the worker before that.
            with super().capture_signals():
                try:
                    yield
                finally:
                    stop.set()
                    worker.join()

    server = StudioServer(uvicorn.Config("app:app",host="0.0.0.0" if private else "127.0.0.1",
        port=int(os.getenv("PORT","8000")) if private else 8000, access_log=False))
    worker = threading.Thread(target=supervise, args=(server, stop, not args.no_browser))
    worker.start()
    try:
        server.run()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        worker.join()


if __name__ == "__main__":
    main()
