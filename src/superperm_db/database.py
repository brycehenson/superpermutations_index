"""Read, extend and check the folder tree of superpermutations."""

import json
import re
from collections.abc import Iterator
from dataclasses import dataclass, replace
from pathlib import Path

from superperm_db.core import (
    DIGITS,
    ID_LENGTH,
    MAX_N,
    canonical_form,
    count_windows,
    entry_id,
    relabel,
)
from superperm_db.kernel import derive_kernel
from superperm_db.metadata import Metadata

DEFAULT_ROOT = Path(__file__).resolve().parents[2] / "data"
"""The data folder of this repository, for a checkout or editable install."""
STEM = re.compile(rf"[0-9a-f]{{{ID_LENGTH}}}")


@dataclass(frozen=True)
class Entry:
    """One stored superpermutation."""

    id: str
    n: int
    length: int
    sequence: str
    metadata: Metadata
    path: Path
    """The sequence file. The metadata file has the same name ending in .json."""


@dataclass(frozen=True)
class Problem:
    """One failed check."""

    path: str
    """Location relative to the data folder."""
    message: str

    def __str__(self) -> str:
        return f"{self.path}: {self.message}"


def _folder_number(name: str, prefix: str = "") -> int | None:
    """Read a folder such as n7 or 5905, rejecting signs and leading zeros."""
    match = re.fullmatch(rf"{prefix}([1-9][0-9]*)", name)
    return int(match[1]) if match else None


def _read_sequence(path: Path) -> str:
    """Read a file holding one line of digits and a final newline."""
    raw = path.read_bytes()
    if not re.fullmatch(rb"[0-9]+\n", raw):
        raise ValueError("must hold one line of digits ending in a single newline")
    return raw[:-1].decode("ascii")


def _read_metadata(path: Path) -> Metadata:
    """Read and validate a metadata file."""
    return Metadata.from_dict(json.loads(path.read_text(encoding="utf-8")))


class SuperpermDatabase:
    """Superpermutations stored as ``n<symbols>/<length>/<id>.txt`` and ``.json``.

    The files are the only state, so changes on disk are always visible.

    Example:
        >>> db = SuperpermDatabase()
        >>> db.shortest(6)[0].length
        872
    """

    def __init__(self, root: Path | str = DEFAULT_ROOT) -> None:
        self.root = Path(root)
        if not self.root.is_dir():
            raise FileNotFoundError(f"no data folder at {self.root}")

    # Reading

    def __iter__(self) -> Iterator[Entry]:
        return self.entries()

    def __len__(self) -> int:
        return sum(1 for _ in self._sequence_paths())

    def __contains__(self, sequence: object) -> bool:
        return isinstance(sequence, str) and self.find(sequence) is not None

    def symbol_counts(self) -> list[int]:
        """Return the alphabet sizes that have entries."""
        return sorted({n for n, _, _ in self._sequence_paths()})

    def lengths(self, n: int) -> list[int]:
        """Return the stored lengths on n symbols, shortest first."""
        return sorted({length for k, length, _ in self._sequence_paths() if k == n})

    def entries(self, n: int | None = None, length: int | None = None) -> Iterator[Entry]:
        """Yield entries by n, length and ID, optionally filtered."""
        for k, size, path in self._sequence_paths():
            if n in (None, k) and length in (None, size):
                yield self._load(k, size, path)

    def shortest(self, n: int) -> list[Entry]:
        """Return every entry at the smallest stored length on n symbols."""
        lengths = self.lengths(n)
        return list(self.entries(n, lengths[0])) if lengths else []

    def get(self, identifier: str) -> Entry:
        """Return the entry with this ID.

        Raises:
            KeyError: If no entry has it.
        """
        for n, length, path in self._sequence_paths():
            if path.stem == identifier:
                return self._load(n, length, path)
        raise KeyError(identifier)

    def find(self, sequence: str) -> Entry | None:
        """Return the entry equal to a sequence up to relabeling and reversal."""
        form = canonical_form(sequence)
        path = self._path(form)
        if not path.is_file() or _read_sequence(path) != form:
            return None
        return self._load(len(set(form)), len(form), path)

    # Adding

    def add(self, sequence: str, metadata: Metadata) -> Entry:
        """Store the canonical form of a new superpermutation.

        The repeated permutations, the kernel and the kernel note are computed,
        replacing any values in the metadata.

        Raises:
            ValueError: If the sequence is not a superpermutation, an equivalent
                one is stored already, or the metadata is malformed.
        """
        form = canonical_form(sequence)
        if not form:
            raise ValueError("the sequence is empty")
        n = len(set(form))
        windows = count_windows(form, n)
        if windows.missing:
            raise ValueError(f"not a superpermutation: {windows.missing} permutations missing")
        kernel = derive_kernel(form)
        metadata = replace(
            metadata,
            repeated_permutations=windows.repeated,
            egan_kernel=kernel.text,
            egan_kernel_note=kernel.note,
        )
        if problems := metadata.problems():
            raise ValueError("; ".join(problems))
        path = self._path(form)
        if path.exists():
            if _read_sequence(path) == form:
                raise ValueError(f"equivalent to existing entry {path.stem}")
            raise ValueError(f"ID {path.stem} is taken by a different sequence")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.with_suffix(".json").write_text(metadata.to_json(), encoding="utf-8", newline="\n")
        path.write_text(form + "\n", encoding="ascii", newline="\n")
        return Entry(path.stem, n, len(form), form, metadata, path)

    # Checking

    def check(self) -> list[Problem]:
        """Run every check and return all problems, so an empty list is a pass."""
        return self.check_structure() + self.check_validity() + self.check_uniqueness()

    def check_structure(self) -> list[Problem]:
        """Check folder and file names, file pairs, formats and metadata fields."""
        problems = []
        for path in sorted(self.root.rglob("*")):
            message = self._structure_problem(path)
            if message:
                problems.append(self._problem(path, message))
        if not any(self._sequence_paths()):
            problems.append(Problem(".", "the database has no entries"))
        return problems

    def check_validity(self) -> list[Problem]:
        """Check symbols, lengths, coverage and the stored repeat counts and kernels."""
        problems = []
        for n, length, path in self._sequence_paths():
            try:
                sequence = _read_sequence(path)
            except (OSError, ValueError) as error:
                problems.append(self._problem(path, str(error)))
                continue
            if len(sequence) != length:
                problems.append(
                    self._problem(path, f"has length {len(sequence)}, but its folder says {length}")
                )
            if n > MAX_N or set(sequence) != set(DIGITS[:n]):
                problems.append(self._problem(path, f"must use exactly the symbols 0 to {n - 1}"))
                continue
            windows = count_windows(sequence, n)
            if windows.missing:
                problems.append(self._problem(path, f"misses {windows.missing} permutations"))
            sidecar = path.with_suffix(".json")
            try:
                stated = _read_metadata(sidecar)
            except (OSError, ValueError) as error:
                problems.append(self._problem(sidecar, str(error)))
                continue
            if stated.repeated_permutations != windows.repeated:
                problems.append(
                    self._problem(
                        sidecar,
                        f"says {stated.repeated_permutations} repeated permutations, "
                        f"but there are {windows.repeated}",
                    )
                )
            kernel = derive_kernel(sequence)
            if stated.egan_kernel != kernel.text:
                problems.append(
                    self._problem(
                        sidecar,
                        f"has egan_kernel {stated.egan_kernel}, "
                        f"but the sequence gives {kernel.text}",
                    )
                )
            if stated.egan_kernel_note != kernel.note:
                problems.append(
                    self._problem(sidecar, f"should have the egan_kernel_note {kernel.note!r}")
                )
        return problems

    def check_uniqueness(self) -> list[Problem]:
        """Check that no two entries are relabelings or reversals of each other.

        Complete canonical forms are compared, whatever the files are called.
        """
        problems = []
        first: dict[str, Path] = {}
        for _, _, path in self._sequence_paths():
            try:
                sequence = _read_sequence(path)
            except (OSError, ValueError) as error:
                problems.append(self._problem(path, str(error)))
                continue
            form = canonical_form(sequence)
            if form in first:
                problems.append(self._problem(path, self._duplicate(sequence, first[form])))
            else:
                first[form] = path
            if sequence != form:
                problems.append(self._problem(path, "is not in canonical form"))
            if path.stem != entry_id(form):
                problems.append(self._problem(path, f"should have the ID {entry_id(form)}"))
        return problems

    # Internals

    def _duplicate(self, sequence: str, other: Path) -> str:
        """Say how a sequence repeats one that was seen earlier."""
        earlier = _read_sequence(other)
        if sequence == earlier:
            kind = "copy"
        elif relabel(sequence) == relabel(earlier):
            kind = "symbol relabeling"
        else:
            kind = "reversal"
        return f"is a {kind} of {other.relative_to(self.root).as_posix()}"

    def _problem(self, path: Path, message: str) -> Problem:
        return Problem(path.relative_to(self.root).as_posix(), message)

    def _path(self, form: str) -> Path:
        """Return where a canonical form belongs."""
        return self.root / f"n{len(set(form))}" / str(len(form)) / f"{entry_id(form)}.txt"

    def _load(self, n: int, length: int, path: Path) -> Entry:
        metadata = _read_metadata(path.with_suffix(".json"))
        return Entry(path.stem, n, length, _read_sequence(path), metadata, path)

    def _sequence_paths(self) -> Iterator[tuple[int, int, Path]]:
        """Yield (n, length, path) in numeric order for files in valid folders."""
        found = []
        for path in self.root.glob("*/*/*.txt"):
            n = _folder_number(path.parts[-3], "n")
            length = _folder_number(path.parts[-2])
            if n is not None and length is not None:
                found.append((n, length, path))
        yield from sorted(found)

    def _structure_problem(self, path: Path) -> str | None:
        """Return what is wrong with one file or folder, if anything."""
        parts = path.relative_to(self.root).parts
        if path.is_symlink():
            return "symbolic links are not allowed"
        if len(parts) < 3:
            if not path.is_dir():
                return "files belong in n<symbols>/<length>/"
            number = _folder_number(parts[-1], "n" if len(parts) == 1 else "")
            if number is None or (len(parts) == 1 and number > MAX_N):
                return (
                    f"folder must be named {f'n1 to n{MAX_N}' if len(parts) == 1 else 'by length'}"
                )
            return None if any(path.iterdir()) else "folder is empty"
        if len(parts) > 3 or not path.is_file():
            return "only files may appear inside a length folder"
        return self._file_problem(path)

    @staticmethod
    def _file_problem(path: Path) -> str | None:
        """Check the name, partner and format of a file in a length folder."""
        partner = {".txt": ".json", ".json": ".txt"}.get(path.suffix)
        if partner is None or not STEM.fullmatch(path.stem):
            return f"files must be named <{ID_LENGTH} hex digits>.txt or .json"
        if not path.with_suffix(partner).is_file():
            return f"has no matching {partner} file"
        try:
            if path.suffix == ".txt":
                _read_sequence(path)
            elif _read_metadata(path).to_json() != path.read_text(encoding="utf-8"):
                return "is not in the standard JSON layout (two-space indent, fixed field order)"
        except (OSError, ValueError) as error:
            return str(error)
        return None
