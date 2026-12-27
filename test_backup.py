from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile
import backup
import core
import schedule
import social


class BackupTests(unittest.TestCase):
    def test_restore(self):
        with TemporaryDirectory() as tmp:
            base=Path(tmp)
            old, archive, new = base/"old", base/"test.zip", base/"new"
            old.mkdir()
            with patch.object(core,"DATA",old):
                core.init()
                schedule.init()
                social.init()
                uid=core.ident()
                mid=core.ident()
                (core.folder(uid)/mid).write_bytes(b"clip")
                with core.db() as c:
                    c.execute("INSERT INTO users(id,email) VALUES (?,?)",(uid,"a@example.org"))
                    c.execute("INSERT INTO media(id,uid) VALUES (?,?)",(mid,uid))
                    c.execute("INSERT INTO sessions VALUES ('token',?,42)",(uid,))
                    c.execute("""INSERT INTO publications(id,uid,media_id,platform,account,destination,due,status,info,batch)
                        VALUES ('test',?,?,'YouTube','id','id',123,'scheduled','{}','demo')""",(uid,mid))
                backup.create(old,archive)
                backup.restore(archive,new)
                with self.assertRaises(FileExistsError):
                    backup.restore(archive,old)
                with core.db() as c:
                    self.assertIsNotNone(c.execute("SELECT * FROM sessions").fetchone())
            with patch.object(core,"DATA",new),core.db() as c:
                self.assertEqual((new/uid/mid).read_bytes(),b"clip")
                self.assertIsNone(c.execute("SELECT * FROM sessions").fetchone())
                self.assertEqual(c.execute("SELECT status FROM publications").fetchone()[0],"paused")

    def test_escape(self):
        with TemporaryDirectory() as tmp:
            base=Path(tmp)
            archive=base/"bad.zip"
            with ZipFile(archive,"w") as z:
                z.writestr("studio.db",b"mock")
                z.writestr("../escape",b"mock")
            with self.assertRaises(ValueError):
                backup.restore(archive,base/"new")
            self.assertFalse((base/"escape").exists())
            self.assertFalse((base/"new").exists())
