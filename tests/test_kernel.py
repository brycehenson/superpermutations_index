"""Checks that kernels are recovered exactly, and only when the notation fits."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from superperm_db import Metadata, SuperpermDatabase, canonical_form, derive_kernel
from superperm_db.cli import main

SIX = "666646664466646666"


def append(word: str, n: int, cost: int) -> str:
    """Append the kernel jump of this cost, where cost one is a rotation."""
    return word + word[-n:][:cost][::-1]


def note(kernel: str) -> str:
    """Return the note expected for a kernel."""
    return "Palindromic kernel." if kernel == kernel[::-1] else "Kernel is not palindromic."


def expand(kernel: str, n: int, detours: tuple[int, ...] = ()) -> str:
    """Write out a kernel, replacing the numbered rotations by 2-cycle detours."""
    word = "0123456789"[:n]
    rotation = 0

    def rotate() -> None:
        nonlocal word, rotation
        if rotation in detours:
            for _ in range(n - 2):
                word = append(word, n, 2)
                for _ in range(n - 1):
                    word = append(word, n, 1)
            word = append(word, n, 2)
        else:
            word = append(word, n, 1)
        rotation += 1

    for i, char in enumerate(kernel):
        if char == "-":
            continue
        if i:
            word = append(word, n, 4 if kernel[i - 1] == "-" else 3)
        for block in range(int(char)):
            if block:
                word = append(word, n, 2)
            for _ in range(n - 1):
                rotate()
    return word


@pytest.mark.parametrize(
    ("kernel", "n"), [("1", 3), ("2", 3), ("5555", 6), (SIX, 7), ("64-46", 7), ("5", 7)]
)
def test_round_trip(kernel: str, n: int) -> None:
    """A written-out kernel is read back."""
    assert derive_kernel(expand(kernel, n)) == (kernel, note(kernel))


def test_detours_and_reversal() -> None:
    """2-cycles do not change the kernel, and reversing the word reverses it."""
    word = expand("64", 7, (2, 9))
    # A detour swaps one rotation for five blocks of six rotations and six cost-two jumps.
    assert len(word) == len(expand("64", 7)) + 2 * (5 * 6 + 6 * 2 - 1)
    assert derive_kernel(word) == ("64", "Kernel is not palindromic.")
    assert derive_kernel(word[::-1]) == ("46", "Kernel is not palindromic.")


@pytest.mark.parametrize(
    ("word", "reason"),
    [
        ("01201021020", "repeats 1 permutation,"),
        (expand("1", 7) + "6", "repeats 1 permutation,"),
        ("00123", "symbols at an end"),
        ("012345643210", "jump of cost 5"),
        (expand("1", 7) + "160", "order 312"),
        ("01230", "partway"),
    ],
)
def test_inexpressible(word: str, reason: str) -> None:
    """The note names what the notation cannot say."""
    kernel = derive_kernel(word)
    assert kernel.text is None
    assert kernel.note.startswith("Not expressible as an Egan kernel: ") and reason in kernel.note


def test_stored_kernels_rebuild_their_routes() -> None:
    """Every entry has a kernel or a note, and all kernels expand and read back."""
    for entry in SuperpermDatabase():
        meta = entry.metadata
        assert derive_kernel(entry.sequence) == (meta.egan_kernel, meta.egan_kernel_note)
        if meta.egan_kernel is None:
            assert meta.egan_kernel_note.startswith("Not expressible")
        else:
            assert meta.egan_kernel_note == note(meta.egan_kernel)
            route = expand(meta.egan_kernel, entry.n)
            assert derive_kernel(route).text == meta.egan_kernel
            if entry.length == 5912:  # No 2-cycles, so the kernel is the whole word.
                assert canonical_form(route) == entry.sequence


@pytest.mark.parametrize(
    ("name", "value"), [("egan_kernel", "1"), ("egan_kernel", None), ("egan_kernel_note", "No.")]
)
def test_check_and_add_use_the_derived_kernel(tmp_path: Path, name: str, value: object) -> None:
    """Add ignores a stated kernel, and check reports a wrong one."""
    meta = Metadata(
        "2026",
        ["A"],
        "By hand.",
        "Test",
        None,
        {"oeis": None, "superpermutations.com": None},
        0,
        None,
        None,
    )
    db = SuperpermDatabase(tmp_path)
    entry = db.add("012010210", replace(meta, **{name: value}))
    assert (entry.metadata.egan_kernel, entry.metadata.egan_kernel_note) == (
        "2",
        "Palindromic kernel.",
    )
    assert db.check() == []
    path = entry.path.with_suffix(".json")
    path.write_text(json.dumps(json.loads(path.read_text()) | {name: value}))
    assert any(name in p.message for p in db.check_validity())


def test_command(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    """The command prints the kernel or the reason."""
    word = tmp_path / "word"
    word.write_text("012010210\n")
    assert main(["kernel", str(word)]) == 0 and capsys.readouterr().out == "2\n"
    word.write_text("01201021020\n")
    assert main(["kernel", str(word)]) == 1 and "Not expressible" in capsys.readouterr().out
