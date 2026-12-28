"""Windows-only checks of the local watchdog's backup policy."""
import logging
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import core
import local_controller as local


@unittest.skipUnless(__import__('os').name == 'nt', 'Windows only')
class Controller(unittest.TestCase):
    def test_single_instance_guard(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(local, 'RUNTIME', root), patch.object(local, 'LOCK', root / 'instance.lock'):
                guard = local.lock_instance()
                self.assertIsNotNone(guard)
                try:
                    self.assertTrue(local.manager_running())
                finally:
                    guard.close()
                self.assertFalse(local.manager_running())

    def test_backup_once_per_day(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'data').mkdir()
            with patch.object(local, 'ROOT', root), patch.object(core, 'DATA', root / 'data'):
                core.init()
                local.backup_if_due(logging.getLogger('test-local-controller'))
                self.assertEqual(len(list((root / 'backups').glob('*.zip'))), 1)
                local.backup_if_due(logging.getLogger('test-local-controller'))
                self.assertEqual(len(list((root / 'backups').glob('*.zip'))), 1)

