"""Synthetic patients only. Names are obviously fake; NHS numbers use the 999 test range."""

from datetime import date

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
    ]
}

assert all(nhs_number_valid(p.nhs_number) for p in PATIENTS.values())
