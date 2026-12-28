"use server";

import { refresh } from "next/cache";
import { api, ApiError } from "@/lib/api";

export type ClaimState = { error?: string; ok?: boolean };

export async function claimHandover(_: ClaimState, form: FormData): Promise<ClaimState> {
  const callId = String(form.get("call_id") ?? "");
  const staffName = String(form.get("staff_name") ?? "").trim();
  if (!staffName) return { error: "Enter your name to claim this handover." };
  if (staffName.length > 80) return { error: "Name must be 80 characters or fewer." };
  try {
    await api(`/handovers/${encodeURIComponent(callId)}/claim`, {
      method: "POST",
      body: JSON.stringify({ staff_name: staffName }),
    });
  } catch (e) {
    return { error: e instanceof ApiError ? e.message : "Could not reach AfterCall. Try again." };
  }
  refresh();
  return { ok: true };
}
