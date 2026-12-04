# Research method, coverage and limits

## Scope and completion standard

The request was a comprehensive public-source dossier on PixMob hacking, especially controlling the local RF Tourmaline by recovering its protocol. Research was collected on 2026-11-28. Completion means a navigable local knowledge base, primary-source pointers, explicit outcomes/uncertainties, retained important evidence, and reviewed file-level checks. It does not mean every page on the internet was available, every fork was diffed, or every implementation was tested on hardware.

The teardown record and instrument plan established the project’s hardware identity and evidence baseline. This public-source research phase used passive checks only.

## Research and review

Three investigations covered RF protocol and captures, the IR and Bluetooth ecosystem, and multilingual research. The review reopened pivotal sources, checked contradictory claims and reran the passive checks. The evidence status belongs to each cited result.

## Search coverage

The three detailed logs preserve queries, pivots and access failures:

- [RF_SEARCH_LOG.md](agents/RF_SEARCH_LOG.md)
- [IR_SEARCH_LOG.md](agents/IR_SEARCH_LOG.md)
- [COMMUNITY_SEARCH_LOG.md](agents/COMMUNITY_SEARCH_LOG.md)

Supervisor searches included `PixMob protocol reverse engineering GitHub`, `PixMob Tourmaline reverse engineering RF github`, `PixMob Tourmaline protocol hack 915 868`, `PixMob patent infrared radio protocol wristband Eski`, `site.pixmob.com technology RF infrared Waveband`, `"pixmob" "esphome" "waveband"`, `"PixMob" "protocol" "pdf" academy`, `"PixMob" "CMT2210LH"`, `pixmob hacking gitlab codeberg gitee`, and `pixmob reverse engineering forum eevblog hackrf`. Noise, copied summaries and unrelated patents were not used to substantiate technical claims.

Language/region searches covered English, Spanish, Portuguese, French, German, Dutch, Japanese, Korean, Chinese and Malay/Singapore leads. A Finnish project was also inspected. Useful technical evidence was unevenly distributed. No Korean-, Chinese- or Malay-language technical result was promoted to a confirmed outcome when the search only produced event or vendor material. English-language work from Singapore, China-linked repositories or a Brazilian event is not automatically labelled as written in the local language.

Sources included GitHub repositories/issues/comments/attachments/wiki pages, author blogs, Reddit, Arduino and electronics discussions, Hackaday comments, Hackster and other maker leads, creator video descriptions, manufacturer documents, patent text and regulatory filing indexes. GitLab/Gitee/Codeberg searches did not establish another independent PixMob implementation in the inspected results. PIXMOD Discord invitations were retained as leads, but private member history was not accessed. Social/video descriptions were labelled distinctly from watched video or inspected transcripts.

## Repository inventory and source preservation

GitHub's non-fork `pixmob` repository search returned **63** entries in one page, with `incomplete_results: false`. The `pixmob fork:only` search returned **127** entries in two pages. These are search results, not counts of independently validated projects; four non-fork name-collision candidates were excluded from technical evidence. The query may miss relevant repositories whose searchable metadata does not mention PixMob; linked work such as ABOVISP and Ghidra modules is captured in the specialist source registries.

The GitHub connector rejected the global `search/repositories` URL as unsupported. Ordinary public REST access supplied the inventory. Relevant issue/file reads used the connector where available; raw public files and repository snapshots supplied reproducible local artifacts. This was an access-method fallback, not an attempt to bypass private-repository restrictions.

`collect_repository_readmes.py` retrieved **48** READMEs and saved the URL, retrieval timestamp, SHA-256 and byte count. Fifteen repositories lacked a README at the common paths tried; they remain links in the catalog. A successful download is labelled as such, not automatically as a full review. The source manifest records the original wording by hash and a verified commit URL for every available snapshot. The dossier and review log preserve corrections. The release downloads optional snapshots on demand.

The RF evidence bundle retains pinned protocol sources, wiki material, captures/data and issue attachments needed for the passive checks. The IR bundle retains the reviewed codec/docs and preset-check inputs. Source manifests identify where the files came from. Existing licenses and attribution must be retained if code is reused. No blanket license is granted to articles, linked media, proprietary firmware or the brand itself.

`build_catalog.py` generates the source index, repository catalog, outbound-link leads and combined JSON without network access. Outbound links include unreviewed videos, dependencies, badges and media; they are **discovery leads**, not evidence of successful hardware control. The issue inventory records titles, public URLs, status, dates and opening-body hashes. The specialist logs preserve the authored findings from inspected comments.

## Access limits and rejected shortcuts

- PixMob School protocol PDF: useful indexed excerpt; web fetch returned 502 and direct download failed. Full slides not read.
- Some FCC mirror pages failed with 403. Accessible `fccid.io` filing indexes were used. Metadata-only confidential schematics are not available evidence. Reading an exhibit landing page did not count as reading the entire PDF.
- Some rendered GitHub pages failed while the same public raw file was accessible. Revisions and access paths are recorded where available.
- A restricted Heise lead was not treated as inspected, and a forum-attached printout was not used to bypass the restriction.
- Video descriptions or author-linked demos are not claims that the entire video was watched. The specialist logs state the distinction.
- Manufacturer event pages establish product-family context, not regional frequency or compatibility for every souvenir.
- Similar receiver ICs in CrowdSync, Xylobands or other devices do not establish PixMob payload compatibility.
- A repository's tests or claims are not physical reproduction. The local checks here are expressly offline.

## Evidence hierarchy and update procedure

Prefer raw measurements plus identifiable hardware, firmware/source-derived algorithms with reproducible vectors, and first-person outcomes with stated setup. Use manufacturer documents for component limits and product identity. Treat secondary coverage as navigation, anonymous comments as attributed reports, and unmatched screenshots/descriptions as leads.

For future additions record the exact model/PCB, region, crystal, source URL/revision/date, retrieval status, attempted method, result, cause if actually isolated, and remaining uncertainty. Preserve failed controls and contradictory reports. Update the root dossier and review log when a claim is superseded. Re-run `python research/build_catalog.py` after changing the source registries. Do not re-label the local specimen as controlled until its actual receiver/optical evidence exists.
