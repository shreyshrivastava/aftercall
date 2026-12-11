"""Synthetic patients only. Names are obviously fake; NHS numbers use the 999 test range."""

import json
from datetime import date
from pathlib import Path

from patientflow.identity import PatientRecord, nhs_number_valid

PATIENTS: dict[str, PatientRecord] = {
    p.patient_ref: p
    for p in [
        PatientRecord(patient_ref="PT-0001", full_name="Testy McTestface", dob=date(1970, 1, 1),
                      nhs_number="9990000018", phone="+447700900001"),
        PatientRecord(patient_ref="PT-0002", full_name="Fakey Synthetica", dob=date(1985, 6, 15),
                      nhs_number="9990000026", phone="+447700900002"),
        PatientRecord(patient_ref="PT-0003", full_name="Dummy Placeholder", dob=date(1952, 12, 31),
                      nhs_number="9990000034", phone="+447700900003"),
        # Made-up test scenario for hands-on voice testing; not a real person's record.
        PatientRecord(patient_ref="PT-0004", full_name="Shrey Srivastava", dob=date(1999, 5, 21),
                      nhs_number="9990000042", phone="+447700900004", case_number="143",
                      follow_up="your appointment with Dr Patel on 2 December about your headaches, when you were "
                                "advised to take paracetamol and keep a headache diary"),
    ]
}
# 100 more from a Synthea sample, converted by scripts/import_synthea.py.
PATIENTS |= {p.patient_ref: p for p in (PatientRecord.model_validate(d) for d in json.loads(
    (Path(__file__).parent / "data/synthea_patients.json").read_text()))}

assert all(nhs_number_valid(p.nhs_number) for p in PATIENTS.values())
