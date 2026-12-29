"""Contact clean-up: normalising emails, phones and names, and spotting likely duplicates."""

import re
import unicodedata
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from itertools import combinations

_GMAIL = {"gmail.com", "googlemail.com"}


def clean_email(email: str | None) -> str | None:
    if email is None:
        return None
    email = email.strip()
    return email or None


def email_key(email: str | None) -> str | None:
    """A comparison key: lower case, ``+tags`` dropped, and dots ignored for Gmail addresses."""
    email = clean_email(email)
    if not email or "@" not in email:
        return None
    local, _, domain = email.lower().rpartition("@")
    local = local.split("+", 1)[0]
    if domain in _GMAIL:
        local = local.replace(".", "")
        domain = "gmail.com"
    return f"{local}@{domain}" if local else None


def phone_key(phone: str | None) -> str | None:
    """Digits only; the last nine digits when there are more, so ``+60 12-345 6789`` and
    ``012-345 6789`` compare equal. Numbers shorter than seven digits are not compared."""
    if not phone:
        return None
    digits = re.sub(r"\D", "", phone)
    if len(digits) < 7:
        return None
    return digits[-9:]


def name_key(first: str, last: str) -> str | None:
    text = unicodedata.normalize("NFKD", f"{first} {last}")
    text = "".join(c for c in text if not unicodedata.combining(c)).casefold()
    text = re.sub(r"[^\w\s]", "", text)
    text = " ".join(text.split())
    # A first name alone is too weak a signal to call two people the same.
    return text if " " in text else None


@dataclass(frozen=True)
class ContactKeys:
    id: int
    first_name: str
    last_name: str
    email: str | None
    phone: str | None
    company_id: int | None


@dataclass(frozen=True)
class DuplicatePair:
    first_id: int
    second_id: int
    reasons: tuple[str, ...]


def find_duplicates(contacts: list[ContactKeys]) -> list[DuplicatePair]:
    """Pairs of contacts that are probably the same person, with the reasons why.

    * ``same_phone``: the phone numbers match after normalising.
    * ``same_email``: the emails match once case, ``+tags`` and Gmail dots are ignored.
    * ``same_name``: the full names match (accents and case ignored) and the two contacts are at
      the same company, or at least one of them has no company.
    """
    reasons: dict[tuple[int, int], set[str]] = defaultdict(set)
    by_company = {c.id: c.company_id for c in contacts}

    def group(key_of: Callable[[ContactKeys], str | None], reason: str) -> None:
        groups: dict[str, list[int]] = defaultdict(list)
        for c in contacts:
            key = key_of(c)
            if key:
                groups[key].append(c.id)
        for ids in groups.values():
            for a, b in combinations(sorted(ids), 2):
                if reason == "same_name":
                    ca, cb = by_company[a], by_company[b]
                    if ca is not None and cb is not None and ca != cb:
                        continue
                reasons[(a, b)].add(reason)

    group(lambda c: phone_key(c.phone), "same_phone")
    group(lambda c: email_key(c.email), "same_email")
    group(lambda c: name_key(c.first_name, c.last_name), "same_name")
    return [DuplicatePair(a, b, tuple(sorted(r))) for (a, b), r in sorted(reasons.items())]
