import unittest
from pathlib import Path


class SlotTests(unittest.TestCase):
    def test_slots_use_identical_runtime(self):
        root = Path(__file__).parents[1]
        for number in (2, 3, 4):
            slot = root / f'node_runtime_{number}'
            for name in ('manager.py', 'repair_permissions.py', 'Dockerfile'):
                self.assertEqual((root / 'node_runtime' / name).read_bytes(), (slot / name).read_bytes())
            config = (slot / 'config.yaml').read_text()
            self.assertIn(f'slug: node_web_runtime_{number}', config)
            self.assertIn('backup: cold', config)
