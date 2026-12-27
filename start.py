"""Execute python start.py [--no-browser]."""
import argparse
from contextlib import contextmanager
import logging
import json
import urllib.request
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


def ready(stop,open_browser):
    address=os.environ.get("ZFLOW_URL","http://127.0.0.1:8000")
    root=os.environ.get("ZFROOT")
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(90):
        if stop.wait(.5):
            return
        try:
            with opener.open('http://127.0.0.1:8000/api/health',timeout=2) as response:
                health=json.load(response)
            if not all(health.get(k) is True for k in ('server','worker','ffmpeg')):
                continue
        except (OSError,ValueError):
            continue
        if root and Path(root).resolve()==ROOT.parent:
            report=ROOT.parent/'diagnostico.json'
            try:
                status=json.loads(report.read_text())
                status.update(servidor=True,**health)
                report.write_text(json.dumps(status,indent=2))
                (ROOT.parent/'versao.txt').write_text(ROOT.name)
            except (OSError,ValueError):
                logging.warning("Nao foi possivel atualizar o diagnostico local.")
        print("Z Flow pronto. API, fila e FFmpeg ativos.",flush=True)
        if open_browser:
            webbrowser.open(address)
        return
    logging.error("Servidor sem confirmacao de saude. Confira /api/health e o worker.")


def supervise(server, stop, open_browser):
    while not server.started:
        if stop.wait(.1):
            return
    if os.environ.get("ZFLOW_CONTAINER")!="1":
        threading.Thread(target=ready,args=(stop,open_browser),daemon=True).start()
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
    if os.environ.get("ZFROOT") and Path(os.environ["ZFROOT"]).resolve()==ROOT.parent:
        load_dotenv(ROOT.parent / ".env",interpolate=False)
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
