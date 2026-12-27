"""Preflight for the per-user Windows installation. Never log credentials."""
from pathlib import Path
import json,os,sqlite3,subprocess,sys,tempfile,time
from contextlib import closing
from cryptography.fernet import Fernet
from dotenv import dotenv_values,set_key

APP=Path(__file__).resolve().parent

def configure(root,app):
    from backup import create
    config=root/'.env'
    db=root/'data'/'studio.db'
    if not config.exists():
        old=[p for p in root.glob('oi-connect-*/.env') if p.is_file() and not p.is_symlink()]
        if len(old)>1:
            raise RuntimeError("Ha varias configuracoes anteriores. Preserve a correta em ZFlowStudio\\.env.")
        if old:
            with config.open('xb') as stream:
                stream.write(old[0].read_bytes())
        else:
            config.touch(mode=0o600,exist_ok=False)
    env=dotenv_values(config,interpolate=False)
    key=os.getenv('ZFLOW_TOKEN_KEY') or env.get('ZFLOW_TOKEN_KEY')
    if db.is_file():
        with closing(sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)) as c:
            if c.execute('PRAGMA quick_check').fetchone()[0]!='ok':
                raise RuntimeError('Banco precisa de revisao. Arquivos preservados.')
            if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='social_accounts'").fetchone():
                for row in c.execute('SELECT secret FROM social_accounts'):
                    try:
                        Fernet(key).decrypt(row[0])
                    except Exception:
                        raise RuntimeError('Restaure a chave original ZFLOW_TOKEN_KEY antes de iniciar.') from None
        mark=root/'versao.txt'
        if not mark.exists() or mark.read_text().strip()!=app.name:
            folder=root/'backups'
            folder.mkdir(exist_ok=True)
            out=folder/('antes-de-atualizar-'+str(time.time_ns())+'.zip')
            create(root/'data',out)
            print('Backup privado criado em',out)
    if not key:
        set_key(str(config),'ZFLOW_TOKEN_KEY',Fernet.generate_key().decode())
    else:
        try:
            Fernet(key)
        except Exception:
            raise RuntimeError('Chave de tokens invalida. Nenhuma chave foi substituida.') from None
    return config

def media():
    with tempfile.TemporaryDirectory() as d:
        target=Path(d)/'zflow.mp4'
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=size=180x320:rate=12',
            '-f','lavfi','-i','anullsrc','-t','0.5','-c:v','libx264','-c:a','aac',str(target)],
            timeout=40,check=True)
        streams=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(target)],timeout=15))['streams']
        if {s['codec_name'] for s in streams}!={'aac','h264'}:
            raise RuntimeError('FFmpeg sem H.264 ou AAC.')
        filters=subprocess.check_output(['ffmpeg','-hide_banner','-filters'],timeout=15)
        if b' subtitles ' not in filters:
            raise RuntimeError('FFmpeg sem filtro de legendas.')

def edit_settings(config,values):
    allowed={'GOOGLE_CLIENT_ID','GOOGLE_CLIENT_SECRET','META_CLIENT_ID','META_CLIENT_SECRET',
             'META_VERSION','PINTEREST_CLIENT_ID','PINTEREST_CLIENT_SECRET','TIKTOK_CLIENT_ID','TIKTOK_CLIENT_SECRET'}
    if not values or set(values)-allowed or any(not v or len(v)>4096 or any(c in v for c in '\r\n\0') for v in values.values()):
        raise ValueError('Confira os campos preenchidos.')
    import re
    if 'META_VERSION' in values and not re.fullmatch(r'v\d+\.\d+',values['META_VERSION']):
        raise ValueError('Informe a versão da Meta no formato vNN.N.')
    with tempfile.TemporaryDirectory(dir=config.parent) as td:
        tmp=Path(td)/'.env'
        tmp.write_bytes(config.read_bytes())
        for k,v in values.items():
            set_key(str(tmp),k,v)
        saved=dotenv_values(tmp,interpolate=False)
        if any(saved.get(k)!=v for k,v in values.items()):
            raise ValueError('Conteúdo inválido. As configurações foram preservadas.')
        tmp.replace(config)


def settings(config):
    import tkinter as tk
    from tkinter import ttk,messagebox
    from webbrowser import open as visit
    root=tk.Tk()
    root.title('Z Flow Studio · Configurar redes')
    frame=ttk.Frame(root,padding=18)
    frame.pack(fill='both',expand=True)
    saved=dotenv_values(config,interpolate=False)
    ttk.Label(frame,text='Informe apenas os campos que deseja atualizar. Os demais serão mantidos.').pack(anchor='w')
    ttk.Label(frame,text='Use as credenciais do aplicativo. Não informe a senha do seu perfil.').pack(anchor='w')
    tabs=ttk.Notebook(frame)
    tabs.pack(fill='both',expand=True,pady=15)
    entries={}
    for name,prefix,portal,networks in [
        ('YouTube','GOOGLE','https://console.cloud.google.com/apis/credentials',['YouTube']),
        ('Meta','META','https://developers.facebook.com/apps/',['Instagram','Facebook']),
        ('Pinterest','PINTEREST','https://developers.pinterest.com/apps/',['Pinterest']),
        ('TikTok','TIKTOK','https://developers.tiktok.com/apps/',['TikTok'])]:
        tab=ttk.Frame(tabs,padding=15)
        tabs.add(tab,text=name)
        ttk.Button(tab,text='Abrir portal do desenvolvedor',command=lambda u=portal:visit(u)).pack(anchor='w')
        for suffix,label in [('_CLIENT_ID','Client key' if name=='TikTok' else 'ID do aplicativo'),('_CLIENT_SECRET','Segredo do aplicativo')]+([('_VERSION','Versão da API da Meta')] if prefix=='META' else []):
            key=prefix+suffix
            ttk.Label(tab,text=label+(' · já salvo' if saved.get(key) else ' · pendente')).pack(anchor='w',pady=4)
            entries[key]=ttk.Entry(tab,width=60,show='*' if suffix=='_CLIENT_SECRET' else '')
            entries[key].pack(fill='x')
        if name=='TikTok':
            ttk.Label(tab,text='Vínculo exige servidor HTTPS. Envio assistido.').pack(anchor='w',pady=8)
        else:
            ttk.Label(tab,text='Retorno local, se aceito pelo provedor').pack(anchor='w',pady=8)
            for network in networks:
                url=ttk.Entry(tab,width=60)
                url.insert(0,'http://127.0.0.1:8000/api/social/callback/'+network)
                url.configure(state='readonly')
                url.pack(fill='x')
    def save():
        changes={k:e.get().strip() for k,e in entries.items() if e.get().strip()}
        try:
            edit_settings(config,changes)
        except ValueError as e:
            return messagebox.showerror('Confira a configuração',str(e))
        except OSError:
            return messagebox.showerror('Erro','Não foi possível gravar a configuração.')
        messagebox.showinfo('Salvo','Encerre o servidor com Ctrl+C e abra o Z Flow novamente. Em Contas conectadas, autorize os perfis.')
        root.destroy()
    ttk.Button(frame,text='Salvar neste computador',command=save).pack(anchor='e')
    root.mainloop()


def main():
    if sys.argv[1:]==['--settings']:
        return settings(APP.parent/'.env')
    root=Path(os.environ['ZFROOT']).resolve()
    if APP.parent!=root or Path(os.environ['ZFLOW_DATA']).resolve()!=root/'data':
        raise RuntimeError('Diretorio de instalacao inesperado.')
    report=root/'diagnostico.json'
    status={'versao':APP.name,'python':sys.version.split()[0],'video':False,'configuracao':False,'servidor':False}
    try:
        media()
        status['video']=True
        configure(root,APP)
        command='@echo off\ncd /d "%~dp0'+APP.name+'" || exit /b 1\n".venv\\Scripts\\python.exe" local_setup.py --settings || pause\n'
        (root/'Configurar redes.bat').write_bytes(command.replace('\n','\r\n').encode('ascii'))
        status['configuracao']=True
        print('Teste de video H.264, AAC e filtro de legendas aprovado.')
    finally:
        report.write_text(json.dumps(status,indent=2))

if __name__=='__main__':
    main()
