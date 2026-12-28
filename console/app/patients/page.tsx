import type { Metadata } from "next";
import { Suspense } from "react";
import { LiveRefresh } from "@/components/live-refresh";
import { api, type PatientCalls } from "@/lib/api";
import { callResult } from "@/lib/format";
import { Card, EmptyState, Loading, PageTitle, PriorityBadge, TextLink } from "@/components/ui";

export const metadata: Metadata = { title: "Patients" };

export default function PatientsPage() {
  return (
    <>
      <PageTitle lede="Each patient on a follow-up plan and every call AfterCall made to them.">Patients</PageTitle>
      <LiveRefresh />
      <Suspense fallback={<Loading label="patients" />}>
        <PatientList />
      </Suspense>
    </>
  );
}

async function PatientList() {
  const patients = await api<PatientCalls[]>("/patients");
  if (!patients.length) return <EmptyState>No patients are on a follow-up plan.</EmptyState>;
  return (
    <div className="grid gap-6">
      {patients.map((p) => (
        <Card key={p.patient_ref}>
          <h2 className="text-xl font-bold">
            {p.name} <span className="text-sm font-normal text-muted">NHS no. ending {p.nhs_last3}</span>
          </h2>
          {p.calls.length ? (
            <ul className="mt-4 grid gap-2">
              {p.calls.map((c) => (
                <li key={c.call_id} className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-border pb-2">
                  <TextLink href={`/calls/${c.call_id}`}>{c.call_id}</TextLink>
                  <span>{callResult(c)}</span>
                  {c.handover && <PriorityBadge priority={c.handover} />}
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState>No calls made yet.</EmptyState>
          )}
        </Card>
      ))}
    </div>
  );
}
