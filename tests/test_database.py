"""Checks that good databases pass and each kind of damage is reported."""

import json
from dataclasses import replace
from itertools import permutations
from pathlib import Path

import pytest

from superperm_db import (
    Metadata,
    SuperpermDatabase,
    canonical_form,
    derive_kernel,
    entry_id,
    relabel,
)
from superperm_db.cli import main

WORD = "012010210"  # The shortest superpermutation on three symbols, a palindrome.
LOPSIDED = "0102101201"  # Canonical, but its reversal relabels to a different string.
META = Metadata(
    discovery_date="2026-12",
    discovery_author=["A. Tester"],
    discovery_info="Written by hand.",
    source="Test",
    source_url=None,
    other_database_ids={"oeis": None, "superpermutations.com": None},
    repeated_permutations=0,
    egan_kernel=None,
    egan_kernel_note=None,
)


def with_kernel(sequence: str) -> Metadata:
    """Return the test metadata with the kernel fields of a sequence."""
    kernel = derive_kernel(sequence)
    return replace(META, egan_kernel=kernel.text, egan_kernel_note=kernel.note)


@pytest.fixture(name="db")
def make_db(tmp_path: Path) -> SuperpermDatabase:
    """Return a database with two entries on three symbols."""
    db = SuperpermDatabase(tmp_path)
    db.add(WORD, META)
    db.add(LOPSIDED, META)
    return db


def place(db: SuperpermDatabase, sequence: str, name: str, folder: str = "") -> Path:
    """Write files directly, bypassing every check in add."""
    path = db.root / (folder or f"n3/{len(sequence)}") / f"{name}.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(sequence + "\n")
    path.with_suffix(".json").write_text(with_kernel(sequence).to_json())
    return path


def messages(problems: list) -> str:
    """Join problems for searching."""
    return "\n".join(map(str, problems))


def test_every_relabeling_and_reversal_is_one_class() -> None:
    """All 12 variants share a form, and a different word does not."""
    variants = {
        text.translate(str.maketrans("012", "".join(p)))
        for p in permutations("345")
        for text in (LOPSIDED, LOPSIDED[::-1])
    }
    assert len(variants) == 12
    assert {canonical_form(v) for v in variants} == {canonical_form(LOPSIDED)}
    assert canonical_form(LOPSIDED) == LOPSIDED != canonical_form(WORD)


def test_reading(db: SuperpermDatabase) -> None:
    """Look entries up by size, ID and equivalent sequence."""
    assert len(db) == 2 and db.symbol_counts() == [3] and db.lengths(3) == [9, 10]
    assert [e.sequence for e in db.shortest(3)] == [WORD]
    assert db.shortest(4) == []
    entry = db.get(entry_id(LOPSIDED))
    assert entry.length == 10 and entry.metadata == with_kernel(LOPSIDED)
    assert db.find("3213231232"[::-1]) == entry
    assert "010" not in db
    with pytest.raises(KeyError):
        db.get("0" * 12)


def test_add_rejects_equivalents_and_invalid(db: SuperpermDatabase) -> None:
    """Nothing is written when add refuses."""
    before = sorted(db.root.rglob("*"))
    for text in (LOPSIDED, LOPSIDED[::-1], LOPSIDED.translate(str.maketrans("012", "231"))):
        with pytest.raises(ValueError, match="equivalent to existing"):
            db.add(text, META)
    with pytest.raises(ValueError, match="1 permutations missing"):
        db.add(WORD[:-1], META)
    with pytest.raises(ValueError, match="empty"):
        db.add("", META)
    with pytest.raises(ValueError, match="discovery_date"):
        db.add("010", replace(META, discovery_date="2026-13"))
    assert sorted(db.root.rglob("*")) == before


def test_add_counts_repeats(db: SuperpermDatabase) -> None:
    """The stored count comes from the sequence."""
    entry = db.add(WORD + "20", replace(META, repeated_permutations=99))
    # The windows are the nine-symbol word's six, then 102 again and 020.
    assert entry.metadata.repeated_permutations == 1
    assert db.check() == []


def test_good_database_passes(db: SuperpermDatabase) -> None:
    """No check reports a problem, and the command succeeds."""
    assert db.check() == []
    assert main(["--root", str(db.root), "check"]) == 0


@pytest.mark.parametrize(
    ("variant", "kind"),
    [
        (LOPSIDED, "copy"),
        (LOPSIDED.translate(str.maketrans("012", "120")), "symbol relabeling"),
        (relabel(LOPSIDED[::-1]), "reversal"),
    ],
)
def test_equivalent_entries_are_reported(
    db: SuperpermDatabase, variant: str, kind: str, capsys: pytest.CaptureFixture
) -> None:
    """Duplicates are found even under another ID."""
    place(db, variant, "f" * 12)
    assert f"is a {kind} of n3/10/" in messages(db.check_uniqueness())
    assert db.check_validity() == [] and db.check_structure() == []
    assert main(["--root", str(db.root), "check", "uniqueness"]) == 1
    assert kind in capsys.readouterr().err


@pytest.mark.parametrize(
    ("sequence", "folder", "expected"),
    [
        ("012010212", "n3/9", "misses 1 permutations"),
        (WORD, "n3/12", "has length 9, but its folder says 12"),
        (WORD, "n4/9", "must use exactly the symbols 0 to 3"),
        ("123121321", "n3/9", "must use exactly the symbols 0 to 2"),
    ],
)
def test_invalid_sequences(
    db: SuperpermDatabase, sequence: str, folder: str, expected: str
) -> None:
    """Coverage, length and alphabet must match the folder."""
    place(db, sequence, "f" * 12, folder)
    assert expected in messages(db.check_validity())


def test_wrong_repeat_count(db: SuperpermDatabase) -> None:
    """The metadata must agree with the sequence."""
    path = db.shortest(3)[0].path.with_suffix(".json")
    path.write_text(replace(META, repeated_permutations=2).to_json())
    assert "says 2 repeated permutations, but there are 0" in messages(db.check_validity())


def test_id_must_match_content(db: SuperpermDatabase) -> None:
    """Editing a sequence in place breaks its ID."""
    db.shortest(3)[0].path.write_text("012012102\n")
    assert "should have the ID" in messages(db.check_uniqueness())


@pytest.mark.parametrize(
    "stray",
    ["notes.txt", "7/5/a.txt", "n03/9/a.txt", "n3/09/a.txt", "n3/9/NAME.txt", "n3/9/x/y.txt"],
)
def test_stray_files(db: SuperpermDatabase, stray: str) -> None:
    """Every path must follow the layout."""
    path = db.root / stray
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("010\n")
    assert db.check_structure()


@pytest.mark.parametrize("suffix", [".txt", ".json"])
def test_missing_partner(db: SuperpermDatabase, suffix: str) -> None:
    """Sequence and metadata files come in pairs."""
    db.shortest(3)[0].path.with_suffix(suffix).unlink()
    assert "has no matching" in messages(db.check_structure())


@pytest.mark.parametrize("text", [WORD, WORD + "\n\n", WORD + "\r\n", "012 010210\n", ""])
def test_sequence_file_format(db: SuperpermDatabase, text: str) -> None:
    """A file is exactly one line of digits."""
    db.shortest(3)[0].path.write_bytes(text.encode())
    assert "one line of digits" in messages(db.check_structure())


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("discovery_date", "Dec 2026"),
        ("discovery_author", []),
        ("discovery_info", ""),
        ("source", None),
        ("source_url", "example.com"),
        ("other_database_ids", {"oeis": None}),
        ("other_database_ids", {"oeis": "180632", "superpermutations.com": None}),
        ("repeated_permutations", True),
        ("egan_kernel", "666--4"),
        ("egan_kernel_note", ""),
        ("aliases", [1]),
        ("surprise", 1),
    ],
)
def test_bad_metadata(db: SuperpermDatabase, name: str, value: object) -> None:
    """Every field is checked, and unknown fields are refused."""
    path = db.shortest(3)[0].path.with_suffix(".json")
    path.write_text(json.dumps(json.loads(path.read_text()) | {name: value}))
    assert name in messages(db.check_structure())


def test_missing_metadata_field(db: SuperpermDatabase) -> None:
    """No field may be left out."""
    path = db.shortest(3)[0].path.with_suffix(".json")
    data = json.loads(path.read_text())
    del data["egan_kernel"]
    path.write_text(json.dumps(data))
    assert "missing metadata fields: egan_kernel" in messages(db.check_structure())


def test_empty_database_fails(tmp_path: Path) -> None:
    """A wrong path must not look like a pass."""
    assert SuperpermDatabase(tmp_path).check_structure()


def test_command_line(db: SuperpermDatabase, tmp_path_factory: pytest.TempPathFactory) -> None:
    """Add a word, find it relabeled, and refuse to add it twice."""
    folder = tmp_path_factory.mktemp("input")
    (folder / "word").write_text("121\n")
    (folder / "meta").write_text(META.to_json())
    root = ["--root", str(db.root)]
    assert main([*root, "find", str(folder / "word")]) == 1
    assert main([*root, "add", str(folder / "word"), str(folder / "meta")]) == 0
    assert main([*root, "find", str(folder / "word")]) == 0
    assert main([*root, "add", str(folder / "word"), str(folder / "meta")]) == 2
    assert main([*root, "list", "-n", "2"]) == 0
