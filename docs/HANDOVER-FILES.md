# Source and prototype inventory

**23 December 2026 UTC.** Paths are relative to the project root unless identified as prototype paths. This read-only comparison covers the local files at the holiday pause. No merge or source backup was made.

The [checksum list](HANDOVER-SHA256.txt) records 835 selected files as raw SHA-256, two spaces and a relative path. It covers the 804 verification inputs, nine differing prototype files, six logs, the archives and selected supporting records. It excludes user profiles and private CAD projects. It does not identify the contents of an entire Git revision.

## Two source trees

The main workspace contains 785 Python files under 31 package directories. The separate `.runtime/expand20/` copy contains 788. Of the shared paths, 779 have identical bytes and six differ. The prototype adds three paths. No main Python path is missing in the prototype. This comparison concerns Python files only.

In the table, prefix each prototype path with `.runtime/expand20/`. Digest columns show the first 16 hexadecimal characters. The [full list](HANDOVER-SHA256.txt) contains all 64 characters. A missing main file is marked New.

| Relative path | Main | Prototype | Review focus |
| --- | --- | --- | --- |
| `assembly/linked_extraction.py` | New | `418d42cf8f75e401` | Validate the donor selection, evaluate in donor coordinates and capture the held transform. |
| `assembly/links.py` | `55d3212d42d33504` | `5412421c4870b697` | Review link arguments, construction status, copies and relinking. |
| `core/history.py` | `a7d8a45f356dd623` | `82443814f9ae1a78` | Check recomputation, relative frames, missing references and output type. |
| `tests/integration/test_linked_extraction.py` | New | `972b78793f9b7e43` | Six prototype cases covering model and panel behavior. |
| `ui/extract_links.py` | New | `eca1e99c68b90dba` | Choose a donor occurrence and review the affected destination uses. |
| `ui/extract_tasks.py` | `fc17e8bbef8714ae` | `e4e939e57e6f9791` | Review shared local and cross-part extraction inputs, preview and commit. |
| `ui/link_tasks.py` | `eadd4adf7296b3d3` | `721eacdc479fe4b1` | Route link operations and review replacement behavior. |
| `ui/part.py` | `259a495f449da115` | `a202a69ddf93560f` | Check feature editing in the Part Navigator. |
| `ui/workspace.py` | `1b86ff7447268956` | `b8d1ff5c784b5a0d` | Preserve selection and edit context during dispatch. |

## Run logs

These logs live under the ignored `.runtime/` directory. Preserve them separately from any future test output. The [validation record](VALIDATION.md) identifies overlapping checks and the source fingerprint associated with the last published result.

| File | Observation | SHA-256 prefix |
| --- | --- | --- |
| `integrated-verify18.log` | Completed full regression | `c232799a509fa226` |
| `extract-ui-2.log` | 46 focused checks | `e21d8deb589594d4` |
| `spline-trim-1.log` | 29 focused checks | `cdf5fccc1bde0015` |
| `integrated-verify19.log` | Stopped after 868 successful results | `f26dfb0115ffcf1c` |
| `linked-ui-3.log` | Six prototype cases | `3e411867965a626c` |
| `linked-old-2.log` | Nine existing cases on the prototype | `a24c8ca6da7e0937` |

## How to check a restored copy

Use a complete local copy. For a single file, compare the full value from PowerShell with the corresponding line of the checksum list. For example, `Get-FileHash -LiteralPath .\.runtime\expand20\assembly\linked_extraction.py -Algorithm SHA256` reads the prototype file. A mismatch means the bytes have changed since this inventory. Keep both versions for review.

Line endings affect a raw file checksum. The [verification fingerprint](../verification/snapshot.py) uses a different calculation across relative paths and normalized file contents. Compare it with the source hashes in [Validation](VALIDATION.md), never with a single-file hash.

Before future integration, compare the live copies again, preserve any intervening edits and review the [expected results](../HANDOVER.md#cross-part-extraction). A digest verifies a copy. It cannot replace a backup.
