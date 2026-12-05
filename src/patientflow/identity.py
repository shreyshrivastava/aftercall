"""Identity verification: two identifiers before any disclosure."""

import re
from datetime import date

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


class Claimed(BaseModel):
    full_name: str | None = None
    dob: date | None = None
    nhs_number: str | None = None


def _norm(s: str) -> str:
    return " ".join(s.lower().split())


def verify(record: PatientRecord, claimed: Claimed) -> bool:
    """True only when at least two identifiers match exactly."""
    matches = 0
    if claimed.full_name and _norm(claimed.full_name) == _norm(record.full_name):
        matches += 1
    if claimed.dob and claimed.dob == record.dob:
        matches += 1
    if claimed.nhs_number and nhs_number_valid(claimed.nhs_number):
        if re.sub(r"\s", "", claimed.nhs_number) == record.nhs_number:
            matches += 1
    return matches >= 2
