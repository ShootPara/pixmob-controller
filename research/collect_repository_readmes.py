"""Read-only public-source collection. Does not install or execute repository code."""
import concurrent.futures
import datetime
import hashlib
import json
from pathlib import Path
import urllib.request
import urllib.error

ROOT = Path(__file__).resolve().parent
catalog = json.loads((ROOT / 'data/github-repository-search.json').read_text(encoding='utf-8-sig'))
destination = ROOT / 'sources/repository-readmes-current'
destination.mkdir(parents=True, exist_ok=True)

def collect(repo):
    result = {key: repo.get(key) for key in ('full_name', 'html_url', 'description', 'default_branch', 'pushed_at', 'fork', 'archived', 'license')}
    result['accessed_at'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    result['attempts'] = []
    for filename in ('README.md', 'readme.md', 'README.MD', 'README.rst', 'README'):
        url = f"https://raw.githubusercontent.com/{repo['full_name']}/{repo['default_branch']}/{filename}"
        try:
            request = urllib.request.Request(url, headers={'User-Agent': 'PixMob-public-research/1.0'})
            with urllib.request.urlopen(request, timeout=20) as response:
                data = response.read(2_000_001)
            if len(data) > 2_000_000:
                raise ValueError('README exceeds collection limit')
            data.decode('utf-8-sig')
            path = destination / (repo['full_name'].replace('/', '__') + '.md')
            path.write_bytes(data)
            result.update(status='readme_downloaded_not_necessarily_reviewed', readme_url=url,
                          local_path=str(path.relative_to(ROOT)).replace('\\', '/'),
                          sha256=hashlib.sha256(data).hexdigest(), bytes=len(data))
            return result
        except urllib.error.HTTPError as error:
            result['attempts'].append({'url': url, 'status': error.code})
            if error.code not in (404,):
                break
        except Exception as error:
            result['attempts'].append({'url': url, 'error_type': type(error).__name__})
            break
    result['status'] = 'no_readme_retrieved'
    return result

with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
    results = list(pool.map(collect, catalog['items']))
(ROOT / 'data/repository-readme-current.json').write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding='utf-8')
print(json.dumps({'repositories': len(results), 'readmes_downloaded': sum('local_path' in x for x in results), 'missing': [x['full_name'] for x in results if 'local_path' not in x]}, indent=2))
