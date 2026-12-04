"""Build navigable discovery indexes from retained evidence; no network access."""
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
readmes = json.loads((ROOT / 'data/repository-readme-manifest.json').read_text(encoding='utf-8'))
unrelated = {'billsomen/coding_test.pixmob', 'MeghanaSrinivas98/pixmob-devops', 'nitinakash1989/pixmob', 'dougpix/pixmobile'}
notes = {
 'danielweidman/pixmob-ir-reverse-engineering': 'Core capture/effect/hardware hub; its old unresolved-protocol notes are superseded in part by later work.',
 'jamesw343/PixMob_IR': 'Core IR firmware-derived protocol and NY8A dumper; model-specific.',
 'sueppchen/PixMob_waveband': 'Core CEMENT RF line code, CRC, effects, and EEPROM work; inspect wiki and implementation.',
 'weeknds/pixmob-wave2-flipper-zero': 'EU Wave2 generator/captures; Tourmaline discussion in issue 2.',
 'Guus245/pixmob-rf-controller': 'Waveband 4 gen2 replay and failed checksum/I2C hypotheses; read supervisor correction before using claims.',
 'bharvey88/esphome-pixmob': 'US CEMENT V1.1 Home Assistant controller; not tested on our Tourmaline.',
 'MustBeArt/PIXMOB-reversing': 'Separate BLE generation; firmware-derived advertising/manufacturer-data command work.',
 'yeokm1/reverse-engineering-ndp2016-wristband': 'Historical teardown and unfinished/unsuccessful IR brute-force route.',
 'yeokm1/ndp2019-wristband-teardown': 'Historical schematic and teardown, not a Tourmaline schematic.',
 'cra0/Pixmob-IR-Reversing': 'IR MCU identification and EEPROM effects/state investigation.',
 'HFO4/pixmob-web-controller': 'Phone IR web controller; physical IR emitter required.',
 'danielweidman/flipper-pixmob-ir-codes': 'IR ready-made effects; static review found four main-file checksum mismatches, see IR report.',
 'ximloke/pixmob-studio': 'Recent simulator/IR/RF application. Read hardware verification limits and 922.36 MHz sample identity.',
 'My5t3r10us/rf-light-pixmob-waveband': 'French CEMENT RF controller with useful hardware/boot debugging journal.',
 'KalleLan/PixmobOhjaus': 'Finnish EU CEMENT goal-light controller derived from established RF work.',
 'SkyThes/PixMob-bracelet-ESP32-C6-Controller': 'CEMENT controller port; reported ESP32-C6 SPI init issue/fix.',
 'Atomik31/Pixmob-live': 'French Wave2 ESP32-S3 frontend with Flipper RF backend.',
 'gijsn/esp32_pixmob_tx': 'SX127x OOK port for EU CEMENT; verify exact part-band mappings independently.',
 'LiminalEcho/pixmob-camarita-bad-bunny': 'Spanish/English IR Android/irplus badge instructions and first-person phone test.',
 'flane12/Resusitate-Bad-Bunny-DtMF-pixmob': 'Specific IR badge model identification; short README is not proof of complete control.',
 'xv0rtex/bb-pixmob-home': 'Spanish IR badge-to-home-automation project explicitly provisional color verification.',
 'RikyUnreal/pixmob-homeassistant-broadlink': 'IR X2 Gen3 Broadlink; documented checksum corrections.',
 'SquallLHeart/PixMob_Receiver': 'Reverse direction: WLED receives PixMob IR. Not a wristband transmitter.',
 'ttothebrown/pixmob-led-sync': 'Reverse direction: external costume follows a wristband; guide linked.',
 'goldeye1972/Tiny-PixMob-IR': 'Japanese ATtiny/megatinycore library marked work in progress.',
 'kev1nl1u/PixMobCTRL': 'Kotlin phone IR app marked work in progress.',
 'jfigge/pixuno': 'Replacement board; replacement hardware is not a native protocol success.',
 'chungtyler/pixmob-ir-mod': 'Minimal README; no success conclusion from it.',
 'homerkay1/pixmob_for_phone': 'Minimal README; no success conclusion from it.',
 'pieza/pixmob-controller': 'Empty README; no success conclusion from it.',
 'settwi/infrared-kernel-blaster': 'BCM2835 Linux kernel timing experiment; minimal README, not evidence of universal Pi support.',
}

def clean(value):
    if isinstance(value, (list, tuple)):
        value = '; '.join(str(item) for item in value)
    return str(value or '').replace('|', '\\|').replace('\n', ' ')

lines = ['# Repository discovery catalog', '', 'Collected 2026-11-28. GitHub search returned 63 non-fork matches. Four are excluded from technical evidence as unrelated/name-collision candidates. A retrieved README or repository description is not a tested implementation. See the specialist reports for reviewed claims.', '', 'The snapshot collector retrieved 48 README files; 15 repositories had no README at the common paths tried. A missing README does not mean a missing repository. The manifests retain HTTP outcomes and SHA-256 hashes. Each retrieved snapshot has a verified commit URL and SHA-256 in the manifest. The snapshots can be restored with `python research/fetch_sources.py --readmes`.', '', '| Repository | Lead / relevance | Capture | Last pushed (API metadata) |', '|---|---|---|---|']
for row in readmes:
    name = row['full_name']
    note = 'Excluded: unrelated application/name collision, no wristband evidence found in this pass.' if name in unrelated else notes.get(name, row.get('description') or 'Discovery lead; no success conclusion from metadata.')
    pinned = row.get('pinned_url')
    capture = f'[README at captured revision]({pinned})' if pinned else 'No common-path README retrieved; follow repository link'
    lines.append(f"| [{name}]({row['html_url']}) | {clean(note)} | {capture} | {row.get('pushed_at', '')} |")
lines += ['', '## Forks: pointers only', '', 'The separate `pixmob fork:only` search returned 127 results, retrieved in two pages. These are not 127 independent breakthroughs. No full fork diff or maintenance/security audit was performed. Use the original projects above first; forks may carry niche ports or fixes.', '', '| Fork | Description from API | Last pushed |', '|---|---|---|']
fork_rows = []
for path in sorted((ROOT / 'data').glob('github-fork-search-page*.json')):
    fork_rows.extend(json.loads(path.read_text(encoding='utf-8-sig'))['items'])
for row in fork_rows:
    lines.append(f"| [{row['full_name']}]({row['html_url']}) | {clean(row.get('description'))} | {row['pushed_at']} |")
(ROOT / 'REPOSITORY_CATALOG.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')

snapshots = [row for row in readmes if row.get('local_path') and row['full_name'] not in unrelated]
outbound_path = ROOT / 'data/readme-outbound-links.json'
if all((ROOT / row['local_path']).is_file() for row in snapshots):
    links = {}
    for row in snapshots:
        content = (ROOT / row['local_path']).read_bytes()
        if hashlib.sha256(content).hexdigest() != row['sha256']:
            raise ValueError(f"Snapshot hash changed: {row['local_path']}")
        for url in re.findall(r'https?://[^\s<>"\)\]]+', content.decode('utf-8-sig')):
            url = url.rstrip('.,;`')
            if not re.match(r'https?://(?:localhost|127\.0\.0\.1|192\.168\.\d+\.\d+)(?=[:/]|$)', url):
                links.setdefault(url, set()).add(row['full_name'])
    outbound = [{'url': url, 'linked_by': sorted(origins), 'status': 'discovered_link_not_automatically_reviewed'}
                for url, origins in sorted(links.items())]
    outbound_path.write_text(json.dumps(outbound, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
else:
    outbound = json.loads(outbound_path.read_text(encoding='utf-8'))
linklines = ['# Outbound resource leads from repository READMEs', '', 'Automatically extracted links, not a claim that every destination was read or worked. Includes media, dependencies, badges, community invites and unrelated navigation. Consult source registry access status before citing. This preserves leads that a keyword-only search can miss.', '', '| Link | Origin repositories |', '|---|---|']
for row in outbound:
    linklines.append(f"| [{clean(row['url'])}]({row['url']}) | {', '.join(row['linked_by'])} |")
(ROOT / 'OUTBOUND_LINKS.md').write_text('\n'.join(linklines) + '\n', encoding='utf-8')

source_files = [ROOT / 'data/supervisor_sources.json', *sorted((ROOT / 'agents').glob('*_sources.json'))]
sources = []
for path in source_files:
    records = json.loads(path.read_text(encoding='utf-8-sig'))
    if isinstance(records, dict):
        records = records.get('sources', records.get('entries', []))
    for record in records:
        record = dict(record)
        record['registry_file'] = str(path.relative_to(ROOT)).replace('\\', '/')
        sources.append(record)
(ROOT / 'data/all_sources.json').write_text(json.dumps(sources, ensure_ascii=False, indent=2), encoding='utf-8')
source_lines = ['# Reviewed sources and qualified discovery leads', '', 'Different agents may cite the same URL; those entries retain their different notes. URL count is not independent corroboration. Access labels distinguish full reads, snippets, blocked pages and metadata-only discoveries. Use the linked specialist reports for interpretation.', '', '| ID | Source | Language | Access | Finding / use | Limit |', '|---|---|---|---|---|---|']
for row in sources:
    source_lines.append(f"| {clean(row.get('id'))} | [{clean(row.get('title'))}]({row.get('url', '')}) | {clean(row.get('language'))} | {clean(row.get('access_status'))} | {clean(row.get('key_findings'))} | {clean(row.get('limitations'))} |")
(ROOT / 'SOURCE_INDEX.md').write_text('\n'.join(source_lines) + '\n', encoding='utf-8')
stats = {'nonfork_search_matches': len(readmes), 'readme_snapshots': sum('local_path' in r for r in readmes), 'excluded_name_collisions': len(unrelated), 'fork_metadata_records': len(fork_rows), 'outbound_url_leads': len(outbound), 'source_registry_records': len(sources), 'unique_registry_urls': len({x.get('url') for x in sources})}
(ROOT / 'data/catalog-stats.json').write_text(json.dumps(stats, indent=2), encoding='utf-8')
print(json.dumps(stats, indent=2))
