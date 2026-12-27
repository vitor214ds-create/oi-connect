import os,unittest,tempfile,sqlite3
from unittest.mock import patch
from pathlib import Path
from dotenv import dotenv_values
from cryptography.fernet import Fernet
import local_setup,core,social

class Setup(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ,{'ZFLOW_TOKEN_KEY':''}))
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.app=self.root/'oi-connect-test'
        self.app.mkdir()
        self.data=self.root/'data'
        self.data.mkdir()
        self.enterContext(patch.object(core,'DATA',self.data))
    def test_key_backup(self):
        cfg=local_setup.configure(self.root,self.app)
        key=dotenv_values(cfg)['ZFLOW_TOKEN_KEY']
        Fernet(key)
        core.init()
        social.init()
        local_setup.configure(self.root,self.app)
        self.assertEqual(dotenv_values(cfg)['ZFLOW_TOKEN_KEY'],key)
        self.assertEqual(len(list((self.root/'backups').glob('*.zip'))),1)
        (self.root/'versao.txt').write_text(self.app.name)
        local_setup.configure(self.root,self.app)
        self.assertEqual(len(list((self.root/'backups').glob('*.zip'))),1)
    def test_do_not_rotate(self):
        core.init()
        social.init()
        with core.db() as c:
            c.execute("insert into social_accounts values('1','a','YouTube','x','n','s',NULL,NULL,?)",(b"invalid",))
        with self.assertRaises(RuntimeError):local_setup.configure(self.root,self.app)
        self.assertFalse(dotenv_values(self.root/'.env').get('ZFLOW_TOKEN_KEY'))
    def test_migrate(self):
        key=Fernet.generate_key().decode()
        (self.app/'.env').write_text('ZFLOW_TOKEN_KEY='+key)
        cfg=local_setup.configure(self.root,self.app)
        self.assertEqual(dotenv_values(cfg)['ZFLOW_TOKEN_KEY'],key)
    def test_video(self):
        local_setup.media()

    def test_private_settings(self):
        config=local_setup.configure(self.root,self.app)
        before=dotenv_values(config)
        local_setup.edit_settings(config,{"META_CLIENT_SECRET":"private-test","META_VERSION":"v24.0"})
        with self.assertRaises(ValueError):
            local_setup.edit_settings(config,{"META_VERSION":"wrong","META_CLIENT_SECRET":"discard"})
        with self.assertRaises(ValueError):
            local_setup.edit_settings(config,{"ZFLOW_TOKEN_KEY":"discard"})
        env=dotenv_values(config)
        self.assertEqual(env["META_CLIENT_SECRET"],"private-test")
        self.assertEqual(env["ZFLOW_TOKEN_KEY"],before["ZFLOW_TOKEN_KEY"])
        with patch.dict(os.environ,env):
            self.assertNotIn('private-test',str(social.setup_status('Instagram')))
