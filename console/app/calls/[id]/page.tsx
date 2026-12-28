import { notFound } from "next/navigation";
import { Suspense } from "react";
import { api, serverNow, ApiError, type CallDetail } from "@/lib/api";
import { callResult, OUTCOME } from "@/lib/format";
import { LiveRefresh } from "@/components/live-refresh";
import { ClaimForm } from "@/components/claim-form";
import {
  Avatar,
  Card,
  Loading,
  PriorityBadge,
  RiskTag,
  SlaTimer,
  TextLink,
} from "@/components/ui";

export default function CallPage({ params }: PageProps<"/calls/[id]">) {
  return (
    <>
      <p className="mb-4">
        <TextLink href="/calls">Back to all calls</TextLink>
      </p>
      <Suspense fallback={<Loading label="call" />}>
        <Call params={params} />
      </Suspense>
    </>
  );
}

async function Call({
  params,
}: {
  params: PageProps<"/calls/[id]">["params"];
}) {
  const { id } = await params;
  let c: CallDetail;
  try {
    c = await api<CallDetail>(`/calls/${encodeURIComponent(id)}`);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) notFound();
    throw e;
  }
  const now = await serverNow();
  return (
    <>
      {c.final_state !== "CLOSED" && <LiveRefresh />}
      <div className="mb-8 flex items-center gap-4">
        <Avatar name={c.name} />
        <div>
          <h1 className="text-[28px] leading-9 font-bold">{c.name}</h1>
          <p className="mt-2 text-muted">
            NHS no. ending {c.nhs_last3} · {c.call_id} ·{" "}
            {OUTCOME[c.outcome] ?? c.outcome} · {callResult(c)}
          </p>
        </div>
      </div>
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
        <Card title="Transcript">
          {c.turns.length ? (
            <ol className="grid gap-4">
              {c.turns.map((t, i) => {
                const agent = t.speaker === "agent";
                return (
                  <li
                    key={i}
                    className={`flex max-w-[85%] items-start gap-3 ${agent ? "justify-self-start" : "flex-row-reverse justify-self-end"}`}
                  >
                    <Avatar
                      name={agent ? "After Call" : c.name}
                      tone={agent ? "agent" : "patient"}
                    />
                    <div
                      className={`rounded-card border px-4 py-3 ${agent ? "rounded-tl-none border-agent bg-agent" : "rounded-tr-none border-border bg-patient"} ${t.red_flag ? "border-2 border-p1 bg-p1-tint" : ""}`}
                    >
                      <p className="text-sm font-semibold">
                        {agent ? "AfterCall" : "Patient"}
                        {t.red_flag && (
                          <span className="ml-2 rounded bg-p1 px-1.5 py-0.5 text-white">
                            Red flag
                          </span>
                        )}
                      </p>
                      <p className="mt-1">
                        {t.text}
                        {t.interrupted && (
                          <span className="text-muted"> (interrupted)</span>
                        )}
                      </p>
                    </div>
                  </li>
                );
              })}
            </ol>
          ) : (
            <p className="text-muted">
              No conversation took place on this call.
            </p>
          )}
        </Card>
        <div className="grid content-start gap-6">
          {c.ticket && (
            <Card title="Handover">
              <div className="flex flex-wrap gap-2">
                <PriorityBadge priority={c.ticket.priority} />
                <RiskTag risk={c.ticket.risk} />
              </div>
              <p className="mt-3">
                <SlaTimer
                  dueBy={c.ticket.due_by}
                  now={now}
                  claimed={!!c.ticket.claimed_by}
                />
              </p>
              <h3 className="mt-4 text-sm font-semibold">
                Summary written by AfterCall
              </h3>
              <p className="mt-1">{c.ticket.summary}</p>
              <div className="mt-4">
                {c.ticket.claimed_by ? (
                  <p>Claimed by {c.ticket.claimed_by.staff_name}</p>
                ) : (
                  <ClaimForm callId={c.call_id} patient={c.name} />
                )}
              </div>
            </Card>
          )}
          <Card title="Call details">
            <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2">
              <dt className="font-semibold">Identity</dt>
              <dd>{c.verified ? "Verified" : "Not verified"}</dd>
              <dt className="font-semibold">Booking</dt>
              <dd>
                {c.booking ? Object.values(c.booking).join(", ") : "None"}
              </dd>
              <dt className="font-semibold">Opted out</dt>
              <dd>{c.opted_out ? "Yes" : "No"}</dd>
            </dl>
          </Card>
          {c.rag_answers.length > 0 && (
            <Card title="Clinical answers given">
              <ul className="grid gap-3">
                {c.rag_answers.map((a, i) => (
                  <li key={i}>
                    <p>{a.answer}</p>
                    <p className="text-sm text-muted">
                      {a.source_id
                        ? `Source: ${a.source_id}`
                        : "Not answered: no approved source"}
                    </p>
                  </li>
                ))}
              </ul>
            </Card>
          )}
        </div>
      </div>
    </>
  );
}
