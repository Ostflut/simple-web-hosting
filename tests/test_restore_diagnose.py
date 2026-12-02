import importlib.util
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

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
            with patch.object(m, 'ROOT', root), redirect_stdout(out):
                m.main()
            self.assertIn('drwx------', out.getvalue())
            self.assertIn('live-Ziel entspricht nicht', out.getvalue())
            self.assertNotIn('/outside', out.getvalue())
