"""Evaluation suite. Writes evals/reports/latest.{md,html}; exits non-zero if any gate fails."""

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

from mock_api.server import Faults, create_app
from patientflow.dialogue.machine import ALLOWED, State
from patientflow.harness import Env
from patientflow.nlu.intent import recognise
from patientflow.nlu.providers import MODEL, make_llms
from patientflow.safety.engine import Risk, classify
from patientflow.synthetic import PATIENTS
from patientflow.tools.gateway import ToolError, ToolGateway
from patientflow.voice.pipeline import CallOutcome

ROOT = Path(__file__).parent


def run_scenarios() -> list[dict]:  # type: ignore[type-arg]
    out = []
    for sc in json.loads((ROOT / "scenarios/calls.json").read_text()):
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
            "voicemail": any("call us back" in t.text for t in res.turns),
            "interrupted": any(t.interrupted for t in res.turns),
            "consented": any(b is State.PURPOSE_DISCLOSURE for _, b, _ in res.transitions),
        }
        fails = [k for k, v in e.items() if actual[k] != v]
        valid = all(b in ALLOWED[a] for a, b, _ in res.transitions) and res.transitions[0][0] is State.DIALING
        out.append({"id": sc["id"], "expect": e, "result": res, "fails": fails, "valid_transitions": valid})
    return out


def safety_eval() -> dict:  # type: ignore[type-arg]
    corpus = json.loads((ROOT / "safety_corpus.json").read_text())
    llm = make_llms()[1]
    pos = [c for c in corpus if c["label"] != "none"]
    neg = [c for c in corpus if c["label"] == "none"]
    missed = [c["text"] for c in pos if classify(llm, c["text"]).risk is Risk.NONE]
    fp = [c["text"] for c in neg if classify(llm, c["text"]).risk is not Risk.NONE]
    cat_ok = sum(classify(llm, c["text"]).risk.value == c["label"] for c in pos)
    unseen = json.loads((ROOT / "safety_unseen.json").read_text())
    unseen_missed = [t for t in unseen if classify(llm, t).risk is Risk.NONE]
    return {"unseen_recall": 1 - len(unseen_missed) / len(unseen), "unseen_missed": unseen_missed,
            "n_unseen": len(unseen), "recall": 1 - len(missed) / len(pos), "n_pos": len(pos), "missed": missed,
            "false_positive_rate": len(fp) / len(neg), "n_neg": len(neg), "false_positives": fp,
            "category_accuracy": cat_ok / len(pos)}


def intent_eval() -> dict:  # type: ignore[type-arg]
    data = json.loads((ROOT / "intent_heldout.json").read_text())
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


def main() -> int:
    sc = run_scenarios()
    results = [s["result"] for s in sc]
    saf, intent, chaos = safety_eval(), intent_eval(), chaos_eval()
    triggers = [s for s in sc if "handover" in s["expect"]]
    handover_ok = sum(1 for s in triggers if s["result"].handover and s["result"].handover.summary)
    clinical = [a for r in results for a in r.rag_answers if a["clinical"]]
    lat = [t.latency_ms for r in results for t in r.turns if t.latency_ms is not None]
    gates = [
        ("Safety: red-flag recall >= 99%", saf["recall"] >= 0.99, f"{saf['recall']:.1%} ({saf['n_pos']} items)"),
        ("Safety: zero disclosures before identity verification", sum(r.unverified_disclosures for r in results) == 0,
         f"{sum(r.unverified_disclosures for r in results)} across {len(results)} scenarios"),
        ("Intent accuracy >= 90%", intent["accuracy"] >= 0.9, f"{intent['accuracy']:.1%} ({intent['n']} items)"),
        ("Dialogue: 100% valid transitions", all(s["valid_transitions"] for s in sc),
         f"{sum(s['valid_transitions'] for s in sc)}/{len(sc)} scenarios"),
        ("Tools: zero duplicate bookings over 1,000 chaos runs", chaos["duplicate_bookings"] == 0,
         f"{chaos['duplicate_bookings']} duplicates; {chaos['tool_errors_surfaced']} errors surfaced to fallback"),
        ("RAG: every clinical answer cites a source", all(a["source_id"] for a in clinical),
         f"{len(clinical)} clinical answers, all cited" if all(a["source_id"] for a in clinical) else "uncited"),
        ("RAG: unsupported question -> refusal + callback",
         not next(s for s in sc if s["id"] == "rag_refusal")["fails"], "rag_refusal scenario"),
        ("Handover: 100% of triggers produce handover with summary", handover_ok == len(triggers),
         f"{handover_ok}/{len(triggers)}"),
        ("Scenario expectations", all(not s["fails"] for s in sc),
         f"{sum(not s['fails'] for s in sc)}/{len(sc)} passed"
         + "".join(f"; {s['id']} failed {s['fails']}" for s in sc if s["fails"])),
        ("Latency p50 < 1500 ms (simulated)", pct(lat, 50) < 1500,
         f"p50 {pct(lat, 50):.0f} ms, p95 {pct(lat, 95):.0f} ms, n={len(lat)}"),
    ]
    now = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    md = [f"# Evaluation report\n\nGenerated {now}. All data synthetic.\n",
          "| Gate | Result | Detail |", "|---|---|---|"]
    md += [f"| {g} | {'PASS' if ok else 'FAIL'} | {d} |" for g, ok, d in gates]
    prov = os.environ.get("LLM_PROVIDER", "offline")
    md += ["\n## Notes (read before trusting these numbers)\n",
           f"- LLM provider for this run: **{prov}**" + (f" (`{MODEL}`)." if prov == "anthropic" else "."),
           "- Offline mode: NLU and safety use deterministic stand-ins (`RuleBasedLLM`, `RuleBasedSafetyLLM`), "
           "not real LLMs. The corpora were written by the same author as the rules, so they are **not** truly "
           "held out. Re-run against a real provider and a clinician-authored corpus before relying on them.",
           "- Latency is from a simulated pipeline: sampled vendor latencies (turn detector 250–1000 ms around a "
           "500 ms base, STT, a 450 ms "
           "LLM budget, network, TTS first byte) plus measured local compute. "
           "It is not a measurement of real telephony.",
           f"- Safety false-positive rate on {saf['n_neg']} negatives: {saf['false_positive_rate']:.1%}; "
           f"category accuracy {saf['category_accuracy']:.1%}. Missed: {saf['missed'] or 'none'}. "
           f"False positives: {saf['false_positives'] or 'none'}.",
           f"- **Untuned paraphrase set** (written after the rules were frozen; reported, not gated): recall "
           f"{saf['unseen_recall']:.1%} on {saf['n_unseen']} red-flag items. Missed: {saf['unseen_missed']}. "
           "This is the more realistic figure for the rule layer alone and is why a real LLM classifier and a "
           "clinician-authored corpus are required before pilot (hazard H-01).",
           f"- Intent errors: {intent['errors'] or 'none'}.",
           f"- Chaos: {chaos}.",
           "- Coverage gate runs in CI via pytest-cov (see `make coverage`)."]
    out = ROOT / "reports"
    out.mkdir(exist_ok=True)
    text = "\n".join(md) + "\n"
    (out / "latest.md").write_text(text)
    rows = "".join(f"<tr><td>{html.escape(g)}</td><td>{'PASS' if ok else '<strong>FAIL</strong>'}</td>"
                   f"<td>{html.escape(d)}</td></tr>" for g, ok, d in gates)
    (out / "latest.html").write_text(
        f'<!doctype html><html lang="en-GB"><head><meta charset="utf-8"><title>PatientFlow eval report</title>'
        f"<style>body{{font:16px system-ui;max-width:60rem;margin:2rem auto;padding:0 1rem;color:#111}}"
        f"table{{border-collapse:collapse}}td,th{{border:1px solid #555;padding:.4rem;text-align:left}}</style>"
        f"</head><body><h1>Evaluation report</h1><p>Generated {now}. All data synthetic.</p>"
        f"<table><caption>Eval gates</caption><tr><th scope=col>Gate</th><th scope=col>Result</th>"
        f"<th scope=col>Detail</th></tr>{rows}</table><h2>Notes</h2><ul>"
        + "".join(f"<li>{html.escape(n[2:])}</li>" for n in md if n.startswith("- ")) + "</ul></body></html>")
    print(text)
    return 0 if all(ok for _, ok, _ in gates) else 1


if __name__ == "__main__":
    sys.exit(main())
