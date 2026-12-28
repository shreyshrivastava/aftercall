import { Suspense } from "react";
import { api, serverNow, type CallSummary, type Overview, type Priority, type Ticket } from "@/lib/api";
import { callResult } from "@/lib/format";
import { LiveRefresh } from "@/components/live-refresh";
import { HandoverTable } from "@/components/handover-table";
import { Avatar, Card, Loading, PageTitle, StatCard, TextLink } from "@/components/ui";

export default function OverviewPage() {
  return (
    <>
      <PageTitle lede="Who needs a human, and how soon. Figures cover every follow-up call AfterCall has made.">
        Overview
      </PageTitle>
      <LiveRefresh />
      <Suspense fallback={<Loading label="overview" />}>
        <Stats />
      </Suspense>
    </>
  );
}

async function Stats() {
  const [o, queue, calls] = await Promise.all([
    api<Overview>("/overview"),
    api<Ticket[]>("/handovers"),
    api<CallSummary[]>("/calls"),
  ]);
  const pct = (n: number) => (o.calls ? `${Math.round((100 * n) / o.calls)}% of calls` : "");
  const now = await serverNow();
  const open = queue.filter((t) => !t.claimed_by);
  const urgent = open.slice(0, 5);
  const byPriority: [Priority, string, string][] = [
    ["P1", "Within 5 minutes", "border-p1"],
    ["P2", "Within an hour", "border-p2"],
    ["P3", "Within a day", "border-p3"],
  ];
  return (
    <div className="grid gap-6">
      <section aria-labelledby="waiting" className="rounded-card border border-border bg-surface p-6">
        <div className="flex flex-wrap items-end justify-between gap-6">
          <div>
            <h2 id="waiting" className="text-sm font-semibold text-muted">Waiting for a human</h2>
            <p className="mt-1 text-5xl font-bold tabular-nums">{o.open_handovers}</p>
            <p className={`mt-1 ${o.overdue ? "font-bold text-p1" : "text-muted"}`}>
              {o.overdue ? `${o.overdue} past their response time` : "None past their response time"}
            </p>
          </div>
          <ul className="flex flex-wrap gap-3">
            {byPriority.map(([p, when, border]) => (
              <li key={p} className={`min-w-36 rounded-card border border-border border-l-4 ${border} px-4 py-3`}>
                <p className="text-2xl font-bold tabular-nums">{open.filter((t) => t.priority === p).length}</p>
                <p className="text-sm">
                  <span className="font-semibold">{p}</span> <span className="text-muted">· {when}</span>
                </p>
              </li>
            ))}
          </ul>
        </div>
      </section>
      <div className="grid gap-6 sm:grid-cols-3">
        <StatCard label="Calls answered" value={o.answered} context={`of ${o.calls} calls made`} />
        <StatCard label="Identity verified" value={o.verified} context={pct(o.verified)} />
        <StatCard label="Appointments booked" value={o.booked} context={`${o.opted_out} patients opted out`} />
      </div>
      <Card title="Latest calls">
        <ul className="grid gap-3">
          {calls.slice(0, 5).map((c) => (
            <li key={c.call_id} className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <Avatar name={c.name} />
              <TextLink href={`/calls/${c.call_id}`}>{c.name}</TextLink>
              <span className={c.final_state === "CLOSED" ? "text-muted" : "font-semibold"}>{callResult(c)}</span>
              <span className="text-sm text-muted">{c.call_id}</span>
            </li>
          ))}
        </ul>
        <p className="mt-4">
          <TextLink href="/calls">See all calls</TextLink>
        </p>
      </Card>
      <Card title="Most urgent">
        <HandoverTable tickets={urgent} now={now} caption="The five most urgent unclaimed handovers" compact />
        <p className="mt-4">
          <TextLink href="/handovers">See the full handover queue</TextLink>
        </p>
      </Card>
    </div>
  );
}
