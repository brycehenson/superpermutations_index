"""The metadata stored beside each sequence."""

import json
import re
from dataclasses import asdict, dataclass, field, fields
from datetime import date
from typing import Any

EXTERNAL_IDS = {
    "oeis": re.compile(r"A\d{6,}"),
    "superpermutations.com": re.compile(r"W-\d{4,}"),
}
"""Databases every entry must list, with the format of their IDs."""
KERNEL = re.compile(r"[1-9]+(-[1-9]+)*")


def _valid_date(text: str) -> bool:
    """Accept YYYY, YYYY-MM or YYYY-MM-DD."""
    if not re.fullmatch(r"\d{4}(-\d{2}(-\d{2})?)?", text):
        return False
    try:
        date.fromisoformat(text + "-01-01"[len(text) - 4 :])
    except ValueError:
        return False
    return True


@dataclass(frozen=True)
class Metadata:  # pylint: disable=too-many-instance-attributes
    """Where a superpermutation came from. Use None for unknown values."""

    discovery_date: str | None
    """YYYY, YYYY-MM or YYYY-MM-DD, as precisely as it is known."""
    discovery_author: list[str]
    """Everyone credited with finding the sequence."""
    discovery_info: str
    """How it was found."""
    source: str
    """Where this copy came from."""
    source_url: str | None
    other_database_ids: dict[str, str | None]
    """IDs elsewhere. The keys in EXTERNAL_IDS are required."""
    repeated_permutations: int
    """Permutation windows beyond the first occurrence of each permutation."""
    egan_kernel: str | None
    """Kernel, with digits for segments and dashes for cost four. See derive_kernel."""
    egan_kernel_note: str | None
    """Whether the kernel is palindromic, or why there is none."""
    aliases: list[str] = field(default_factory=list)
    """Earlier names and file names of equivalent sequences."""

    @classmethod
    def from_dict(cls, data: Any) -> "Metadata":
        """Build metadata from parsed JSON.

        Raises:
            ValueError: If a field is missing, unknown or malformed.
        """
        if not isinstance(data, dict):
            raise ValueError("metadata must be a JSON object")
        names = {f.name for f in fields(cls)}
        if missing := sorted(names - data.keys()):
            raise ValueError(f"missing metadata fields: {', '.join(missing)}")
        if unknown := sorted(data.keys() - names):
            raise ValueError(f"unknown metadata fields: {', '.join(unknown)}")
        result = cls(**data)
        if problems := result.problems():
            raise ValueError("; ".join(problems))
        return result

    def to_json(self) -> str:
        """Return the exact text stored on disk."""
        return json.dumps(asdict(self), indent=2, ensure_ascii=False) + "\n"

    def problems(self) -> list[str]:
        """Describe every malformed field."""
        found = []

        def require(condition: bool, message: str) -> None:
            if not condition:
                found.append(message)

        def text(value: Any) -> bool:
            return isinstance(value, str) and bool(value.strip())

        def texts(value: Any) -> bool:
            return isinstance(value, list) and all(map(text, value))

        require(
            self.discovery_date is None
            or (isinstance(self.discovery_date, str) and _valid_date(self.discovery_date)),
            "discovery_date must be null, YYYY, YYYY-MM or YYYY-MM-DD",
        )
        require(
            texts(self.discovery_author) and bool(self.discovery_author),
            "discovery_author must be a non-empty list of names",
        )
        require(text(self.discovery_info), "discovery_info must be non-empty text")
        require(text(self.source), "source must be non-empty text")
        require(
            self.source_url is None
            or (
                isinstance(self.source_url, str)
                and re.fullmatch(r"https?://\S+", self.source_url) is not None
            ),
            "source_url must be null or an http(s) URL",
        )
        require(
            type(self.repeated_permutations) is int and self.repeated_permutations >= 0,
            "repeated_permutations must be a non-negative integer",
        )
        require(
            self.egan_kernel is None
            or (
                isinstance(self.egan_kernel, str) and KERNEL.fullmatch(self.egan_kernel) is not None
            ),
            "egan_kernel must be null or digits separated by single dashes",
        )
        require(
            self.egan_kernel_note is None or text(self.egan_kernel_note),
            "egan_kernel_note must be null or non-empty text",
        )
        require(texts(self.aliases), "aliases must be a list of names")
        return found + self._id_problems()

    def _id_problems(self) -> list[str]:
        ids = self.other_database_ids
        if not isinstance(ids, dict):
            return ["other_database_ids must be an object"]
        found = [f"other_database_ids needs {name!r}" for name in EXTERNAL_IDS if name not in ids]
        for name, value in ids.items():
            pattern = EXTERNAL_IDS.get(name, re.compile(r"\S.*"))
            if value is not None and not (isinstance(value, str) and pattern.fullmatch(value)):
                found.append(f"other_database_ids has a malformed ID for {name!r}")
        return found
