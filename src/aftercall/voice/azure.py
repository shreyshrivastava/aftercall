"""Azure Neural text-to-speech over REST (no SDK). Only AfterCall's own lines are sent, never the caller's audio.
Needs AZURE_SPEECH_KEY and AZURE_SPEECH_REGION (use uksouth so text stays in the UK)."""

import os
from xml.sax.saxutils import escape

import httpx

from aftercall.log import event

VOICE = os.environ.get("AZURE_SPEECH_VOICE", "en-GB-SoniaNeural")


def configured() -> bool:
    return bool(os.environ.get("AZURE_SPEECH_KEY") and os.environ.get("AZURE_SPEECH_REGION"))


def ssml(text: str, voice: str = VOICE) -> str:
    return (f"<speak version='1.0' xml:lang='en-GB'><voice name='{escape(voice, {chr(39): '&apos;'})}'>"
            f"{escape(text)}</voice></speak>")


def synthesize(text: str) -> bytes:
    """MP3 of one line. Raises httpx.HTTPError on failure; the page then falls back to the browser voice."""
    try:
        return _request(text)
    except httpx.HTTPError as e:  # one blip must not switch the voice mid-call
        event("azure_speech_retry", error=type(e).__name__,
              status=e.response.status_code if isinstance(e, httpx.HTTPStatusError) else None)
        return _request(text)


def _request(text: str) -> bytes:
    region = os.environ["AZURE_SPEECH_REGION"]
    r = httpx.post(f"https://{region}.tts.speech.microsoft.com/cognitiveservices/v1", content=ssml(text),
                   headers={"Ocp-Apim-Subscription-Key": os.environ["AZURE_SPEECH_KEY"],
                            "Content-Type": "application/ssml+xml", "User-Agent": "aftercall",
                            "X-Microsoft-OutputFormat": "audio-24khz-48kbitrate-mono-mp3"}, timeout=5)
    r.raise_for_status()
    return r.content
