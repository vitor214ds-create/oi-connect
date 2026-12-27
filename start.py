"""Execute python start.py [--no-browser]."""
import argparse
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
    server = uvicorn.Server(uvicorn.Config("app:app", host="127.0.0.1", port=8000, access_log=False))
    stop = threading.Event()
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
