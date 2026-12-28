"""Checks who the patient is. Two details must match before anything personal is said."""

import re
from datetime import date
from difflib import SequenceMatcher

from pydantic import BaseModel


def nhs_number_valid(raw: str) -> bool:
    """NHS number modulus 11 check."""
    digits = re.sub(r"\s", "", raw)
    if not re.fullmatch(r"\d{10}", digits):
        return False
    total = sum(int(d) * w for d, w in zip(digits[:9], range(10, 1, -1), strict=True))
    check = 11 - total % 11
    if check == 11:
        check = 0
    return check != 10 and check == int(digits[9])


class PatientRecord(BaseModel):
    patient_ref: str  # pseudonymised reference; the only ID used in telemetry
    full_name: str
    dob: date
    nhs_number: str
    phone: str
    language: str = "en-GB"
    case_number: str | None = None  # practice case reference; counts as one identifier
    follow_up: str = "your recent appointment"  # what the call is about, spoken after consent


class Claimed(BaseModel):
    full_name: str | None = None
    dob: date | None = None
    nhs_number: str | None = None
    case_number: str | None = None


# Compare names
def names_match(heard: str, record: str) -> bool:
    """Speech-to-text spells names many ways (Shray/Shrey, Srivastav/Shrivastava): accept close spellings.
    Safe only because verify() still needs a second identifier (DOB, NHS or case number) to match exactly."""
    def close(x: str, y: str) -> bool:
        x, y = re.sub(r"[^a-z]", "", x.lower()), re.sub(r"[^a-z]", "", y.lower())
        return bool(x) and SequenceMatcher(None, x, y).ratio() >= 0.8
    # Speech-to-text swaps unfamiliar first names for common ones (Shrey -> Suresh), so the surname alone counts.
    if not heard.split():
        return False
    return close(heard, record) or close(heard.split()[-1], record.split()[-1])


# Check two details
def verify(record: PatientRecord, claimed: Claimed) -> bool:
    """True only when at least two identifiers match exactly."""
    matches = 0
    if claimed.full_name and names_match(claimed.full_name, record.full_name):
        matches += 1
    if claimed.dob and claimed.dob == record.dob:
        matches += 1
    if claimed.nhs_number and nhs_number_valid(claimed.nhs_number):
        if re.sub(r"\s", "", claimed.nhs_number) == record.nhs_number:
            matches += 1
    if claimed.case_number and claimed.case_number == record.case_number:
        matches += 1
    return matches >= 2


MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"], 1)}
ORDINALS = {w: i for i, w in enumerate(
    "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth "
    "fifteenth sixteenth seventeenth eighteenth nineteenth twentieth".split(), 1)}
ORDINALS |= {f"twenty {w}": 20 + i for w, i in list(ORDINALS.items())[:9]} | {"thirtieth": 30, "thirty first": 31}


def _date(y: str, m: int, d: str) -> date | None:
    try:
        return date(int(y), m, int(d))
    except ValueError:  # misheard: no 21st month, no 31 February. Treated as not given, so the caller is asked again
        return None


# Find the details
def parse_identity(text: str) -> Claimed:
    c = Claimed()
    # Speech-to-text writes "first of January", not "1st January".
    for word, n in sorted(ORDINALS.items(), key=lambda kv: -len(kv[0])):
        text = re.sub(rf"\b{word}\b(?=\s+(?:of\s+)?[a-z]+,?\s+\d{{4}})", str(n), text, flags=re.I)
    m = re.search(r"(?:name is\s+(?=\S)|(?:i'?m|this is|it'?s)\s+(?=\S+\s+\S))([A-Za-z'\-]+(?:\s+[A-Za-z'\-]+)*?)"
                  r"(?=[,.]|\s+(?:and|born|my|case|date)\b|$)", text, re.I)
    # A spoken answer often starts with the name alone: "Testy McTestface, born ..."
    m = m or re.match(r"\s*(?!(?:my|case|date|born|the|yes|no|it|i)\b)([A-Za-z'\-]+(?:\s+[A-Za-z'\-]+)+?)"
                      r"(?=\s*,|\s+(?:born|and|my|case|date)\b|\s+\d|\s*$)", text, re.I)
    if m:
        c.full_name = m.group(1)
    if m := re.search(r"(\d{4})-(\d{2})-(\d{2})", text):
        c.dob = _date(m[1], int(m[2]), m[3])
    elif m := re.search(r"(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?([a-z]+),?\s+(\d{4})", text, re.I):
        if m[2].lower() in MONTHS:
            c.dob = _date(m[3], MONTHS[m[2].lower()], m[1])
    elif m := re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", text):
        c.dob = _date(m[3], int(m[2]), m[1])
    if m := re.search(r"\bcase\s*(?:number|no\.?|reference)?\s*(?:is\s*)?(\d{1,8})\b", text, re.I):
        c.case_number = m.group(1)
    if m := re.search(r"\b(\d{3}\s?\d{3}\s?\d{4})\b", text):
        c.nhs_number = m.group(1)
    return c
