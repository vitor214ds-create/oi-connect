"""Use com o estúdio desligado e apenas backups próprios e confiáveis."""
import argparse
from contextlib import closing
import os
from pathlib import Path
import re
import shutil
import sqlite3
import tempfile
from zipfile import ZipFile

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
MEDIA = re.compile(r"[0-9a-f]{32}/[0-9a-f]{32}(?:\.jpg|\.png)?")


def validate(c, data):
    c.execute("PRAGMA trusted_schema=OFF")
    if c.execute("PRAGMA integrity_check").fetchall() != [("ok",)] or c.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("Banco inconsistente.")
    for uid, mid in c.execute("SELECT uid,id FROM media UNION ALL SELECT uid,id FROM jobs WHERE status='ready'"):
        name = f"{uid}/{mid}"
        if not MEDIA.fullmatch(name) or not (data/name).is_file():
            raise ValueError("Mídia ausente.")


def create(data, archive):
    database = data/"studio.db"
    if not database.is_file() or database.is_symlink() or data.resolve() in archive.resolve().parents:
        raise ValueError("Selecione um banco existente e um arquivo externo à pasta de dados.")
    with tempfile.TemporaryDirectory() as tmp:
        snap = Path(tmp)/"studio.db"
        with closing(sqlite3.connect(database)) as src, closing(sqlite3.connect(snap)) as dst:
            src.backup(dst)
            validate(dst, data)
        with archive.open("xb") as stream:
            try:
                archive.chmod(0o600)
                with ZipFile(stream,"w") as out:
                    out.write(snap,"studio.db")
                    for f in data.glob("*/*"):
                        name = f.relative_to(data).as_posix()
                        if MEDIA.fullmatch(name) and f.is_file():
                            if f.parent.is_symlink() or f.is_symlink() or f.resolve().parent.parent != data.resolve():
                                raise ValueError("Link externo recusado.")
                            out.write(f,name)
            except BaseException:
                stream.close()
                archive.unlink(missing_ok=True)
                raise


def restore(archive, target):
    if target.exists() or target.is_symlink():
        raise FileExistsError("Restaure em uma pasta nova.")
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        data=Path(tmp)
        with ZipFile(archive) as z:
            if "studio.db" not in z.namelist():
                raise ValueError("Banco ausente.")
            if sum(f.file_size for f in z.infolist()) + 104857600 > shutil.disk_usage(data).free:
                raise ValueError("Espaço insuficiente.")
            for item in z.infolist():
                name=item.filename
                if name!="studio.db" and not MEDIA.fullmatch(name):
                    raise ValueError("Arquivo não permitido.")
                file=data/name
                file.parent.mkdir(mode=0o700,exist_ok=True)
                with z.open(item) as src, file.open("xb") as dst:
                    shutil.copyfileobj(src,dst)
        with closing(sqlite3.connect(data/"studio.db")) as c:
            validate(c,data)
            with c:
                c.execute("DELETE FROM sessions")
                c.execute("DELETE FROM social_state")
                if c.execute("select 1 from sqlite_master where type='table' and name='google_flows'").fetchone():
                    c.execute("DELETE FROM google_flows")
                c.execute("DELETE FROM heartbeat")
                c.execute("UPDATE publications SET status='paused',reason='Revise após a restauração.' WHERE status='scheduled'")
                c.execute("UPDATE publications SET status='uncertain',reason='Confira o envio na rede.' WHERE status='sending'")
        data.rename(target)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="action",required=True)
    sub.add_parser("create").add_argument("archive",type=Path)
    recover=sub.add_parser("restore")
    recover.add_argument("archive",type=Path)
    recover.add_argument("target",type=Path)
    args=parser.parse_args()
    load_dotenv(ROOT/".env")
    if args.action=="create":
        create(ROOT/os.getenv("ZFLOW_DATA","data"),args.archive)
        print("Cópia criada. Guarde o ZIP em armazenamento privado e criptografado.")
    else:
        restore(args.archive,args.target)
        print("Dados recuperados. Configure ZFLOW_DATA e revise os agendamentos.")
