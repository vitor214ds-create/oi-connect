import unittest
import tempfile
from unittest.mock import patch
from pathlib import Path
from fastapi.testclient import TestClient
import app,core,os

class Hosting(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(core,"DATA",Path(self.enterContext(tempfile.TemporaryDirectory()))))
        self.enterContext(patch.dict(os.environ,{'ZFLOW_INVITE':'test-invitation-required-12345','ZFLOW_GOOGLE_LOGIN':'0'}))
        self.client=self.enterContext(TestClient(app.app))

    def test_private(self):
        self.assertEqual(self.client.get('/api/access').json(),{'google':False,'invite':True})
        payload={'email':'local@example.org','password':'test-only-000'}
        self.assertEqual(self.client.post('/api/auth/register',json=payload).status_code,403)
        self.assertEqual(self.client.get('/api/state').status_code,401)
        self.assertTrue(self.client.post('/api/auth/register',json={**payload,'invite':os.environ['ZFLOW_INVITE']}).is_success)
        self.assertTrue(self.client.get('/api/state').is_success)

    def test_no_secrets(self):
        self.assertEqual(set(self.client.get('/api/health').json()),{'server','worker','ffmpeg'})
        self.assertFalse(self.client.get('/api/health').json()['worker'])
        self.assertEqual(self.client.get('/api/login/google/start').status_code,403)
