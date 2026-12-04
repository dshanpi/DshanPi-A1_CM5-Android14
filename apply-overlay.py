#!/usr/bin/env python3
"""Apply the reviewed CM5 files to their matching SDK baseline."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tarfile
from datetime import datetime, timezone

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('sdk', type=Path, help='Android SDK root')
parser.add_argument('--check', action='store_true', help='Only verify source compatibility')
args = parser.parse_args()
root = args.sdk.resolve(strict=True)
bundle = Path(__file__).resolve().parent
assert (root / 'build/envsetup.sh').is_file(), 'Not an Android SDK root'
manifest = json.loads((bundle / 'source-manifest.json').read_text())

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

pending = []
errors = []
for entry in manifest['files']:
    relative = entry['path']
    target = root / relative
    source = bundle / 'overlay' / relative
    assert target.resolve().is_relative_to(root), relative
    assert source.resolve().is_relative_to(bundle / 'overlay'), relative
    assert digest(source) == entry['sha256'], f'Corrupt bundle: {relative}'
    current = digest(target) if target.is_file() else None
    if current == entry['sha256']:
        continue
    if current not in [entry['baseline_sha256']] + entry.get('previous_sha256', []):
        errors.append(relative)
    else:
        pending.append((source, target, entry))
if errors:
    raise SystemExit('SDK files differ from the reviewed baseline; no files changed:\n' + '\n'.join(errors))
print(f'Compatible SDK: {len(pending)} files need updating.')
if args.check or not pending:
    raise SystemExit(0)

backup_dir = root / 'out/cm5-overlay-backups'
backup_dir.mkdir(parents=True, exist_ok=True)
stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
backup = backup_dir / f'{stamp}.tar.gz'
with tarfile.open(backup, 'x:gz') as archive:
    for _, target, entry in pending:
        if target.exists():
            archive.add(target, arcname=entry['path'])
(backup_dir / f'{stamp}.json').write_text(json.dumps(
    {'created_paths': [entry['path'] for _, target, entry in pending if not target.exists()]}, indent=2))
for source, target, entry in pending:
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    target.chmod(entry['mode'])
print(f'Applied {len(pending)} files. Original files backed up to {backup}')
