"""Validate the local research package without contacting or controlling hardware."""
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parent
errors = []
required = {'id', 'title', 'url', 'kind', 'language', 'access_status', 'key_findings', 'limitations'}
registries = [ROOT / 'data/supervisor_sources.json', *sorted((ROOT / 'agents').glob('*_sources.json'))]
source_count = 0
for path in registries:
    records = json.loads(path.read_text(encoding='utf-8-sig'))
    ids = set()
    for record in records:
        source_count += 1
        if required - record.keys():
            errors.append(f'{path.name}: missing {sorted(required - record.keys())}')
        if record.get('id') in ids:
            errors.append(f'{path.name}: duplicate ID {record.get("id")}')
        ids.add(record.get('id'))
        if not str(record.get('url', '')).startswith(('https://', 'http://')):
            errors.append(f'{path.name}: non-web source URL {record.get("url")}')

docs = [PROJECT / 'PIXMOB_DOSSIER.md', *sorted(ROOT.glob('*.md')), *sorted((ROOT / 'agents').glob('*.md')), ROOT / 'sources/README.md']
optional = {ROOT / row['local_path'] for row in json.loads((ROOT / 'data/repository-readme-manifest.json').read_text(encoding='utf-8')) if row.get('local_path')}
for bundle, key in (('rf-evidence', 'path'), ('ir-firmware-evidence', 'archive_path')):
    base = ROOT / 'sources' / bundle
    optional.update(base / row[key] for row in json.loads((base / 'manifest.json').read_text(encoding='utf-8')))
optional.update(ROOT / row['path'] for row in json.loads((ROOT / 'sources/vendor-manifest.json').read_text(encoding='utf-8')))
link_count = 0
optional_links = 0
for path in docs:
    for link in re.findall(r'(?<!!)\[[^\]]*\]\(([^)]+)\)', path.read_text(encoding='utf-8')):
        target = link.strip('<>').split('#')[0]
        if not target or re.match(r'^[a-z]+:', target):
            continue
        link_count += 1
        linked = (path.parent / unquote(target)).resolve()
        if not linked.exists():
            if linked in optional or any(linked in source.parents for source in optional):
                optional_links += 1
            else:
                errors.append(f'{path.relative_to(PROJECT)}: missing {target}')

snapshots = json.loads((ROOT / 'data/repository-readme-manifest.json').read_text(encoding='utf-8'))
hash_count = 0
for item in snapshots:
    if not item.get('local_path'):
        continue
    path = ROOT / item['local_path']
    if not item.get('pinned_url') or not item.get('commit'):
        errors.append(f'Missing verified upstream revision: {item["local_path"]}')
    if not path.is_file():
        continue
    if hashlib.sha256(path.read_bytes()).hexdigest() != item['sha256']:
        errors.append(f'Changed README snapshot: {item["local_path"]}')
    hash_count += 1

result = {'status': 'PASS' if not errors else 'FAIL', 'source_registers': len(registries), 'source_records': source_count, 'authored_markdown_files': len(docs), 'local_file_links_checked': link_count, 'readme_snapshot_hashes_checked': hash_count, 'optional_links_requiring_fetch': optional_links, 'errors': errors, 'limits': 'Checks local file targets, not remote URL availability or Markdown fragment anchors. Specialist validators check retained protocol data. No hardware validation.'}
(ROOT / 'data/validation-results.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
print(json.dumps(result, indent=2))
raise SystemExit(bool(errors))
