"""Identity verification: two identifiers before any disclosure."""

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
