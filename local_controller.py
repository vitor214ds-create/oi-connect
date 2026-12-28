"""Local Windows watchdog and safe controls for Z Flow Studio."""
import json
import logging
from logging.handlers import RotatingFileHandler
import msvcrt
import os
from pathlib import Path
import signal
import shutil
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser

ROOT = Path(__file__).resolve().parent
RUNTIME = ROOT / 'runtime'
URL = 'http://127.0.0.1:8000'
LOCK = RUNTIME / 'instance.lock'
CONTROL = RUNTIME / 'control.txt'


def health():
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(URL + '/api/health', timeout=3) as response:
            return json.load(response)
    except (OSError, ValueError):
        return None


def port_busy(port=8000):
    with socket.socket() as sock:
        sock.settimeout(2)
        try:
            return sock.connect_ex(('127.0.0.1', port)) == 0
        except OSError:
            return False


def logger():
    RUNTIME.mkdir(exist_ok=True)
    log = logging.getLogger('zflow-local')
    log.setLevel(logging.INFO)
    handler = RotatingFileHandler(RUNTIME / 'servidor.log', maxBytes=2_000_000,
                                  backupCount=4, encoding='utf-8')
    handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(message)s'))
    log.addHandler(handler)
    return log


def lock_instance():
    RUNTIME.mkdir(exist_ok=True)
    handle = LOCK.open('a+b')
    handle.seek(0)
    handle.write(b'0')
    handle.flush()
    handle.seek(0)
    try:
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        handle.close()
        return None
    return handle


def manager_running():
    handle = lock_instance()
    if handle is None:
        return True
    handle.close()
    return False


def stop_child(child, log):
    if child.poll() is not None:
        return
    try:
        child.send_signal(signal.CTRL_BREAK_EVENT)
        child.wait(timeout=12)
    except (OSError, subprocess.TimeoutExpired):
        log.warning('Encerramento normal excedeu 12 s; encerrando o processo servidor.')
        child.terminate()
        try:
            child.wait(timeout=5)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()


def backup_if_due(log):
    from backup import create
    folder = ROOT / 'backups'
    folder.mkdir(exist_ok=True)
    recent = [p for p in folder.glob('*.zip') if time.time() - p.stat().st_mtime < 86400]
    if recent or not (ROOT / 'data' / 'studio.db').exists():
        return
    data_size = sum(item.stat().st_size for item in (ROOT / 'data').rglob('*') if item.is_file())
    if shutil.disk_usage(ROOT).free < data_size + 512_000_000:
        log.error('Backup local adiado por falta de espaco livre.')
        return
    archive = folder / ('automatico-' + time.strftime('%Y%m%d-%H%M%S') + '.zip')
    try:
        create(ROOT / 'data', archive)
        log.info('Backup local concluido em %s.', archive.name)
    except (OSError, ValueError, sqlite3.Error) as error:
        log.error('Backup local falhou: %s', type(error).__name__)


def launch_ollama(log):
    from dotenv import dotenv_values
    binary = ROOT / 'tools' / 'ollama' / 'ollama.exe'
    if not binary.is_file() or not dotenv_values(ROOT / '.env', interpolate=False).get('ZFLOW_OLLAMA'):
        return None
    if port_busy(11434):
        log.warning('Porta 11434 ocupada; Ollama local nao foi duplicado.')
        return None
    env = os.environ.copy()
    env.update(OLLAMA_NO_CLOUD='1', OLLAMA_HOST='127.0.0.1:11434',
               OLLAMA_MODELS=str(ROOT / 'models' / 'ollama'))
    child = subprocess.Popen([str(binary), 'serve'], cwd=ROOT, env=env,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, encoding='utf-8', errors='replace',
                             creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    def drain():
        for line in child.stdout:
            log.info('Ollama: %s', line.rstrip())
    threading.Thread(target=drain, daemon=True).start()
    log.info('Ollama local iniciado, PID %s.', child.pid)
    return child


def run():
    guard = lock_instance()
    if guard is None:
        return 0
    log = logger()
    try:
        if port_busy():
            state = health()
            if state and all(state.get(k) is True for k in ('server', 'worker', 'ffmpeg')):
                log.info('Servidor existente confirmado; nenhuma segunda instancia iniciada.')
                return 0
            log.error('Porta 8000 ocupada por processo nao confirmado; nenhum processo encerrado.')
            return 2
        CONTROL.unlink(missing_ok=True)
        env = os.environ.copy()
        env['PATH'] = str(ROOT / 'tools' / 'ffmpeg' / 'bin') + os.pathsep + env.get('PATH', '')
        env['ZFLOW_URL'] = URL
        env['ZFLOW_DATA'] = str(ROOT / 'data')
        env.pop('ZFLOW_CONTAINER', None)
        ollama = launch_ollama(log)
        while True:
            backup_if_due(log)
            child = subprocess.Popen([sys.executable, 'start.py', '--no-browser'],
                                     cwd=ROOT, env=env, stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, text=True,
                                     encoding='utf-8', errors='replace',
                                     creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
            log.info('Servidor iniciado, PID %s.', child.pid)
            def drain():
                for line in child.stdout:
                    log.info('%s', line.rstrip())
            reader = threading.Thread(target=drain, daemon=True)
            reader.start()
            command = None
            while child.poll() is None:
                if ollama and ollama.poll() is not None:
                    log.warning('Ollama interrompido; tentando reiniciar.')
                    ollama = launch_ollama(log)
                if CONTROL.exists():
                    command = CONTROL.read_text(encoding='ascii').strip()
                    CONTROL.unlink(missing_ok=True)
                    if command in ('stop', 'restart'):
                        stop_child(child, log)
                        break
                if time.localtime().tm_hour == 3 and not any(
                    time.time() - p.stat().st_mtime < 86400
                    for p in (ROOT / 'backups').glob('*.zip')):
                    command = 'backup'
                    stop_child(child, log)
                    break
                time.sleep(1)
            reader.join(timeout=2)
            if command == 'stop':
                log.info('Parado por solicitacao local.')
                return 0
            log.warning('Servidor encerrado; nova tentativa em 5 s.')
            time.sleep(5)
    finally:
        if 'ollama' in locals() and ollama is not None:
            stop_child(ollama, log)
        guard.close()


def diagnose():
    state = health()
    db = ROOT / 'data' / 'studio.db'
    integrity = 'ausente'
    if db.exists():
        try:
            with sqlite3.connect(f'file:{db.as_posix()}?mode=ro', uri=True) as conn:
                integrity = conn.execute('pragma quick_check').fetchone()[0]
        except sqlite3.Error:
            integrity = 'erro'
    startup = Path.home() / 'AppData' / 'Roaming' / 'Microsoft' / 'Windows' / 'Start Menu' / 'Programs' / 'Startup' / 'Z Flow Studio Local.lnk'
    result = {'url': URL, 'saude': state, 'banco': integrity,
              'inicializacao': startup.exists(),
              'versao': '4158cf889dc5a1b7166876118f11db57af9b7b74'}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if state and all(state.get(k) is True for k in ('server', 'worker', 'ffmpeg')) else 1


def send(command):
    if not manager_running():
        print('Servidor local nao encontrado.')
        return 1
    CONTROL.write_text(command, encoding='ascii')
    print('Solicitacao enviada:', command)
    return 0


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else 'run'
    if action == 'run':
        return run()
    if action in ('stop', 'restart'):
        result = send(action)
        if result and action == 'restart' and not port_busy():
            subprocess.Popen(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass',
                              '-WindowStyle', 'Hidden', '-File', str(ROOT / 'Start-Local.ps1')],
                             cwd=ROOT, creationflags=subprocess.CREATE_NO_WINDOW)
            return 0
        return result
    if action == 'diagnose':
        return diagnose()
    if action == 'open':
        if not health():
            subprocess.Popen(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass',
                              '-WindowStyle', 'Hidden', '-File', str(ROOT / 'Start-Local.ps1')],
                             cwd=ROOT, creationflags=subprocess.CREATE_NO_WINDOW)
            for _ in range(30):
                if health():
                    break
                time.sleep(1)
        webbrowser.open(URL)
        return 0
    if action == 'configure':
        from local_setup import settings
        return settings(ROOT / '.env') or 0
    raise SystemExit('Comando desconhecido.')


if __name__ == '__main__':
    sys.exit(main())

