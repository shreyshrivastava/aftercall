import type { CallSummary } from "@/lib/api";

export const OUTCOME: Record<string, string> = {
  answered: "Answered",
  no_answer: "No answer",
  voicemail: "Voicemail",
  busy: "Busy",
};

export function callResult(c: Pick<CallSummary, "booked" | "opted_out" | "handover" | "verified" | "outcome">) {
  if (c.opted_out) return "Opted out";
  if (c.booked) return "Appointment booked";
  if (c.handover) return "Passed to staff";
  if (c.outcome !== "answered") return "No conversation";
  return c.verified ? "Completed" : "Identity not verified";
}
