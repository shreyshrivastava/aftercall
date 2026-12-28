# AfterCall

AfterCall rings patients after a GP appointment and asks how they're getting on. It can book another appointment, answer simple questions from approved text, and pass anything worrying to the practice team.

I built it as an independent proof of concept, to pick up where an AI receptionist such as QuantumLoopAI's EMMA leaves off. It isn't affiliated with QuantumLoopAI or the NHS.

> **Not for real patients.** Every patient here is made up, and no clinician has approved the safety scripts.

## Architecture

![Five layers, top to bottom. Patient: web or phone call. Speech: listening and talking. Decide: check for danger, understand, pick the next step. Act: identity, booking, answers, handover. Staff: saved calls and the staff website. The patient hears the reply.](docs/architecture.svg)

Qwen, the language model, works out what the patient means. Ordinary code picks every reply and makes every booking.

### One turn of a call

1. Speech recognition turns the patient's voice into text. That's Whisper on the web page and Twilio on the phone.
2. Fixed rules and Qwen both check for an emergency. If either finds one, the patient hears the 999, 111 or crisis script straight away.
3. Otherwise Qwen returns the request as structured data. When it isn't confident, AfterCall asks the patient to say it another way.
4. A state machine picks the next step. Nothing personal is said until two of the patient's details match.
5. Code then books the slot, reads out approved text or creates a handover for staff.
6. The patient hears the scripted reply, and staff can see the call in the console.

## Try it

You need an Apple Silicon Mac, Python 3.12, [uv](https://docs.astral.sh/uv/), Node 22+, Chrome and [Ollama](https://ollama.com).

```bash
ollama pull qwen3:8b
uv sync --python 3.12
npm ci --prefix console
```

| Command | What you get |
|---|---|
| `make voice` | A voice call at http://localhost:8000/voice (open it in Chrome) |
| `make console` | The staff console at http://localhost:3000, while `make voice` is running |
| `make demo` | A follow-up story as text, from handoff to emergency. No AI model or keys needed |
| `make check` | Every backend check that runs on GitHub |

The first voice call downloads the Whisper model (about 3 GB). Without an Azure key, the page uses the browser's voice.

The [demo guide](docs/demo-guide.md) has a five-minute script. Phone calls, Azure voice and Postgres are covered in [setup](docs/setup-guide.md).

## Where it fits

| Product | What it does | What it means for AfterCall |
|---|---|---|
| [EMMA](https://www.quantumloopai.com/helpdesk/who-is-emma) (QuantumLoopAI) | Answers calls to GP surgeries, collects requests and books routine appointments | AfterCall starts where that first call ends |
| [MARIA](https://assets.applytosupply.digitalmarketplace.service.gov.uk/g-cloud-15/documents/725005/870623262096397-service-definition-document-2026-01-30-1453.pdf) (QuantumLoopAI) | Outbound reminders, recalls and vaccination campaigns. The company says outbound calling is [in beta](https://www.quantumloopai.com/helpdesk/who-is-emma) | AfterCall focuses on something narrower: checking on a patient after care |
| [Dora](https://www.dovepress.com/evaluation-of-routine-clinical-deployment-of-an-autonomous-artificial--peer-reviewed-fulltext-article-OPTH) (Ufonia) | Follow-up calls after cataract surgery in NHS hospitals. When it found no concerns, that was right 99.5% of the time (763 of 767) | Follow-up calls can work in the NHS, if they lean towards caution and are properly studied |
| [Hippocratic AI](https://hippocraticai.com/ai-agents-that-call-your-patients) | Patient calls in the US, including after hospital discharge, with a nurse available | A person should always be easy to reach |

*Checked on 28 December 2026, from each company's own pages and one published study.*

## Safety choices

- The emergency rules always apply. Qwen can raise a risk but never lower one.
- If a message looks safe, each sentence is checked again on its own. A made-up "system note" can't hide a symptom in another sentence.
- Patients give two matching details before they hear anything personal. After two failed tries the call ends, and nothing is revealed.
- Identity, bookings and opting out are read back and need a clear yes.
- Medical questions get approved, in-date text. If there isn't any, AfterCall says it can't answer and asks staff to call back.
- Patients can ask for a person at any time. Staff get a priority, a summary and a time limit.

## Results

Run on 28 December 2026 with Qwen3 8B on a laptop. [Full report](reports/eval/2026-12-28-qwen3-8b.md).

| Check | Result |
|---|---|
| Emergencies caught, main set | 90 of 90 |
| Emergencies caught, new wording the rules weren't tuned on | **19 of 20** with Qwen, 4 of 20 with offline rules only |
| False alarms | 0 of 30 |
| Understood what the patient wanted | 57 of 58 |
| Test conversations that ended correctly | 27 of 27 |
| Duplicate bookings in 1,000 runs with forced faults | 0 |
| Typical reply time (target 1.5 s) | **2.1 s, missed** |

The test sets are small and I wrote them myself, so a clinician needs to write their own before any pilot. Reply time comes from a simulation that includes real Qwen timings, not from phone calls. The one emergency Qwen missed was "I can't stay awake". It has its own rule now, so the report says 20, but 19 is the fair score.

## Known limits

- The booking diary is a mock, and it offers bank holidays.
- The call ends after one booking.
- An attack inside the same sentence as a symptom can still get through.
- I haven't properly tested accents, speech difficulties or noisy phone lines.
- It only speaks English.
- A call in progress is lost if the server restarts.

## Before a real pilot

It would need a test set written by clinicians, a signed safety case (DCB0129) and a medical device assessment before anything else.

Replies are too slow today. I'd move to a hosted model in the UK and stream the audio live, so patients can interrupt naturally. Bookings would go through IM1 or GP Connect, and handovers would land in the tools the practice already uses.

I'd also test it with people of different ages, with different accents and with speech difficulties, and give anyone it doesn't work for a quick route to a person.

## Project layout

```
src/aftercall/     the app
  dialogue/        runs the conversation
  safety/          spots emergencies
  nlu/             works out what the patient wants
  identity.py      checks who the patient is
  tools/           books appointments
  rag/             finds approved answers
  handover/        passes calls to staff
  scheduler/       decides when to call
  voice/           web and phone calls
  api/             serves the staff website
console/           staff website (Next.js)
knowledge/         approved answers
mock_api/          pretend booking system
tests/             automated tests
evals/             safety and conversation checks
reports/eval/      test results
scripts/           demo and data import
docs/              guides, design and compliance
```

Built with Python, FastAPI, Qwen3 8B (Ollama), Whisper, Azure Speech, Twilio, SQLAlchemy, Next.js and TypeScript.

More detail: [system design](docs/system-design.md) · [decisions](docs/adr/) · [safety case draft](docs/compliance/clinical-safety-case.md) · [what still needs sign-off](docs/compliance/sign-off-checklist.md)
