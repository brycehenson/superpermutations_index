# Superpermutation index

A file-based collection of superpermutations with a Python class to read, extend
and check it. A superpermutation on *n* symbols is a string that contains every
permutation of those symbols as a contiguous substring.

| Symbols | Length | Entries |
| ---: | ---: | ---: |
| 6 | 872 | 1 |
| 6 | 873 | 1 |
| 7 | 5,905 | 98 |
| 7 | 5,906 | 220 |
| 7 | 5,907 | 1 |
| 7 | 5,908 | 1 |
| 7 | 5,912 | 1 |
| 7 | 5,913 | 1 |

## Layout

```text
data/n7/5905/0ace48a5d067.txt    the sequence, one line of digits
data/n7/5905/0ace48a5d067.json   its metadata
```

Symbols are zero-based, so seven symbols are written `0` to `6`. One digit per
symbol limits the format to ten symbols.

## When two sequences are the same

Renaming the symbols or reversing the string does not make a new
superpermutation. Each entry is stored in canonical form:

1. Rename symbols to `0`, `1`, `2`, ... in order of first appearance.
2. Do the same to the reversed string.
3. Keep whichever result sorts first.

The ID is the first 12 hex digits of the SHA-256 of that form, without the
newline. Equivalent sequences therefore always get the same ID.

## Python

Python 3.11 or later, with no other dependencies. Install with `pip install -e .`.

```python
from superperm_db import SuperpermDatabase, derive_kernel

db = SuperpermDatabase()  # or SuperpermDatabase("path/to/data")
db.lengths(7)  # [5905, 5906, 5907, 5908, 5912, 5913]
entry = db.shortest(7)[0]
entry.sequence, entry.metadata.discovery_author
db.get("0ace48a5d067")  # by ID
db.find(sequence)  # by content, relabeled or reversed; None if absent
derive_kernel(sequence)  # Kernel(text, note), where text is None if there is no kernel
db.add(sequence, metadata)  # rejects invalid and duplicate sequences
db.check()  # list of problems, empty when all is well
```

## Command line

```bash
superperm-db list -n 7 --length 5905
superperm-db find word.txt
superperm-db kernel word.txt        # derive the Egan kernel, or say why there is none
superperm-db add word.txt metadata.json
superperm-db check              # or: check structure | validity | uniqueness
```

To contribute, run `add` and commit the two new files. Any symbols and either
direction are accepted.

## Metadata

Every field is required. Use `null` where the table allows it.

| Field | Meaning |
| --- | --- |
| `discovery_date` | `YYYY`, `YYYY-MM` or `YYYY-MM-DD`, or `null` |
| `discovery_author` | List of names, including independent finders |
| `discovery_info` | How it was found |
| `source` | Where this copy came from |
| `source_url` | Link to the source, or `null` |
| `other_database_ids` | `oeis` and `superpermutations.com`, each an ID or `null`. Others may be added |
| `repeated_permutations` | Permutation windows beyond the first occurrence of each. `add` computes it and CI checks it |
| `egan_kernel` | Kernel derived from the sequence, or `null` if the route has none. `add` computes it and CI checks it |
| `egan_kernel_note` | Whether the kernel is palindromic, or why the route cannot be expressed as one. `add` computes it and CI checks it |
| `aliases` | Earlier file names of equivalent sequences |

No `oeis` IDs are recorded.

### Egan kernels

A rotation block is the *n* cyclic shifts of one permutation. A kernel is a route
through whole blocks, written in Greg Egan's notation:

- Each digit, from 1 to *n* − 1, counts the blocks in a segment joined by cost-two jumps.
- Adjacent digits are joined by a cost-three jump, and a dash is a cost-four jump.
- A jump of cost *k* moves the first *k* symbols to the end in reverse order.

The full sequence is the kernel with 2-cycles attached. Each replaces one rotation
step by a cost-two detour through *n* − 2 more blocks. `derive_kernel` collapses
those detours and reads off what remains, in the direction of the stored sequence.

`egan_kernel_note` says whether the kernel is palindromic, meaning that its
notation reads the same backwards, dashes included. This does not by itself make
the whole sequence symmetric.

Some routes cannot be written this way, and the note says why:

- They repeat a permutation, but a kernel with 2-cycles visits each one once.
- They have a jump of cost five or more.
- They have a different jump of the same cost. After `1234567`, a kernel's
  cost-three jump always gives `4567321`, but some words here go to `4567312`.

A derived kernel need not be the one used in the discovery. For the 5,908 word it
is the single segment `5`, and the 5,912 word has no 2-cycles, so its kernel is
the whole route.

## Checks

GitHub Actions runs these on pull requests and on pushes to `main`.

| Job | Checks |
| --- | --- |
| structure | Folder and file names, file pairs, file formats, metadata fields |
| validity | Symbols, length, every permutation present, repeat count, kernel |
| uniqueness | Canonical form, ID, no entry equivalent to another |
| test, lint | pytest and Ruff |

## Sources

Entries were collected from
[brycehenson/superpermutations](https://github.com/brycehenson/superpermutations),
where the aliases refer to paths under `reference_data/`. IDs, credits and dates
for published words follow the [Superpermutation Almanac](https://superpermutations.com/)
by Jay Pantone and contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/),
and [Greg Egan's superpermutations page](https://www.gregegan.net/SCIENCE/Superpermutations/Superpermutations.html).
Every word the Almanac listed for six and seven symbols on 2026-12-25 is included and
links to its Almanac page.
The 5,906 words include Greg Egan's 83 from 2019 and abalint's 134 from 2026, from
[superpermutators/superperm](https://github.com/superpermutators/superperm/tree/master/superpermutations/7),
a repository under AGPL-3.0. Three more are from
[Tomaz Kristan's posts](https://groups.google.com/g/superpermutators/c/fE1bh4hkDYg) of July 2026.
Listing a word here makes no claim that it was the first of its kind.

## Licence

Copyright (C) 2026 Bryce Henson.

- **Data**, meaning everything in `data/`: [CC BY-SA 4.0](LICENSE-DATA). Give
  credit, and share adapted versions under the same or a compatible licence.
- **Everything else**, including the code: [GPL-3.0-or-later](LICENSE). Keep the
  notices, and provide the source under the GPL when you distribute it.

The data licence covers the contributions made here. Published words remain
credited to the finders named in `discovery_author`, and material from the
Superpermutation Almanac remains under CC BY 4.0. Please keep those credits.
See [CITATION.cff](CITATION.cff) to cite the index.
