// Server-only: holds the staff token. Never import from a "use client" file.
const API_URL = process.env.API_URL ?? "http://localhost:8000";

export type Priority = "P1" | "P2" | "P3";
export type Patient = { patient_ref: string; name: string; nhs_last3: string };
export type Ticket = Patient & {
  call_id: string;
  priority: Priority;
  risk: string;
  mode: "warm_transfer" | "callback_ticket";
  summary: string;
  created_at: string;
  due_by: string;
  claimed_by: { staff_name: string; at: string } | null;
};
export type CallSummary = Patient & {
  call_id: string;
  outcome: string;
  final_state: string;
  verified: boolean;
  booked: boolean;
  opted_out: boolean;
  handover: Priority | null;
  turns: number;
};
export type Turn = { speaker: "agent" | "caller"; text: string; state: string; interrupted: boolean; red_flag: boolean };
export type CallDetail = Omit<CallSummary, "turns"> & {
  turns: Turn[];
  ticket: Ticket | null;
  booking: Record<string, string> | null;
  rag_answers: { question: string; answer: string; source_id: string | null }[];
};
export type Overview = {
  calls: number;
  answered: number;
  verified: number;
  booked: number;
  opted_out: number;
  handovers: Partial<Record<Priority, number>>;
  open_handovers: number;
  overdue: number;
};
export type PatientCalls = Patient & { calls: CallSummary[] };

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}/console${path}`, {
    ...init,
    cache: "no-store",
    headers: {
      ...init?.headers,
      "Content-Type": "application/json",
      Authorization: `Bearer ${process.env.CONSOLE_TOKEN ?? ""}`,
    },
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new ApiError(res.status, body.detail ?? res.statusText);
  }
  return res.json() as Promise<T>;
}

/** Request time for SLA countdowns. Async so it runs after uncached data, as Cache Components requires. */
export async function serverNow(): Promise<number> {
  return Date.now();
}
