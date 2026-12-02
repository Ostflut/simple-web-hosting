import importlib.util
import io
import tempfile
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / 'webhosting'))

spec = importlib.util.spec_from_file_location('restore_diagnose', Path(__file__).parents[1] / 'webhosting' / 'restore_diagnose.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class RestoreDiagnosticTests(unittest.TestCase):
    def test_metadata_without_following_external_link(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / 'sites'
            base = root / 'test.example.com'
            base.mkdir(parents=True)
            base.chmod(0o700)
            (base / 'live').symlink_to('/outside')
            out = io.StringIO()
            with patch.object(m, 'ROOT', root), patch.object(m, 'repair'), patch.object(m.os, 'fchown'), patch.object(m.pwd, 'getpwnam', return_value=SimpleNamespace(pw_uid=100, pw_gid=101)), redirect_stdout(out):
                m.main()
            self.assertIn('drwx------', out.getvalue())
            self.assertIn('live-Ziel entspricht nicht', out.getvalue())
            self.assertNotIn('/outside', out.getvalue())
