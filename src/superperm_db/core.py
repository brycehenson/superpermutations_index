"""Canonical forms and coverage checks for digit strings."""

import hashlib
from math import factorial
from typing import NamedTuple

DIGITS = "0123456789"
MAX_N = len(DIGITS)
"""Largest supported alphabet, because each symbol is stored as one digit."""
ID_LENGTH = 12


class Windows(NamedTuple):
    """Permutation windows found in a sequence."""

    missing: int
    """Permutations that never appear."""
    repeated: int
    """Permutation windows beyond the first occurrence of each permutation."""


def relabel(sequence: str) -> str:
    """Rename symbols to 0, 1, 2, ... in order of first appearance.

    Two sequences are symbol relabelings of each other exactly when the
    results match.

    Raises:
        ValueError: If there are more than ten distinct symbols.

    Example:
        >>> relabel("313")
        '010'
    """
    symbols = "".join(dict.fromkeys(sequence))
    if len(symbols) > MAX_N:
        raise ValueError(f"at most {MAX_N} distinct symbols are supported")
    return sequence.translate(str.maketrans(symbols, DIGITS[: len(symbols)]))


def canonical_form(sequence: str) -> str:
    """Return the one representative shared by all relabelings and reversals.

    Example:
        >>> canonical_form("321323123") == canonical_form("012010210")
        True
    """
    return min(relabel(sequence), relabel(sequence[::-1]))


def entry_id(sequence: str) -> str:
    """Return the ID of a sequence, the same for every equivalent sequence.

    Example:
        >>> entry_id("121") == entry_id("010")
        True
    """
    digest = hashlib.sha256(canonical_form(sequence).encode("ascii")).hexdigest()
    return digest[:ID_LENGTH]


def count_windows(sequence: str, n: int) -> Windows:
    """Count missing and repeated permutations of n symbols.

    Every window of n distinct symbols counts as a permutation, so the caller
    must check that the sequence uses exactly n symbols.

    Example:
        >>> count_windows("010", 2)
        Windows(missing=0, repeated=0)
    """
    seen: set[str] = set()
    total = 0
    for start in range(len(sequence) - n + 1):
        window = sequence[start : start + n]
        if len(set(window)) == n:
            total += 1
            seen.add(window)
    return Windows(factorial(n) - len(seen), total - len(seen))
