import type { Metadata } from "next";
import { Suspense } from "react";
import { LiveRefresh } from "@/components/live-refresh";
import { api, type CallSummary } from "@/lib/api";
import { callResult, OUTCOME } from "@/lib/format";
import { Card, EmptyState, Loading, PageTitle, PriorityBadge, TextLink } from "@/components/ui";

export const metadata: Metadata = { title: "Calls" };


export default function CallsPage() {
  return (
    <>
      <PageTitle lede="Every follow-up call, with what happened. Open a call to read the full transcript.">Calls</PageTitle>
      <LiveRefresh />
      <Card>
        <Suspense fallback={<Loading label="calls" />}>
          <CallTable />
        </Suspense>
      </Card>
    </>
  );
}

async function CallTable() {
  const calls = await api<CallSummary[]>("/calls");
  if (!calls.length) return <EmptyState>No calls yet. Calls appear here once AfterCall starts following up.</EmptyState>;
  return (
    <div className="relative overflow-x-auto">
      <table className="w-full border-collapse text-left">
        <caption className="sr-only">All follow-up calls</caption>
        <thead>
          <tr className="border-b-2 border-border text-sm">
            <th scope="col" className="py-3 pr-4 font-semibold">Patient</th>
            <th scope="col" className="py-3 pr-4 font-semibold">Call</th>
            <th scope="col" className="py-3 pr-4 font-semibold">Result</th>
            <th scope="col" className="py-3 font-semibold">Handover</th>
          </tr>
        </thead>
        <tbody>
          {calls.map((c) => (
            <tr key={c.call_id} className="border-b border-border">
              <td className="py-3 pr-4">
                <TextLink href={`/calls/${c.call_id}`}>{c.name}</TextLink>
                <span className="sr-only">, call {c.call_id}</span>
              </td>
              <td className="py-3 pr-4">
                {OUTCOME[c.outcome] ?? c.outcome}
                <br />
                <span className="text-sm text-muted">{c.call_id}</span>
              </td>
              <td className="py-3 pr-4">{callResult(c)}</td>
              <td className="py-3">{c.handover ? <PriorityBadge priority={c.handover} /> : <span className="text-muted">None</span>}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
