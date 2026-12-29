import { expect, test, type Page } from "@playwright/test";

// A 10-second tone stands in for AfterCall's voice, and a tone we switch on and off for the caller's.
function wav() {
  const b = Buffer.alloc(44 + 160_000, 0);
  b.write("RIFF", 0); b.writeUInt32LE(36 + 160_000, 4); b.write("WAVEfmt ", 8); b.writeUInt32LE(16, 16);
  b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22); b.writeUInt32LE(8000, 24); b.writeUInt32LE(16_000, 28);
  b.writeUInt16LE(2, 32); b.writeUInt16LE(16, 34); b.write("data", 36); b.writeUInt32LE(160_000, 40);
  return b;
}

async function startCall(page: Page, mustHear = false) {
  const sent: string[] = [];
  const line = { azure: true, call_id: "T", ended: false, must_hear: mustHear, say: ["A long line."] };
  await page.route("**/voice/start*", (r) => r.fulfill({ json: line }));
  await page.route("**/voice/T/speech", (r) => r.fulfill({ body: wav(), contentType: "audio/wav" }));
  await page.route("**/voice/T/audio*", (r) => {
    sent.push(r.request().url());
    return r.fulfill({ json: { ...line, heard: "Stop there", say: ["Sure."] } });
  });
  await page.addInitScript(() => {
    const w = window as unknown as { voice: (on: boolean) => void; started: number };
    navigator.mediaDevices.getUserMedia = async () => {
      const ctx = new AudioContext(), osc = ctx.createOscillator(), gain = ctx.createGain();
      const out = ctx.createMediaStreamDestination();
      gain.gain.value = 0;
      osc.connect(gain).connect(out);
      osc.start();
      w.voice = (on) => { gain.gain.value = on ? 0.3 : 0; };
      return out.stream;
    };
    w.started = 0;
    const play = HTMLMediaElement.prototype.play;
    HTMLMediaElement.prototype.play = function () { w.started++; return play.call(this); };
  });
  await page.goto("http://localhost:8100/voice");
  await page.click("#go");
  await page.waitForFunction(() => (window as unknown as { started: number }).started === 1);
  await page.waitForTimeout(300);
  return sent;
}

const speak = async (page: Page, ms: number) => {
  await page.evaluate(() => (window as unknown as { voice: (on: boolean) => void }).voice(true));
  await page.waitForTimeout(ms);
  await page.evaluate(() => (window as unknown as { voice: (on: boolean) => void }).voice(false));
};

test("speaking over AfterCall stops it and it answers", async ({ page }) => {
  const sent = await startCall(page);
  await speak(page, 800);
  await expect(page.locator("#said-you")).toHaveText("Stop there", { timeout: 4000 }); // the line lasts 10 s
  expect(sent[0]).toContain("cut=true");
});

test("a short noise does not stop AfterCall", async ({ page }) => {
  const sent = await startCall(page);
  await speak(page, 60);
  await page.waitForTimeout(2000);
  expect(sent).toHaveLength(0);
  await expect(page.locator("#status")).toHaveText("AfterCall is speaking…");
});

test("the recording notice cannot be cut short", async ({ page }) => {
  const sent = await startCall(page, true);
  await speak(page, 800);
  await page.waitForTimeout(2000);
  expect(sent).toHaveLength(0);
  await expect(page.locator("#status")).toHaveText("AfterCall is speaking…");
});
