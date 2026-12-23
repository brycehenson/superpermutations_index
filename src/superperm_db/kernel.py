"""Read the Egan kernel off a superpermutation."""

from collections import Counter
from dataclasses import dataclass
from typing import NamedTuple

MAX_COST = 4
"""Largest jump the notation can write, as a dash."""


class Kernel(NamedTuple):
    """A derived kernel with a note, or None with the reason there is no kernel."""

    text: str | None
    """One digit per segment, counting its rotation blocks. Dashes are cost-four jumps."""
    note: str
    """Whether the kernel is palindromic, or why the route has none."""


@dataclass
class _Run:
    """Consecutive cost-one steps through one rotation block."""

    first: str
    last: str
    size: int
    cost: int
    """Cost of the jump into this run, or 0 for the first run."""


def _odd_jumps(runs: list[_Run]) -> list[str]:
    """Describe jumps that differ from the one the notation fixes for their cost.

    A kernel's jump of cost k moves the first k symbols to the end, reversed.
    """
    odd = Counter()
    for before, after in zip(runs, runs[1:], strict=False):
        moved = before.last[: after.cost]
        added = after.first[-after.cost :]
        if added != moved[::-1]:
            odd[after.cost, "".join(str(moved.index(s) + 1) for s in added)] += 1
    return [
        f"it has {count} jump{'s' * (count > 1)} of cost {cost} that move{'s' * (count == 1)} "
        f"the first {cost} symbols to the end in the order {order}, "
        f"but the notation always means {''.join(map(str, range(cost, 0, -1)))}"
        for (cost, order), count in sorted(odd.items())
    ]


def _runs(sequence: str, n: int) -> tuple[list[_Run], bool]:
    """Split a sequence into runs, collapsing each completed 2-cycle.

    A 2-cycle replaces one rotation p -> q by a detour from p through n-2 whole
    blocks to q, using cost-two jumps. Collapsing restores the rotation.

    Returns:
        The runs, and whether permutations cover both ends of the sequence.
    """
    starts = [i for i in range(len(sequence) - n + 1) if len(set(sequence[i : i + n])) == n]
    runs: list[_Run] = []
    previous = 0
    for start in starts:
        here = sequence[start : start + n]
        cost = start - previous if runs else 0
        previous = start
        if cost == 1:
            runs[-1].last = here
            runs[-1].size += 1
        else:
            runs.append(_Run(here, here, 1, cost))
        # A later step can only extend the last run, so test it when it is new.
        if cost != 2 or len(runs) < n:
            continue
        before, blocks = runs[-n], runs[-n + 1 : -1]
        if (
            here == before.last[1:] + before.last[0]
            and before.size < n
            and all(run.cost == 2 and run.size == n for run in blocks)
        ):
            del runs[-n + 1 :]
            before.last = here
            before.size += 1
    return runs, bool(starts) and starts[0] == 0 and starts[-1] == len(sequence) - n


def derive_kernel(sequence: str) -> Kernel:
    """Find the kernel whose route, with 2-cycles attached, is this sequence.

    The kernel is read in the direction of the sequence, so reversing the
    sequence reverses the kernel. A sequence without 2-cycles is its own kernel.

    Example:
        >>> derive_kernel("012010210")
        Kernel(text='2', note='Palindromic kernel.')
        >>> derive_kernel("01201021020").note
        'Not expressible as an Egan kernel: it repeats 1 permutation, but a kernel ...
    """
    n = len(set(sequence))
    windows = [sequence[i : i + n] for i in range(len(sequence) - n + 1)]
    found = [window for window in windows if len(set(window)) == n]
    repeated = len(found) - len(set(found))
    runs, whole = _runs(sequence, n)
    reasons = []
    if repeated:
        reasons.append(
            f"it repeats {repeated} permutation{'s' * (repeated > 1)}, "
            "but a kernel with 2-cycles visits each permutation once"
        )
    if not whole:
        reasons.append("it has symbols at an end that belong to no permutation")
    costs = [run.cost for run in runs[1:]]
    if max(costs, default=0) > MAX_COST:
        reasons.append(
            f"it has a jump of cost {max(costs)}, but the notation stops at cost {MAX_COST}"
        )
    else:
        reasons += _odd_jumps(runs)
    if not repeated and any(run.size != n for run in runs):
        reasons.append("it leaves a rotation block partway without completing a 2-cycle")
    text = ""
    blocks = 0
    for run in runs:
        if run.cost > 2:
            text += str(blocks) + "-" * (run.cost == MAX_COST)
            blocks = 0
        blocks += 1
        if blocks == n and not repeated:
            reasons.append(f"it has a segment of more than {n - 1} rotation blocks")
    if reasons:
        return Kernel(None, f"Not expressible as an Egan kernel: {'; '.join(reasons)}.")
    text += str(blocks)
    palindromic = text == text[::-1]
    return Kernel(text, "Palindromic kernel." if palindromic else "Kernel is not palindromic.")
