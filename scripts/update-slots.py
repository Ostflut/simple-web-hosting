"""Regenerate the additional independent HA add-ons after runtime changes."""
from pathlib import Path
import shutil

root = Path(__file__).resolve().parents[1]
source = root / 'node_runtime'
for number in (2, 3, 4):
    target = root / f'node_runtime_{number}'
    target.mkdir(exist_ok=True)
    for name in ('manager.py', 'repair_permissions.py', 'Dockerfile', 'README.md', 'DOCS.md', 'CHANGELOG.md'):
        shutil.copyfile(source / name, target / name)
    config = (source / 'config.yaml').read_text()
    config = config.replace('name: Node Web Runtime (experimentell)', f'name: Node Web Runtime {number} (experimentell)')
    config = config.replace('slug: node_web_runtime\n', f'slug: node_web_runtime_{number}\n')
    (target / 'config.yaml').write_text(config)
