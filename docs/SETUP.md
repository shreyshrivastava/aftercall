# Setup

Keys go in a file called `secrets.local` in the project folder, one `KEY=value` per line. It is git-ignored, and every
`make` command loads it. Never commit it.

## Real phone calls (Twilio)

Twilio handles the phone line, speech-to-text and text-to-speech; AfterCall answers each turn via webhook.

1. Create a Twilio account and buy a UK number (trial accounts can only call your verified number).
2. Start `ngrok http 8000` and copy the https URL.
3. Put `TWILIO_ACCOUNT_SID` (starts with AC), `TWILIO_AUTH_TOKEN`, `TWILIO_FROM` (your Twilio number) and `PUBLIC_URL` (the ngrok URL) in `secrets.local`.
4. Run `make voice`, then `make call TO=+447...` (your own phone) in a second terminal. Answer as made-up patient PT-0004.

A request needs a valid Twilio signature, or the secret key in the webhook address plus the matching account ID.
Anything else is rejected. Call only your own phone: patients are synthetic.

## Storage and running more than one server

Call results, handover claims and the audit log are kept in a database (`src/aftercall/store.py`), so any
number of API servers can share them and a restart loses nothing.

- **`DATABASE_URL` unset:** an in-memory SQLite database. Fine for tests and a one-process demo; gone on restart.
- **Postgres:** `make db` starts one in Docker, then
  `export DATABASE_URL=postgresql+psycopg://postgres:devpw@localhost:55432/postgres` before `make voice`.
- A handover can only be claimed once, even when two staff click Claim on different servers at the same moment.
- Run the shared-database test against Postgres with `TEST_DATABASE_URL=<that url> uv run pytest tests/test_store.py`.

Still per process: a call that is in progress (its conversation state), the follow-up scheduler and
idempotency keys. Until those move to Redis, route each phone call to one server (sticky sessions).

## Natural voice (Azure)

The call page reads AfterCall's replies with an Azure Neural voice when a key is set, and with Chrome's built-in
voice otherwise (or if Azure fails on a line).

1. In the Azure portal, create a **Speech** resource in **UK South** and copy one of its keys.
2. Put `AZURE_SPEECH_KEY=<your key>` and `AZURE_SPEECH_REGION=uksouth` in `secrets.local`.
3. Optional: `AZURE_SPEECH_VOICE=en-GB-RyanNeural` (default `en-GB-SoniaNeural`).

Only AfterCall's own sentences go to Azure; the caller's audio stays on this Mac with Whisper. The server only
voices lines AfterCall actually said in that call, so the endpoint can't be used to synthesise arbitrary text.
Phone calls through Twilio still use Twilio's own voice.

## Streaming phone calls with barge-in (Pipecat + Twilio Media Streams)

> **Not working on real calls yet.** On a trial account Twilio never opened the audio stream. Use `make voice` for calls.

`make realtime` answers Twilio calls with a continuous two-way audio stream instead of one webhook per turn:

- **Barge-in:** Silero voice detection keeps listening while AfterCall talks; if the caller speaks for ~0.3 s,
  AfterCall stops mid-sentence and the cut-off turn is marked `interrupted` in the transcript.
- **Turn end:** a 0.6 s pause ends the caller's turn (tune `stop_secs` in `voice/realtime.py`).
- **Speech-to-text:** Azure, UK English, in UK South when `AZURE_SPEECH_KEY` is set; otherwise Whisper on this Mac.
- **Voice:** Azure Neural (`AZURE_SPEECH_VOICE`, default Sonia). Required for streaming calls.
- **Same brain:** the CallAgent, safety rules, state machine, store and staff console are unchanged.

Setup: the Twilio and Azure steps above, then `make realtime` instead of `make voice`.
The stream URL is only handed out by the signed `/twilio/answer` webhook, with a one-time token.
