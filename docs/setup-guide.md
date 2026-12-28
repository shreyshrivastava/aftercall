# Setup

Keys go in a file called `secrets.local` in the project folder, one `KEY=value` per line. Every `make`
command reads it, and git ignores it. Never commit it.

## Real phone calls (Twilio)

Twilio runs the phone line, turns speech into text and reads the replies aloud. AfterCall decides what to say.

1. Create a Twilio account and buy a UK number (trial accounts can only call your verified number).
2. Give the server on port 8000 a public https address, so Twilio can reach it.
3. Put `TWILIO_ACCOUNT_SID` (starts with AC), `TWILIO_AUTH_TOKEN`, `TWILIO_FROM` (your Twilio number) and `PUBLIC_URL` (that https address) in `secrets.local`.
4. Run `make voice`, then `make call TO=+447...` (your own phone) in a second terminal. Answer as made-up patient PT-0004.

AfterCall only accepts requests it can tell came from Twilio, using either Twilio's signature or a secret key in the web
address plus your account ID. Only call your own phone, because the patients are made up.

## Storage and running more than one server

Calls, handover claims and the audit log are saved in a database (`src/aftercall/store.py`).

- **`DATABASE_URL` unset:** everything is kept in memory. That is fine for a demo, but a restart clears it.
- **Postgres:** nothing is lost on a restart, and several servers can share it. `make db` starts one in Docker. Then run
  `export DATABASE_URL=postgresql+psycopg://postgres:devpw@localhost:55432/postgres` before `make voice`.
- A handover can only be claimed once, even when two staff click Claim on different servers at the same moment.
- Run the shared-database test against Postgres with `TEST_DATABASE_URL=<that url> uv run pytest tests/test_store.py`.

Calls in progress and planned calls still live in one server's memory. If you run several servers, keep each phone call on
the same one.

## Natural voice (Azure)

The call page reads AfterCall's replies with an Azure Neural voice when a key is set, and with Chrome's built-in
voice otherwise (or if Azure fails on a line).

1. In the Azure portal, create a **Speech** resource in **UK South** and copy one of its keys.
2. Put `AZURE_SPEECH_KEY=<your key>` and `AZURE_SPEECH_REGION=uksouth` in `secrets.local`.
3. Optional: `AZURE_SPEECH_VOICE=en-GB-RyanNeural` (default `en-GB-SoniaNeural`).

Only AfterCall's own sentences go to Azure; the caller's audio stays on this Mac with Whisper. The server only
reads out lines from that call, so nobody can use your Azure key for other text.
Phone calls through Twilio still use Twilio's own voice.
