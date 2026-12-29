"""What a signing certificate says of itself, and what a statement about main must match.

GitHub's workflows get their certificate from Sigstore, which writes who asked for it into fields of
its own. They are read here with the standard library alone. Whether the certificate is genuine is
for cosign to say. Anything unusual in it is an error, never a guess. The card: work/268/card.md
"""

import re
import tomllib
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIND = "https://github.com/clerk-of-works-org/clerk-of-works/commit-statement/v1"
FRAME = "https://in-toto.io/Statement/v1"
MADE_THEN, MADE_AFTERWARDS = "after the merge", "afterwards"
ISSUER, SIGNER, REPOSITORY, COMMIT, REF, CALLER, TRIGGER = 8, 9, 12, 13, 14, 18, 20

_FULCIO = bytes.fromhex("2b0601040183bf3001")  # 1.3.6.1.4.1.57264.1, and one byte for the field
_SEQUENCE, _OID, _OCTETS, _TEXT, _EXTENSIONS = 0x30, 0x06, 0x04, 0x0C, 0xA3
_TIMES = {0x17: "%y%m%d%H%M%SZ", 0x18: "%Y%m%d%H%M%SZ"}


def full_commit(text: str) -> str:
    if not re.fullmatch(r"[0-9a-f]{40}", text):
        raise ValueError("not a commit's full id")
    return text


def settings() -> dict:
    return tomllib.loads((HERE / "settings.toml").read_text(encoding="utf-8"))


def expected(its: dict, repository: str, commit: str, trigger: str) -> dict[int, str]:
    """Each field that must be there, with the whole text it must hold."""
    ours, ref = f"{its['host']}/{repository}", f"refs/heads/{its['branch']}"
    workflow = f"{ours}/{its['workflow']}@{ref}"
    return {
        ISSUER: its["issuer"],
        SIGNER: workflow,
        REPOSITORY: ours,
        COMMIT: commit,
        REF: ref,
        CALLER: workflow,
        TRIGGER: trigger,
    }


@dataclass(frozen=True)
class Certificate:
    fields: dict[int, str]
    start: datetime


def read(der: bytes) -> Certificate:
    """The fields and the start of this certificate, or a ValueError."""
    try:
        return _read(der)
    except (LookupError, StopIteration):
        raise ValueError("a part of it is missing") from None


def _read(der: bytes) -> Certificate:
    ((kind, whole),) = _parts(der)
    body = _parts(_only(_SEQUENCE, kind, whole))
    inside = list(_parts(_only(_SEQUENCE, *next(body))))
    # The version, the number, the way of signing and the issuer stand before the times.
    kind, first = next(_parts(_only(_SEQUENCE, *inside[4])))
    start = datetime.strptime(first.decode("ascii"), _TIMES[kind]).replace(tzinfo=UTC)
    fields: dict[int, str] = {}
    for one in [content for kind, content in inside if kind == _EXTENSIONS]:
        (listed,) = _parts(one)
        for extension in _parts(_only(_SEQUENCE, *listed)):
            _add(fields, list(_parts(_only(_SEQUENCE, *extension))))
    return Certificate(fields, start)


def _add(fields: dict[int, str], extension: list[tuple[int, bytes]]) -> None:
    name = _only(_OID, *extension[0])
    if name[:-1] != _FULCIO or name[-1] < ISSUER:
        return  # the older fields, 1 to 7, hold bare text, and nothing here asks for them
    if name[-1] in fields:
        raise ValueError("a field is there twice")
    ((kind, text),) = _parts(_only(_OCTETS, *extension[-1]))
    fields[name[-1]] = _only(_TEXT, kind, text).decode("utf-8")


def _only(wanted: int, kind: int, content: bytes) -> bytes:
    if kind != wanted:
        raise ValueError("another kind of value stands there")
    return content


def _parts(data: bytes) -> Iterator[tuple[int, bytes]]:
    """Each value in these bytes, with its kind. DER allows one way to write a length."""
    at = 0
    while at < len(data):
        kind, size, at = data[at], int.from_bytes(data[at + 1 : at + 2]), at + 2
        if size > 0x80:
            count = size - 0x80
            size, at = int.from_bytes(data[at : at + count]), at + count
            if size < 0x80 or size.bit_length() <= 8 * (count - 1):
                raise ValueError("a length is not written the short way")
        elif size == 0x80:
            raise ValueError("a length is left open")
        if kind & 0x1F == 0x1F or at + size > len(data):
            raise ValueError("a value is cut off, or of a long kind")
        yield kind, data[at : at + size]
        at += size
