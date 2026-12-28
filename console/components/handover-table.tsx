import type { Ticket } from "@/lib/api";
import { ClaimForm } from "@/components/claim-form";
import { Avatar, EmptyState, PriorityBadge, RiskTag, SlaTimer, TextLink } from "@/components/ui";

const RAIL = { P1: "border-l-p1", P2: "border-l-p2", P3: "border-l-p3" } as const;

export function HandoverTable({
  tickets,
  now,
  caption,
  compact = false,
}: {
  tickets: Ticket[];
  now: number;
  caption: string;
  compact?: boolean;
}) {
  if (!tickets.length) return <EmptyState>No one is waiting for a human.</EmptyState>;
  return (
    <div className="relative overflow-x-auto">
      <table className="w-full border-collapse text-left">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr className="border-b-2 border-border text-sm">
            <th scope="col" className="py-3 pr-4 pl-4 font-semibold">Patient</th>
            <th scope="col" className="py-3 pr-4 font-semibold">Priority</th>
            <th scope="col" className="py-3 pr-4 font-semibold">Reason</th>
            <th scope="col" className="py-3 pr-4 font-semibold">Response</th>
            {!compact && <th scope="col" className="py-3 font-semibold">Action</th>}
          </tr>
        </thead>
        <tbody>
          {tickets.map((t) => (
            <tr
              key={t.call_id}
              className={`border-b border-border align-top ${t.claimed_by ? "text-muted" : t.priority === "P1" ? "bg-p1-tint" : ""}`}
            >
              <td className={`border-l-4 py-3 pr-4 pl-3 ${t.claimed_by ? "border-l-transparent" : RAIL[t.priority]}`}>
                <div className="flex items-start gap-3">
                  <Avatar name={t.name} />
                  <div>
                    <TextLink href={`/calls/${t.call_id}`}>{t.name}</TextLink>
                    <br />
                    <span className="text-sm text-muted">NHS no. ending {t.nhs_last3}</span>
                  </div>
                </div>
              </td>
              <td className="py-3 pr-4">
                <PriorityBadge priority={t.priority} />
                <br />
                <span className="text-sm text-muted">{t.mode === "warm_transfer" ? "Warm transfer" : "Call back"}</span>
              </td>
              <td className="py-3 pr-4">
                <RiskTag risk={t.risk} />
              </td>
              <td className="py-3 pr-4">
                <SlaTimer dueBy={t.due_by} now={now} claimed={!!t.claimed_by} />
              </td>
              {!compact && (
                <td className="py-3">
                  {t.claimed_by ? (
                    <span className="text-sm">Claimed by {t.claimed_by.staff_name}</span>
                  ) : (
                    <ClaimForm callId={t.call_id} patient={t.name} />
                  )}
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
