import pytest

from app.domain.contacts import (
    ContactKeys,
    clean_email,
    email_key,
    find_duplicates,
    name_key,
    phone_key,
)
from app.domain.leads import next_assignee, split_name


@pytest.mark.parametrize(
    ("raw", "key"),
    [
        ("Hank@Globex.com", "hank@globex.com"),
        ("hank+crm@globex.com", "hank@globex.com"),
        ("Marcus.Lee@gmail.com", "marcuslee@gmail.com"),
        ("marcuslee+events@googlemail.com", "marcuslee@gmail.com"),
        ("first.last@company.com", "first.last@company.com"),
        ("not-an-email", None),
        ("", None),
        (None, None),
    ],
)
def test_email_key(raw, key):
    assert email_key(raw) == key


def test_clean_email_blank_is_none():
    assert clean_email("  ") is None
    assert clean_email(" a@b.co ") == "a@b.co"


@pytest.mark.parametrize(
    ("raw", "key"),
    [
        ("+60 12-345 6789", "123456789"),
        ("012-345 6789", "123456789"),
        ("(03) 2141 8800", "0321418800"[-9:]),
        ("12345", None),
        ("", None),
        (None, None),
    ],
)
def test_phone_key(raw, key):
    assert phone_key(raw) == key


def test_name_key_ignores_case_accents_and_punctuation():
    assert name_key("José", "Álvarez") == name_key("jose", "alvarez")
    assert name_key("Dr. Priya", "Nair") == "dr priya nair"
    assert name_key("Cher", "") is None


def contact(i, first="Ann", last="Lee", email=None, phone=None, company=None):
    return ContactKeys(i, first, last, email, phone, company)


def test_finds_pairs_with_reasons():
    pairs = find_duplicates(
        [
            contact(1, email="ann.lee@gmail.com", phone="+60 12-111 2222", company=5),
            contact(2, email="annlee+work@gmail.com", phone="012-111 2222", company=None),
            contact(3, first="Bob", last="Ng", phone="03-9999 8888"),
        ]
    )
    assert len(pairs) == 1
    assert (pairs[0].first_id, pairs[0].second_id) == (1, 2)
    assert pairs[0].reasons == ("same_email", "same_name", "same_phone")


def test_same_name_at_different_companies_is_not_a_duplicate():
    assert find_duplicates([contact(1, company=1), contact(2, company=2)]) == []


def test_same_name_at_same_company_is_a_duplicate():
    pairs = find_duplicates([contact(4, company=1), contact(2, company=1)])
    assert [(p.first_id, p.second_id, p.reasons) for p in pairs] == [(2, 4, ("same_name",))]


def test_three_way_duplicates_give_three_pairs():
    pairs = find_duplicates([contact(i, phone="012 345 6789") for i in (1, 2, 3)])
    assert [(p.first_id, p.second_id) for p in pairs] == [(1, 2), (1, 3), (2, 3)]


def test_round_robin_wraps_and_skips_gaps():
    assert next_assignee([3, 1, 2], None) == 1
    assert next_assignee([1, 2, 3], 1) == 2
    assert next_assignee([1, 2, 3], 3) == 1
    assert next_assignee([1, 5, 9], 6) == 9  # user 6 left the rotation
    assert next_assignee([], 4) is None


def test_round_robin_is_fair_over_many_leads():
    counts = {1: 0, 2: 0, 3: 0}
    cursor: int | None = None
    for _ in range(30):
        cursor = next_assignee([1, 2, 3], cursor)
        assert cursor is not None
        counts[cursor] += 1
    assert counts == {1: 10, 2: 10, 3: 10}


@pytest.mark.parametrize(
    ("full", "parts"),
    [
        ("Lisa Simpson", ("Lisa", "Simpson")),
        ("Mary Ann van Dyke", ("Mary Ann van", "Dyke")),
        ("Cher", ("Cher", "")),
        ("   ", ("", "")),
    ],
)
def test_split_name(full, parts):
    assert split_name(full) == parts
