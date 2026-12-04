# PixMob research and reproducibility

The [dossier](../PIXMOB_DOSSIER.md) connects device identification, published protocol work and the local optical bench. The [outcome matrix](OUTCOME_MATRIX.md) includes rejected methods, null results and limitations. The [source index](SOURCE_INDEX.md), [repository catalog](REPOSITORY_CATALOG.md) and [review log](REVIEW_LOG.md) distinguish primary evidence, related hardware and discovery leads.

## Offline checks

The controller and codec use the bundled six-to-eight-bit protocol table. The following commands need Python and no radio or source downloads.

```sh
python research/sources/rf-evidence/verify_rf.py --codec-only
python research/build_catalog.py
python research/validate_dossier.py
```

The catalog rebuild uses the bundled link index when the optional README snapshots are absent. It checks the snapshot hashes before recrawling any downloaded README text. The validator reports optional local links that will resolve after retrieval. The repository metadata collectors preserve public researcher attribution and use public URLs. The original discovery totals describe that search, while the checked-in catalogs omit local-endpoint example links and unnecessary API metadata.

## Restore upstream inputs

`fetch_sources.py` restores the exact documented paths and verifies sizes and SHA-256. Python 3.10+ and HTTPS access are required. The RF archive includes wiki pages pinned to a Git commit and needs Git as well. The script reads upstream code as data where needed. Existing files with different content are preserved and reported as mismatches. `--destination` takes a research directory for an isolated restore.

| Command | What it restores |
| --- | --- |
| `python research/fetch_sources.py --bench` | Pinned RF source archive, show captures, wiki pages and issue attachments for full RF replay |
| `python research/fetch_sources.py --ir` | Pinned IR codec, documentation and preset data |
| `python research/fetch_sources.py --readmes` | The 48 repository README snapshots, each at a verified Git commit |
| `python research/fetch_sources.py --vendor` | The HopeRF receiver datasheet by manufacturer URL and SHA-256 |
| `python research/fetch_sources.py --all` | All four sets |

After restoring RF sources, run `python research/sources/rf-evidence/verify_rf.py` for the full passive archive checks and `python -m bench corpus --set detroit` to reconstruct the Detroit corpus. See the [RF reproducibility log](agents/RF_SEARCH_LOG.md) and [IR reproducibility log](agents/IR_SEARCH_LOG.md) for what those checks establish. The live bench still requires the hardware and controls described in the [bench guide](../bench/README.md).

The [source archive notes](sources/README.md) document licensing and which upstream records are restored on demand.
