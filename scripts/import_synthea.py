"""Convert a Synthea CSV sample (synthetic, Apache-2.0) into UK-format test patients.

Usage: python scripts/import_synthea.py <dir with patients.csv and encounters.csv>
Writes src/patientflow/data/synthea_patients.json. Only synthetic data goes in: names are Synthea's,
NHS numbers are in the 999 test range, phones in Ofcom's 07700 900xxx drama range."""

import csv
import json
import re
import sys
from pathlib import Path

OUT = Path(__file__).parents[1] / "src/patientflow/data/synthea_patients.json"
VISITS = {"ambulatory", "outpatient", "wellness", "urgentcare"}


def nhs_number(seq: int) -> str | None:
    base = f"999{seq:06d}"
    check = 11 - sum(int(d) * w for d, w in zip(base, range(10, 1, -1), strict=True)) % 11
    return None if check == 10 else base + str(0 if check == 11 else check)


def main(src: Path) -> None:
    last: dict[str, tuple[str, str]] = {}
    with open(src / "encounters.csv") as f:
        for e in csv.DictReader(f):
            if e["ENCOUNTERCLASS"] in VISITS and e["START"] > last.get(e["PATIENT"], ("",))[0]:
                last[e["PATIENT"]] = (e["START"], e["DESCRIPTION"])
    out, seq = [], 100
    with open(src / "patients.csv") as f:
        for p in csv.DictReader(f):
            if p["DEATHDATE"] or p["Id"] not in last:
                continue
            while (nhs := nhs_number(seq)) is None:
                seq += 1
            n = len(out) + 1
            out.append({
                "patient_ref": f"PT-{1000 + n}",
                "full_name": re.sub(r"\d", "", f"{p['FIRST']} {p['LAST']}"),  # Synthea appends digits to names
                "dob": p["BIRTHDATE"], "nhs_number": nhs, "phone": f"+4477009{n + 100:05d}",
                "last_visit": {"date": last[p["Id"]][0][:10], "reason": last[p["Id"]][1]}})
            seq += 1
            if n == 899:  # end of the 07700 900100-900999 range
                break
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1) + "\n")
    print(f"wrote {len(out)} patients to {OUT}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
