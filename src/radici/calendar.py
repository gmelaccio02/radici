"""French Republican calendar (an I–XIV, 22 Sept 1792 – 31 Dec 1805) conversion and CLI.

Uses the historical, officially enacted equinox-based start dates for years I–XIV
(sextile years III, VII, XI) rather than Romme's never-enacted arithmetic rule.
"""
from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from dataclasses import dataclass
from datetime import date, timedelta

# Official Gregorian start date (1 vendémiaire) of each Republican year (an I–XIV).
# Sextile (leap, 366-day) years are III, VII, and XI.
# An XIV ended on 10 nivôse an XIV (31 December 1805), when France reverted to the
# Gregorian calendar on 1 January 1806.
YEAR_STARTS: dict[int, date] = {
    1: date(1792, 9, 22),
    2: date(1793, 9, 22),
    3: date(1794, 9, 22),  # sextile (366 days, ends 1795-09-22)
    4: date(1795, 9, 23),
    5: date(1796, 9, 22),
    6: date(1797, 9, 22),
    7: date(1798, 9, 22),  # sextile (366 days, ends 1799-09-22)
    8: date(1799, 9, 23),
    9: date(1800, 9, 23),
    10: date(1801, 9, 23),
    11: date(1802, 9, 23),  # sextile (366 days, ends 1803-09-23)
    12: date(1803, 9, 24),
    13: date(1804, 9, 23),
    14: date(1805, 9, 23),  # truncated at 10 nivôse an XIV = 1805-12-31
}

SEXTILE_YEARS: frozenset[int] = frozenset({3, 7, 11})

MIN_GREGORIAN: date = date(1792, 9, 22)
MAX_GREGORIAN: date = date(1805, 12, 31)

REPUBLICAN_MONTHS: tuple[str, ...] = (
    "vendémiaire",
    "brumaire",
    "frimaire",
    "nivôse",
    "pluviôse",
    "ventôse",
    "germinal",
    "floréal",
    "prairial",
    "messidor",
    "thermidor",
    "fructidor",
)

SANS_CULOTTIDES_NAMES: tuple[str, ...] = (
    "jour de la Vertu",
    "jour du Génie",
    "jour du Travail",
    "jour de l'Opinion",
    "jour des Récompenses",
    "jour de la Révolution",
)

ROMAN_YEARS: dict[int, str] = {
    1: "I",
    2: "II",
    3: "III",
    4: "IV",
    5: "V",
    6: "VI",
    7: "VII",
    8: "VIII",
    9: "IX",
    10: "X",
    11: "XI",
    12: "XII",
    13: "XIII",
    14: "XIV",
}

GREGORIAN_MONTHS_EN: tuple[str, ...] = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


def _fold(text: str) -> str:
    """Lowercase and strip accents/diacritics for resilient matching."""
    decomposed = unicodedata.normalize("NFKD", text)
    ascii_only = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return ascii_only.lower()


_MONTH_LOOKUP: dict[str, int] = {
    _fold(name): idx for idx, name in enumerate(REPUBLICAN_MONTHS, start=1)
}
# Common historical spelling variants seen in manuscripts
_MONTH_LOOKUP.update(
    {
        "vendemiaire": 1,
        "vandemiaire": 1,
        "brumaire": 2,
        "frimaire": 3,
        "nivose": 4,
        "nivoze": 4,
        "pluviose": 5,
        "pluvioze": 5,
        "ventose": 6,
        "ventoze": 6,
        "germinal": 7,
        "floreal": 8,
        "prairial": 9,
        "praireal": 9,
        "messidor": 10,
        "thermidor": 11,
        "termidor": 11,
        "fructidor": 12,
    }
)

_GREGORIAN_MONTH_LOOKUP: dict[str, int] = {
    # English
    "january": 1, "jan": 1,
    "february": 2, "feb": 2,
    "march": 3, "mar": 3,
    "april": 4, "apr": 4,
    "may": 5,
    "june": 6, "jun": 6,
    "july": 7, "jul": 7,
    "august": 8, "aug": 8,
    "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10,
    "november": 11, "nov": 11,
    "december": 12, "dec": 12,
    # French
    "janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5,
    "juin": 6, "juillet": 7, "aout": 8, "septembre": 9, "octobre": 10,
    "novembre": 11, "decembre": 12,
    # Italian
    "gennaio": 1, "febbraio": 2, "marzo": 3, "aprile": 4, "maggio": 5,
    "giugno": 6, "luglio": 7, "agosto": 8, "settembre": 9, "ottobre": 10,
    "dicembre": 12,
}

_FRENCH_NUMBERS: dict[str, int] = {
    "un": 1, "une": 1, "premier": 1, "premiere": 1, "1er": 1, "1ere": 1, "1re": 1, "1e": 1, "1o": 1,
    "deux": 2, "deuxieme": 2, "second": 2, "seconde": 2, "2e": 2, "2eme": 2, "2o": 2,
    "trois": 3, "troisieme": 3, "3e": 3, "3eme": 3, "3o": 3,
    "quatre": 4, "quatrieme": 4, "4e": 4, "4eme": 4, "4o": 4,
    "cinq": 5, "cinquieme": 5, "5e": 5, "5eme": 5, "5o": 5,
    "six": 6, "sixieme": 6, "6e": 6, "6eme": 6, "6o": 6,
    "sept": 7, "septieme": 7, "7e": 7,
    "huit": 8, "huitieme": 8, "8e": 8,
    "neuf": 9, "neuvieme": 9, "9e": 9,
    "dix": 10, "dixieme": 10, "10e": 10,
    "onze": 11, "onzieme": 11,
    "douze": 12, "douzieme": 12,
    "treize": 13, "treizieme": 13,
    "quatorze": 14, "quatorzieme": 14,
    "quinze": 15, "quinzieme": 15,
    "seize": 16, "seizieme": 16,
    "dix-sept": 17, "dix sept": 17, "dixsept": 17,
    "dix-huit": 18, "dix huit": 18, "dixhuit": 18,
    "dix-neuf": 19, "dix neuf": 19, "dixneuf": 19,
    "vingt": 20, "vingtieme": 20,
    "vingt-et-un": 21, "vingt et un": 21, "vingt-un": 21, "vingt un": 21,
    "vingt-deux": 22, "vingt deux": 22,
    "vingt-trois": 23, "vingt trois": 23,
    "vingt-quatre": 24, "vingt quatre": 24,
    "vingt-cinq": 25, "vingt cinq": 25,
    "vingt-six": 26, "vingt six": 26,
    "vingt-sept": 27, "vingt sept": 27,
    "vingt-huit": 28, "vingt huit": 28,
    "vingt-neuf": 29, "vingt neuf": 29,
    "trente": 30, "trentieme": 30,
}

_ROMAN_LOOKUP: dict[str, int] = {
    **{roman.lower(): num for num, roman in ROMAN_YEARS.items()},
    "ier": 1,
}

_SANS_CULOTTIDE_FESTIVAL_DAY: dict[str, int] = {
    "vertu": 1,
    "genie": 2,
    "travail": 3,
    "opinion": 4,
    "recompenses": 5,
    "recompense": 5,
    "revolution": 6,
}


def is_sextile(year: int) -> bool:
    """Return True if Republican year ``year`` (1–14) is historically sextile (366 days)."""
    if year not in YEAR_STARTS:
        raise ValueError(f"French Republican year must be between 1 and 14, got {year}")
    return year in SEXTILE_YEARS


def _validate_republican(year: int, month: int, day: int) -> None:
    if year not in YEAR_STARTS:
        raise ValueError(f"French Republican year must be between 1 (I) and 14 (XIV), got {year}")
    if month < 1 or month > 13:
        raise ValueError(f"French Republican month must be 1–12 (or 13 for sans-culottides), got {month}")
    if month <= 12:
        if day < 1 or day > 30:
            raise ValueError(f"Day in {REPUBLICAN_MONTHS[month - 1]} must be 1–30, got {day}")
    else:
        max_comp = 6 if is_sextile(year) else 5
        if day < 1 or day > max_comp:
            raise ValueError(
                f"Complementary day in an {ROMAN_YEARS[year]} must be 1–{max_comp}, got {day}"
            )
    if year == 14 and (month > 4 or (month == 4 and day > 10)):
        raise ValueError(
            "French Republican calendar ended on 10 nivôse an XIV (1805-12-31)"
        )


@dataclass(frozen=True)
class RepublicanDate:
    """A date in the French Republican calendar (an I–XIV).

    ``month`` is 1–12 for vendémiaire–fructidor, and 13 for the complementary days
    (*sans-culottides* / *jours complémentaires*).
    """

    year: int
    month: int
    day: int

    def __post_init__(self) -> None:
        _validate_republican(self.year, self.month, self.day)

    @property
    def year_roman(self) -> str:
        return ROMAN_YEARS[self.year]

    @property
    def is_complementary(self) -> bool:
        return self.month == 13

    @property
    def month_name(self) -> str:
        if self.month == 13:
            return "jour complémentaire"
        return REPUBLICAN_MONTHS[self.month - 1]

    def to_gregorian(self) -> date:
        return republican_to_gregorian(self.year, self.month, self.day)

    def format_long(self) -> str:
        if self.month == 13:
            ordinal = "1er" if self.day == 1 else f"{self.day}e"
            festival = SANS_CULOTTIDES_NAMES[self.day - 1]
            return f"{ordinal} jour complémentaire ({festival}) an {self.year_roman}"
        day_str = "1er" if self.day == 1 else str(self.day)
        return f"{day_str} {self.month_name} an {self.year_roman}"

    def __str__(self) -> str:
        return self.format_long()


def republican_to_gregorian(year: int, month: int, day: int) -> date:
    """Convert a French Republican date (an I–XIV) to a Gregorian ``datetime.date``."""
    _validate_republican(year, month, day)
    offset = (month - 1) * 30 + (day - 1)
    return YEAR_STARTS[year] + timedelta(days=offset)


def gregorian_to_republican(gregorian_date: date) -> RepublicanDate:
    """Convert a Gregorian date within 1792-09-22..1805-12-31 to a ``RepublicanDate``."""
    if gregorian_date < MIN_GREGORIAN or gregorian_date > MAX_GREGORIAN:
        raise ValueError(
            f"Date {gregorian_date.isoformat()} is outside the French Republican calendar "
            f"era ({MIN_GREGORIAN.isoformat()} to {MAX_GREGORIAN.isoformat()})"
        )
    chosen_year = 1
    for yr in range(14, 0, -1):
        if gregorian_date >= YEAR_STARTS[yr]:
            chosen_year = yr
            break
    delta = (gregorian_date - YEAR_STARTS[chosen_year]).days
    month = delta // 30 + 1
    day = delta % 30 + 1
    return RepublicanDate(year=chosen_year, month=month, day=day)


def format_gregorian_long(gregorian_date: date) -> str:
    """Format a Gregorian date in unambiguous genealogical English (e.g. '9 November 1799')."""
    return f"{gregorian_date.day} {GREGORIAN_MONTHS_EN[gregorian_date.month - 1]} {gregorian_date.year}"


def _parse_french_int(token_str: str, *, allow_roman: bool = False) -> int | None:
    """Parse an Arabic integer, ordinal, French word number (1–30), or Roman numeral (I–XIV)."""
    cleaned = _fold(token_str).strip(" ,.;:°º")
    if not cleaned:
        return None
    # Strip trailing degree/ordinal markers after digits: 6°, 6e, 6ème, 1er, 1ère
    digit_match = re.fullmatch(r"(\d{1,2})(?:er|ere|re|eme|e|o)?", cleaned)
    if digit_match:
        return int(digit_match.group(1))
    normalized = re.sub(r"\s+", " ", cleaned)
    if normalized in _FRENCH_NUMBERS:
        return _FRENCH_NUMBERS[normalized]
    hyphenated = normalized.replace(" ", "-")
    if hyphenated in _FRENCH_NUMBERS:
        return _FRENCH_NUMBERS[hyphenated]
    if allow_roman and normalized in _ROMAN_LOOKUP:
        return _ROMAN_LOOKUP[normalized]
    return None


def _parse_year_fragment(fragment: str) -> int:
    """Extract Republican year 1–14 from the tail after the month / sans-culottide."""
    cleaned = _fold(fragment)
    # Remove trailing boilerplate like "de la république française", "de l'ère républicaine", etc.
    cleaned = re.sub(r"\bde\s+l[ae']?\s*(?:republique|empire|ere).*$", "", cleaned)
    cleaned = re.sub(r"[,.;:]", " ", cleaned)
    # Strip leading "de l'an", "l'an", "an", "annee"
    cleaned = re.sub(r"^\s*(?:de\s+)?(?:l['’]\s*)?(?:an|annee)\b", "", cleaned).strip()
    if not cleaned:
        raise ValueError(f"Could not find Republican year in {fragment!r}")
    # Try whole remaining phrase first, then first token(s)
    for candidate in (cleaned, " ".join(cleaned.split()[:2]), cleaned.split()[0]):
        value = _parse_french_int(candidate, allow_roman=True)
        if value is not None and 1 <= value <= 14:
            return value
    raise ValueError(f"Unrecognized Republican year: {fragment!r}")


def _parse_day_fragment(fragment: str) -> int:
    """Extract day number (1–30) from the lead-in before the month name."""
    cleaned = _fold(fragment)
    cleaned = re.sub(r"[,.;:]", " ", cleaned)
    # Remove common clerical lead-in phrases
    cleaned = re.sub(
        r"\b(?:ce\s+jourd['’]hui|aujourd['’]hui|le|du|de|la|jour|jours|fete|du|des)\b",
        " ",
        cleaned,
    )
    cleaned = re.sub(r"[°º]", "", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        raise ValueError(f"Could not find day number in {fragment!r}")
    # Try full cleaned string, then last 3, 2, 1 words (to survive extra preamble words)
    words = cleaned.split()
    for length in range(min(3, len(words)), 0, -1):
        candidate = " ".join(words[-length:])
        value = _parse_french_int(candidate, allow_roman=False)
        if value is not None:
            return value
    raise ValueError(f"Unrecognized French day number: {fragment!r}")


def _extract_leading_year(before: str) -> tuple[int, str] | None:
    """Extract an archival leading year like 'l'an douze de la République, ...'."""
    pattern = re.compile(
        r"\b(?:de\s+)?(?:l['’]\s*)?(?:an|annee)\s+([a-z0-9-]+)"
        r"(?:\s+de\s+l[ae']?\s*(?:republique(?:\s+francaise)?|empire(?:\s+francais)?|ere(?:\s+republicaine|\s+francaise)?))?"
    )
    match = pattern.search(before)
    if not match:
        return None
    year_val = _parse_french_int(match.group(1), allow_roman=True)
    if year_val is None or not (1 <= year_val <= 14):
        return None
    remainder = (before[: match.start()] + " " + before[match.end() :]).strip()
    return year_val, remainder


def parse_republican(text: str) -> RepublicanDate:
    """Parse a French Republican date from archival or compact text.

    Supports forms such as:
    - ``"18 brumaire an VIII"``
    - ``"le quinze brumaire an douze"``
    - ``"L'an douze de la République, le quinze brumaire"``
    - ``"1er vendémiaire an I"``
    - ``"6° sans-culottide an III"``
    - ``"sixième jour complémentaire an trois"``
    - ``"jour de la Révolution an III"``
    """
    folded = _fold(text).replace("’", "'")

    # 1. Check regular Republican months (vendémiaire..fructidor)
    month_pattern = "|".join(sorted(_MONTH_LOOKUP.keys(), key=len, reverse=True))
    match = re.search(rf"\b({month_pattern})\b", folded)
    if match:
        month = _MONTH_LOOKUP[match.group(1)]
        before = folded[: match.start()].strip()
        after = folded[match.end() :].strip()
        year: int | None = None
        if after:
            try:
                year = _parse_year_fragment(after)
            except ValueError:
                year = None
        if year is None:
            leading = _extract_leading_year(before)
            if leading is None:
                raise ValueError(f"Could not find Republican year in {text!r}")
            year, before = leading
        day = _parse_day_fragment(before)
        return RepublicanDate(year=year, month=month, day=day)

    # 2. Check sans-culottides / jours complémentaires
    comp_match = re.search(
        r"\b(?:jours?\s+complementaires?|complementaires?|sans[- ]?culottides?)\b",
        folded,
    )
    if comp_match:
        before = folded[: comp_match.start()].strip()
        after = folded[comp_match.end() :].strip()
        year = None
        if after:
            try:
                year = _parse_year_fragment(after)
            except ValueError:
                year = None
        # Day may appear before ("6° sans-culottide an III") or right after ("sans-culottide 6 an III")
        day: int | None = None
        if year is None:
            leading = _extract_leading_year(before)
            if leading is not None:
                year, before = leading
        if before:
            try:
                day = _parse_day_fragment(before)
            except ValueError:
                day = None
        if day is None:
            # Check if a festival name or leading day appears in `after` before "an"
            an_split = re.split(r"\b(?:de\s+)?(?:l['’]\s*)?(?:an|annee)\b", after, maxsplit=1)
            if len(an_split) == 2:
                lead, tail = an_split
                for fest, fday in _SANS_CULOTTIDE_FESTIVAL_DAY.items():
                    if re.search(rf"\b{fest}\b", lead):
                        day = fday
                        break
                if day is None and lead.strip():
                    day = _parse_day_fragment(lead)
                year = _parse_year_fragment("an " + tail)
                if day is not None:
                    return RepublicanDate(year=year, month=13, day=day)
        if day is None:
            raise ValueError(f"Could not determine complementary day in {text!r}")
        if year is None:
            raise ValueError(f"Could not find Republican year in {text!r}")
        return RepublicanDate(year=year, month=13, day=day)

    # 3. Check named complementary festival without the word "complémentaire"
    # e.g. "jour de la Révolution an III", "fête de la Vertu an II"
    for fest, fday in _SANS_CULOTTIDE_FESTIVAL_DAY.items():
        fest_match = re.search(rf"\b{fest}\b", folded)
        if fest_match:
            before = folded[: fest_match.start()].strip()
            after = folded[fest_match.end() :].strip()
            year = None
            if after:
                try:
                    year = _parse_year_fragment(after)
                except ValueError:
                    year = None
            if year is None:
                leading = _extract_leading_year(before)
                if leading is None:
                    raise ValueError(f"Could not find Republican year in {text!r}")
                year, _ = leading
            return RepublicanDate(year=year, month=13, day=fday)

    raise ValueError(f"Not a recognized French Republican date: {text!r}")


def parse_gregorian(text: str) -> date:
    """Parse a Gregorian date in ISO (YYYY-MM-DD), DD/MM/YYYY, or natural D Month YYYY form."""
    stripped = text.strip()
    iso_match = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", stripped)
    if iso_match:
        return date(int(iso_match.group(1)), int(iso_match.group(2)), int(iso_match.group(3)))

    dmy_match = re.fullmatch(r"(\d{1,2})[/.](\d{1,2})[/.](\d{4})", stripped)
    if dmy_match:
        return date(int(dmy_match.group(3)), int(dmy_match.group(2)), int(dmy_match.group(1)))

    folded = _fold(stripped)
    folded = re.sub(r"[,.;:]", " ", folded)
    folded = re.sub(r"\s+", " ", folded).strip()

    # D Month YYYY (e.g. "22 September 1792", "9 novembre 1799", "22 settembre 1792")
    dm_y = re.fullmatch(r"(\d{1,2})(?:er|st|nd|rd|th)?\s+([a-z]+)\s+(\d{4})", folded)
    if dm_y and dm_y.group(2) in _GREGORIAN_MONTH_LOOKUP:
        return date(int(dm_y.group(3)), _GREGORIAN_MONTH_LOOKUP[dm_y.group(2)], int(dm_y.group(1)))

    # Month D YYYY (e.g. "November 9, 1799")
    md_y = re.fullmatch(r"([a-z]+)\s+(\d{1,2})(?:st|nd|rd|th)?\s+(\d{4})", folded)
    if md_y and md_y.group(1) in _GREGORIAN_MONTH_LOOKUP:
        return date(int(md_y.group(3)), _GREGORIAN_MONTH_LOOKUP[md_y.group(1)], int(md_y.group(2)))

    raise ValueError(f"Unrecognized Gregorian date: {text!r}")


def convert_date(text: str, to: str | None = None) -> tuple[date, RepublicanDate, str]:
    """Convert ``text`` between French Republican and Gregorian calendars.

    Returns ``(gregorian_date, republican_date, target_calendar)`` where
    ``target_calendar`` is ``"gregorian"`` or ``"republican"``.
    """
    if to == "gregorian":
        rep = parse_republican(text)
        return rep.to_gregorian(), rep, "gregorian"
    if to == "republican":
        greg = parse_gregorian(text)
        return greg, gregorian_to_republican(greg), "republican"
    if to is not None:
        raise ValueError(f"Unsupported target calendar: {to!r}")

    # Auto-detect: try Republican first (distinctive month names / sans-culottides)
    try:
        rep = parse_republican(text)
        return rep.to_gregorian(), rep, "gregorian"
    except ValueError:
        pass
    greg = parse_gregorian(text)
    return greg, gregorian_to_republican(greg), "republican"


def _cmd_date(args: argparse.Namespace) -> int:
    try:
        greg, rep, target = convert_date(args.text, to=args.to)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    iso = greg.isoformat()
    greg_long = format_gregorian_long(greg)
    rep_long = rep.format_long()
    if target == "gregorian":
        print(f"{iso} ({greg_long})")
        print(f"Republican: {rep_long}")
    else:
        print(rep_long)
        print(f"Gregorian: {iso} ({greg_long})")
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    """Register the ``radici date`` CLI subcommand."""
    parser = subparsers.add_parser(
        "date",
        help="Convert dates between the French Republican (an I–XIV) and Gregorian calendars.",
    )
    parser.add_argument(
        "text",
        help="Date to convert (e.g. '18 brumaire an VIII', 'le quinze brumaire an douze', or '1799-11-09').",
    )
    parser.add_argument(
        "--to",
        choices=["republican", "gregorian"],
        default=None,
        help="Target calendar (default: auto-detect from input).",
    )
    parser.set_defaults(func=_cmd_date)
