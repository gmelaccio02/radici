from __future__ import annotations

from datetime import date, timedelta

import pytest

from radici.calendar import (
    MAX_GREGORIAN,
    MIN_GREGORIAN,
    YEAR_STARTS,
    RepublicanDate,
    convert_date,
    gregorian_to_republican,
    is_sextile,
    parse_gregorian,
    parse_republican,
    republican_to_gregorian,
)
from radici.cli import main


@pytest.mark.parametrize(
    ("text", "expected_iso"),
    [
        ("1 vendémiaire an I", "1792-09-22"),
        ("1er vendémiaire an Ier", "1792-09-22"),
        ("premier vendémiaire an premier", "1792-09-22"),
        ("18 brumaire an VIII", "1799-11-09"),
        ("dix-huit brumaire an huit", "1799-11-09"),
        ("1 vendémiaire an XII", "1803-09-24"),
        ("10 nivôse an XIV", "1805-12-31"),
        ("10 nivose an 14", "1805-12-31"),
        ("6° sans-culottide an III", "1795-09-22"),
        ("6e sans-culottide an III", "1795-09-22"),
        ("sixième jour complémentaire an trois", "1795-09-22"),
        ("jour de la Révolution an III", "1795-09-22"),
        ("15 brumaire an XII", "1803-11-07"),
        ("le quinze brumaire an douze", "1803-11-07"),
        ("L'an douze de la République française, ce jourd'hui quinze brumaire", "1803-11-07"),
        ("le vingt et un fructidor an treize", "1805-09-08"),
        ("22 fructidor an XIII", "1805-09-09"),
        ("6e jour complémentaire an VII", "1799-09-22"),
        ("6e jour complémentaire an XI", "1803-09-23"),
        ("1er jour complémentaire an I", "1793-09-17"),
        ("5e jour complémentaire an I", "1793-09-21"),
        ("fête de la Vertu an II", "1794-09-17"),
    ],
)
def test_known_republican_dates_to_gregorian(text: str, expected_iso: str) -> None:
    rep = parse_republican(text)
    assert rep.to_gregorian().isoformat() == expected_iso


def test_sextile_years_follow_historical_equinox_rule() -> None:
    # Historical sextile years were III, VII, XI (not Romme's 4, 8, 12)
    for year in range(1, 15):
        assert is_sextile(year) == (year in {3, 7, 11})

    # Verify year lengths match consecutive official 1 vendémiaire dates
    for year in range(1, 14):
        expected_days = 366 if is_sextile(year) else 365
        assert (YEAR_STARTS[year + 1] - YEAR_STARTS[year]).days == expected_days

    # 6th complementary day is rejected in non-sextile years (including Romme's IV, VIII, XII)
    for year in (1, 2, 4, 5, 6, 8, 9, 10, 12, 13):
        with pytest.raises(ValueError):
            RepublicanDate(year=year, month=13, day=6)


def test_full_era_bijection_every_day() -> None:
    current = MIN_GREGORIAN
    seen: set[RepublicanDate] = set()
    count = 0
    while current <= MAX_GREGORIAN:
        rep = gregorian_to_republican(current)
        assert rep not in seen
        seen.add(rep)
        assert rep.to_gregorian() == current
        assert republican_to_gregorian(rep.year, rep.month, rep.day) == current
        current += timedelta(days=1)
        count += 1
    assert count == (MAX_GREGORIAN - MIN_GREGORIAN).days + 1


def test_out_of_range_and_invalid_dates() -> None:
    with pytest.raises(ValueError):
        gregorian_to_republican(date(1792, 9, 21))
    with pytest.raises(ValueError):
        gregorian_to_republican(date(1806, 1, 1))
    with pytest.raises(ValueError):
        RepublicanDate(year=14, month=4, day=11)  # 11 nivôse an XIV (calendar abolished)
    with pytest.raises(ValueError):
        RepublicanDate(year=8, month=2, day=31)
    with pytest.raises(ValueError):
        RepublicanDate(year=15, month=1, day=1)
    with pytest.raises(ValueError):
        parse_republican("not a date at all")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1799-11-09", date(1799, 11, 9)),
        ("09/11/1799", date(1799, 11, 9)),
        ("9 November 1799", date(1799, 11, 9)),
        ("9 novembre 1799", date(1799, 11, 9)),
        ("22 settembre 1792", date(1792, 9, 22)),
        ("December 31, 1805", date(1805, 12, 31)),
    ],
)
def test_parse_gregorian(text: str, expected: date) -> None:
    assert parse_gregorian(text) == expected


def test_convert_date_auto_and_explicit() -> None:
    greg, rep, target = convert_date("18 brumaire an VIII")
    assert (greg, rep, target) == (date(1799, 11, 9), RepublicanDate(8, 2, 18), "gregorian")

    greg2, rep2, target2 = convert_date("1799-11-09")
    assert (greg2, rep2, target2) == (date(1799, 11, 9), RepublicanDate(8, 2, 18), "republican")

    greg3, rep3, target3 = convert_date("1803-09-24", to="republican")
    assert (greg3, rep3, target3) == (date(1803, 9, 24), RepublicanDate(12, 1, 1), "republican")

    greg4, rep4, target4 = convert_date("le quinze brumaire an douze", to="gregorian")
    assert (greg4, rep4, target4) == (date(1803, 11, 7), RepublicanDate(12, 2, 15), "gregorian")


def test_cli_date_command(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["date", "18 brumaire an VIII"]) == 0
    out = capsys.readouterr().out
    assert "1799-11-09" in out
    assert "9 November 1799" in out
    assert "18 brumaire an VIII" in out

    assert main(["date", "1795-09-22", "--to", "republican"]) == 0
    out = capsys.readouterr().out
    assert "6e jour complémentaire" in out
    assert "an III" in out
    assert "1795-09-22" in out

    assert main(["date", "1806-01-01", "--to", "republican"]) == 1
    err = capsys.readouterr().err
    assert "Error:" in err
