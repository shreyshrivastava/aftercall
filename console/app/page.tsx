import { Suspense } from "react";
import { api, serverNow, type Overview, type Ticket } from "@/lib/api";
import { HandoverTable } from "@/components/handover-table";
import { Card, Loading, PageTitle, StatCard, TextLink } from "@/components/ui";

export default function OverviewPage() {
  return (
    <>
      <PageTitle lede="Who needs a human, and how soon. Figures cover every follow-up call AfterCall has made.">
        Overview
      </PageTitle>
      <Suspense fallback={<Loading label="overview" />}>
        <Stats />
      </Suspense>
    </>
  );
}

async function Stats() {
  const [o, queue] = await Promise.all([api<Overview>("/overview"), api<Ticket[]>("/handovers")]);
  const pct = (n: number) => (o.calls ? `${Math.round((100 * n) / o.calls)}% of calls` : "");
  const now = await serverNow();
  const urgent = queue.filter((t) => !t.claimed_by).slice(0, 5);
  return (
    <div className="grid gap-6">
      <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Waiting for a human"
          value={o.open_handovers}
          context={o.overdue ? `${o.overdue} past their response time` : "None past their response time"}
        />
        <StatCard label="Calls answered" value={o.answered} context={`${o.calls} calls made`} />
        <StatCard label="Identity verified" value={o.verified} context={pct(o.verified)} />
        <StatCard label="Appointments booked" value={o.booked} context={`${o.opted_out} patients opted out`} />
      </div>
      <Card title="Most urgent">
        <HandoverTable tickets={urgent} now={now} caption="The five most urgent unclaimed handovers" compact />
        <p className="mt-4">
          <TextLink href="/handovers">See the full handover queue</TextLink>
        </p>
      </Card>
    </div>
  );
}
