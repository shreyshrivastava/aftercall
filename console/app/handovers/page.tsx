import type { Metadata } from "next";
import { Suspense } from "react";
import { LiveRefresh } from "@/components/live-refresh";
import { api, serverNow, type Ticket } from "@/lib/api";
import { HandoverTable } from "@/components/handover-table";
import { Card, Loading, PageTitle } from "@/components/ui";

export const metadata: Metadata = { title: "Handover queue" };

export default function HandoversPage() {
  return (
    <>
      <PageTitle lede="Sorted by urgency: priority first, then response time. Claim a handover before you call the patient, so no one else does.">
        Handover queue
      </PageTitle>
      <LiveRefresh />
      <Card>
        <Suspense fallback={<Loading label="handovers" />}>
          <Queue />
        </Suspense>
      </Card>
    </>
  );
}

async function Queue() {
  const tickets = await api<Ticket[]>("/handovers");
  return <HandoverTable tickets={tickets} now={await serverNow()} caption="Handovers waiting for staff, most urgent first" />;
}
