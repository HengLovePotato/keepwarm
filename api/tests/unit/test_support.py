from datetime import UTC, date, datetime, timedelta, timezone

import pytest

from app.clock import FixedClock, SystemClock, clock_from_setting
from app.domain.timeutil import add_months, is_valid_timezone, local_date, month_key, month_start
from app.security import hash_password, hash_token, new_token, verify_password
from app.services.auth import slugify


def test_local_date_uses_the_workspace_zone():
    late_utc = datetime(2026, 12, 30, 17, 30, tzinfo=UTC)
    assert local_date(late_utc, "Asia/Kuala_Lumpur") == date(2026, 12, 31)
    assert local_date(late_utc, "America/New_York") == date(2026, 12, 30)


def test_local_date_refuses_naive_datetimes():
    with pytest.raises(ValueError, match="aware"):
        local_date(datetime(2026, 1, 1), "UTC")


def test_month_helpers():
    assert month_start(date(2026, 12, 30)) == date(2026, 12, 1)
    assert add_months(date(2026, 12, 30), 1) == date(2027, 1, 1)
    assert add_months(date(2026, 1, 31), -1) == date(2025, 12, 1)
    assert month_key(date(2027, 3, 9)) == "2027-03"


def test_timezone_validation():
    assert is_valid_timezone("Asia/Kuala_Lumpur")
    assert not is_valid_timezone("Mars/Olympus_Mons")
    assert not is_valid_timezone("")


def test_fixed_clock_moves_only_when_told():
    clock = FixedClock(datetime(2026, 12, 30, 9, tzinfo=timezone(timedelta(hours=8))))
    assert clock.now() == datetime(2026, 12, 30, 1, tzinfo=UTC)
    clock.advance(days=2)
    assert clock.now() == datetime(2027, 1, 1, 1, tzinfo=UTC)
    with pytest.raises(ValueError, match="timezone-aware"):
        FixedClock(datetime(2026, 1, 1))


def test_clock_from_setting():
    assert isinstance(clock_from_setting(None), SystemClock)
    fixed = clock_from_setting("2026-12-30T09:00:00+08:00")
    assert fixed.now().hour == 1


def test_passwords_hash_and_verify():
    hashed = hash_password("correct horse battery")
    assert hashed.startswith("$argon2id$")
    assert verify_password(hashed, "correct horse battery")
    assert not verify_password(hashed, "wrong")
    assert not verify_password(None, "anything")
    assert not verify_password("not-a-hash", "anything")


def test_tokens_are_random_and_hashed():
    a, b = new_token(), new_token()
    assert a != b
    assert len(a) >= 40
    assert hash_token(a) == hash_token(a)
    assert len(hash_token(a)) == 64


@pytest.mark.parametrize(
    ("name", "slug"),
    [
        ("Brightline Signs & Print", "brightline-signs-print"),
        ("Café Olé", "cafe-ole"),
        ("!!!", "team"),
    ],
)
def test_slugify(name, slug):
    assert slugify(name) == slug
