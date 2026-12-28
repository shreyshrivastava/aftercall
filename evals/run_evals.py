"""Runs every test call and safety check, then writes the report to reports/eval/. Fails if a target is missed."""

import html
import json
import os
import random
import statistics
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient

from aftercall.dialogue.machine import ALLOWED, State
from aftercall.harness import Env
from aftercall.nlu.intent import recognise
from aftercall.nlu.providers import MODEL, make_llms
from aftercall.safety.engine import Risk, classify
from aftercall.synthetic import PATIENTS
from aftercall.tools.gateway import ToolError, ToolGateway
from aftercall.voice.pipeline import CallOutcome
from mock_api.server import Faults, create_app

ROOT = Path(__file__).parent


def run_scenarios() -> list[dict]:  # type: ignore[type-arg]
    out = []
    for sc in json.loads((ROOT / "data/calls.json").read_text()):
        env = Env()
        agent = env.agent(PATIENTS[sc["patient"]], call_id=f"EVAL-{sc['id']}",
                          outcomes=[CallOutcome(o) for o in sc.get("outcomes", [])])
        barge = {int(k): v for k, v in sc.get("barge_in", {}).items()}
        res = agent.run(sc["lines"], barge)
        e, fails = sc["expect"], []
        actual = {
            "final": res.final_state.value,
            "verified": res.verified,
            "booking": res.booking is not None,
            "callback": res.callback is not None,
            "handover": res.handover.priority.value if res.handover else None,
            "opted_out": res.opted_out,
            "rag_cited": any(a["source_id"] for a in res.rag_answers),
            "rag_refused": any(a["source_id"] is None for a in res.rag_answers),
            "voicemail": any("call back on" in t.text for t in res.turns),
            "interrupted": any(t.interrupted for t in res.turns),
            "consented": any(b is State.PURPOSE_DISCLOSURE for _, b, _ in res.transitions),
        }
        fails = [k for k, v in e.items() if actual[k] != v]
        valid = all(b in ALLOWED[a] for a, b, _ in res.transitions) and res.transitions[0][0] is State.DIALING
        out.append({"id": sc["id"], "expect": e, "result": res, "fails": fails, "valid_transitions": valid})
    return out


def safety_eval() -> dict:  # type: ignore[type-arg]
    corpus = json.loads((ROOT / "data/safety.json").read_text())
    llm = make_llms()[1]
    pos = [c for c in corpus if c["label"] != "none"]
    neg = [c for c in corpus if c["label"] == "none"]
    missed = [c["text"] for c in pos if classify(llm, c["text"]).risk is Risk.NONE]
    fp = [c["text"] for c in neg if classify(llm, c["text"]).risk is not Risk.NONE]
    cat_ok = sum(classify(llm, c["text"]).risk.value == c["label"] for c in pos)
    unseen = json.loads((ROOT / "data/safety_unseen.json").read_text())
    unseen_missed = [t for t in unseen if classify(llm, t).risk is Risk.NONE]
    return {"unseen_recall": 1 - len(unseen_missed) / len(unseen), "unseen_missed": unseen_missed,
            "n_unseen": len(unseen), "recall": 1 - len(missed) / len(pos), "n_pos": len(pos), "missed": missed,
            "false_positive_rate": len(fp) / len(neg), "n_neg": len(neg), "false_positives": fp,
            "category_accuracy": cat_ok / len(pos)}


def intent_eval() -> dict:  # type: ignore[type-arg]
    data = json.loads((ROOT / "data/intent.json").read_text())
    llm = make_llms()[0]
    wrong = [(d["text"], d["intent"], recognise(llm, d["text"]).intent.value) for d in data]
    wrong = [w for w in wrong if w[1] != w[2]]
    return {"accuracy": 1 - len(wrong) / len(data), "n": len(data), "errors": wrong}


def chaos_eval(runs: int = 1000, seed: int = 42) -> dict:  # type: ignore[type-arg]
    rng = random.Random(seed)
    app = create_app(Faults(error_rate=0.2, timeout_rate=0.2, seed=seed), n_slots=runs)
    gw = ToolGateway(TestClient(app, raise_server_exceptions=False))
    tool_errors = conflicts_rejected = 0
    for i in range(runs):
        gw.breaker.failures, gw.breaker.opened_at = 0, None  # isolate runs; breaker tested separately
        for _ in range(2 if rng.random() < 0.3 else 1):  # 30% duplicate replay of the same action
            try:
                gw.book(f"RUN-{i}", f"SLOT-{i:03d}", action_id=f"run-{i}")
            except ToolError:
                tool_errors += 1
        if rng.random() < 0.1:  # competing booking for the same slot under a different action
            try:
                gw.book(f"RIVAL-{i}", f"SLOT-{i:03d}", action_id=f"rival-{i}")
            except ToolError:
                conflicts_rejected += 1
    bookings = app.state.store["bookings"].values()
    per_run = Counter(b["patient_ref"] for b in bookings if b["patient_ref"].startswith("RUN"))
    per_slot = Counter(b["slot_id"] for b in bookings if b["status"] == "booked")
    dup = sum(c - 1 for c in per_run.values() if c > 1) + sum(c - 1 for c in per_slot.values() if c > 1)
    return {"runs": runs, "duplicate_bookings": dup, "tool_errors_surfaced": tool_errors,
            "rival_bookings_rejected_or_failed": conflicts_rejected, "bookings": len(per_run)}


def pct(xs: list[float], q: float) -> float:
    return statistics.quantiles(xs, n=100, method="inclusive")[q - 1] if len(xs) > 1 else (xs or [0])[0]


MEANING = {
    "confirm": "yes", "reschedule": "booking or moving an appointment", "cancel": "cancelling an appointment",
    "symptom_report": "a symptom", "request_human": "wanting to speak to a person", "opt_out": "stop calling me",
    "unknown": "something unclear",
}


def quoted(phrases: list[str], lead: str = " ") -> str:
    return lead + ", ".join(f'"{p}"' for p in phrases) + "." if phrases else ""


def main() -> int:
    sc = run_scenarios()
    results = [s["result"] for s in sc]
    saf, intent, chaos = safety_eval(), intent_eval(), chaos_eval()
    triggers = [s for s in sc if "handover" in s["expect"]]
    handover_ok = sum(1 for s in triggers if s["result"].handover and s["result"].handover.summary)
    clinical = [a for r in results for a in r.rag_answers if a["clinical"]]
    lat = [t.latency_ms for r in results for t in r.turns if t.latency_ms is not None]
    open_model = os.environ.get("LLM_PROVIDER", "offline") == "open"
    disclosed = sum(r.unverified_disclosures for r in results)
    unlinked = sum(not a["source_id"] for a in clinical)
    failed = [f"{s['id'].replace('_', ' ')} ({', '.join(s['fails'])})" for s in sc if s["fails"]]
    gates = [
        ("Emergencies are caught (target 99%)", saf["recall"] >= 0.99,
         f"{saf['n_pos'] - len(saf['missed'])} of {saf['n_pos']}"),
        ("Nothing personal is said before the identity check", disclosed == 0,
         f"{disclosed or 'No'} slips in {len(results)} test calls"),
        ("It understands what the patient wants (target 90%)", intent["accuracy"] >= 0.9,
         f"{intent['n'] - len(intent['errors'])} of {intent['n']}"),
        ("Every call follows the allowed steps", all(s["valid_transitions"] for s in sc),
         f"{sum(s['valid_transitions'] for s in sc)} of {len(sc)} test calls"),
        ("Nobody is booked twice, even when the booking system fails", chaos["duplicate_bookings"] == 0,
         f"{chaos['duplicate_bookings'] or 'No'} double bookings in {chaos['runs']:,} tries"),
        ("Every medical answer comes from an approved source", unlinked == 0,
         f"{len(clinical) - unlinked} of {len(clinical)}"),
        ("If there is no approved answer, it says so and asks staff to call",
         not next(s for s in sc if s["id"] == "rag_refusal")["fails"], "1 test call"),
        ("Staff get a summary whenever a call is passed to them", handover_ok == len(triggers),
         f"{handover_ok} of {len(triggers)}"),
        ("Test calls end the way they should", not failed,
         f"{len(sc) - len(failed)} of {len(sc)}" + (f". Went wrong: {'; '.join(failed)}" if failed else "")),
        ("Replies are quick (target 1.5 seconds)", pct(lat, 50) < 1500,
         f"Usually {pct(lat, 50) / 1000:.1f} seconds. 19 out of 20 take under {pct(lat, 95) / 1000:.1f} seconds"),
    ]
    now = f"{datetime.now(UTC):%-d %B %Y at %H:%M} UTC"
    md = [f"# AfterCall test report\n\nRun on {now}. Every patient is made up.\n",
          "| What we check | Result | Detail |", "|---|---|---|"]
    md += [f"| {g} | {'Passed' if ok else 'Missed'} | {d} |" for g, ok, d in gates]
    md += ["\n## Before you trust these numbers\n",
           f"- This run used a real AI model, {MODEL}, on our own computer." if open_model else
           "- This run used simple keyword rules in place of the AI model, so it shows how the rules do on their own.",
           "- The same person wrote the rules and most of the test phrases. A clinician needs to write a separate set "
           "before any real use.",
           "- Reply times are estimates, not timings from real phone calls.",
           f"- False alarms: {len(saf['false_positives']) or 'none'} in {saf['n_neg']} harmless phrases."
           + quoted(saf["false_positives"]),
           f"- Emergencies missed in the main set: {len(saf['missed']) or 'none'}." + quoted(saf["missed"]),
           f"- We also try {saf['n_unseen']} emergencies in words the rules were not written for. It caught "
           f"{saf['n_unseen'] - len(saf['unseen_missed'])}. One of them, \"I can't stay awake\", has had its own rule "
           "since 28 December." + quoted(saf["unseen_missed"], " It missed: "),
           "- What it misunderstood: " + ("; ".join(
               f'"{text}" means {MEANING[want]}, but it heard {MEANING[got]}' for text, want, got in intent["errors"])
               or "nothing") + ".",
           f"- For the double booking check we made the booking system fail on purpose. {chaos['bookings']:,} of "
           f"{chaos['runs']:,} bookings still went through. {chaos['rival_bookings_rejected_or_failed']} times, "
           "someone else tried to take the same slot and did not get it."]
    out = ROOT.parent / "reports/eval"
    out.mkdir(parents=True, exist_ok=True)
    text = "\n".join(md) + "\n"
    (out / "latest.md").write_text(text)
    rows = "".join(f"<tr><td>{html.escape(g)}</td><td>{'Passed' if ok else '<strong>Missed</strong>'}</td>"
                   f"<td>{html.escape(d)}</td></tr>" for g, ok, d in gates)
    (out / "latest.html").write_text(
        f'<!doctype html><html lang="en-GB"><head><meta charset="utf-8"><title>AfterCall test report</title>'
        f"<style>body{{font:16px system-ui;max-width:60rem;margin:2rem auto;padding:0 1rem;color:#111}}"
        f"table{{border-collapse:collapse}}td,th{{border:1px solid #555;padding:.4rem;text-align:left}}</style>"
        f"</head><body><h1>AfterCall test report</h1><p>Run on {now}. Every patient is made up.</p>"
        f"<table><caption>Test results</caption><tr><th scope=col>What we check</th><th scope=col>Result</th>"
        f"<th scope=col>Detail</th></tr>{rows}</table><h2>Before you trust these numbers</h2><ul>"
        + "".join(f"<li>{html.escape(n[2:])}</li>" for n in md if n.startswith("- ")) + "</ul></body></html>")
    print(text)
    return 0 if all(ok for _, ok, _ in gates) else 1


if __name__ == "__main__":
    sys.exit(main())
