import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / 'webhosting'))
from repair_permissions import repair


class RepairTests(unittest.TestCase):
    def test_nested_data_symlink_and_repeat(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / 'data'
            nested = root / 'nested'
            nested.mkdir(parents=True)
            data = nested / 'database.sqlite'
            data.write_text('persistent')
            data.chmod(0o400)
            outside = Path(temp) / 'outside'
            outside.write_text('outside')
            outside.chmod(0o400)
            (root / 'link').symlink_to(outside)
            repair(root, os.getuid(), os.getgid())
            repair(root, os.getuid(), os.getgid())
            self.assertEqual(data.read_text(), 'persistent')
            self.assertEqual(data.stat().st_mode & 0o777, 0o600)
            self.assertEqual(outside.stat().st_mode & 0o777, 0o400)
            self.assertTrue((root / 'link').is_symlink())

    def test_hardlink_is_not_modified(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / 'data'
            root.mkdir()
            outside = Path(temp) / 'outside'
            outside.write_text('unchanged')
            os.link(outside, root / 'hardlink')
            with self.assertRaisesRegex(RuntimeError, 'Hardlinks'):
                repair(root, os.getuid(), os.getgid())
            self.assertEqual(outside.read_text(), 'unchanged')
