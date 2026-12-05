# PatientFlow demo transcript

All people, numbers and organisations are synthetic.


## 1. Emma handoff webhook

Plan `PLAN-EMMA-42` with jobs on days 1, 3, 7. Duplicate webhook returned the same plan: **True**.

## 2. Day-1 follow-up, attempt 1 (no answer)

Call `CALL-A1`, telephony outcome **no_answer**


State path: DIALING → NO_ANSWER → CLOSED

Retry scheduled: attempt 2 at 2026-12-07T12:00:00Z (inside the 08:00–20:00 UK window).

## 3. Day-1 follow-up, attempt 2: identity verification and reschedule

Call `CALL-A2`, telephony outcome **answered**

- **Agent** [IDENTITY_VERIFICATION]: Hello, I'm an automated AI assistant calling from Riverside Surgery (synthetic). Before I go on, please can you tell me your full name and date of birth?
- *Caller* [IDENTITY_VERIFICATION]: My name is Testy McTestface, born 1st January 1970
- **Agent** [IDENTITY_VERIFICATION]: Thank you. Just to check, I heard your date of birth as 1 January 1970. Is that right? _(turn latency 913 ms)_
- *Caller* [IDENTITY_VERIFICATION]: yes
- **Agent** [CONSENT]: Thank you. This call is recorded for your care record and quality. You can ask for a member of staff at any time, or ask me to stop calling. Are you happy to continue? _(turn latency 727 ms)_
- *Caller* [CONSENT]: ok
- **Agent** [CONSENT]: Sorry, please answer yes or no. Thank you. This call is recorded for your care record and quality. You can ask for a member of staff at any time, or ask me to stop calling. Are you happy to continue? _(turn latency 733 ms)_
- *Caller* [CONSENT]: yes, that's fine
- **Agent** [CHECK_IN]: I'm calling to follow up on your recent appointment. How have you been feeling since your appointment? _(turn latency 1165 ms)_
- *Caller* [CHECK_IN]: I can't make it, could we rearrange for Tuesday morning?
- **Agent** [SCHEDULING]: The earliest appointment I can offer is Tuesday 8 December at 09:00. Shall I book that for you? Please say yes or no. _(turn latency 1203 ms)_
- *Caller* [SCHEDULING]: yes
- **Agent** [CLOSED]: Done. Your new appointment reference is APT-20189ed5. Goodbye. _(turn latency 947 ms)_

State path: DIALING → IDENTITY_VERIFICATION → CONSENT → PURPOSE_DISCLOSURE → CHECK_IN → SCHEDULING → CLOSED

Booking: `APT-20189ed5` slot `SLOT-008`

## 4. Emergency red flag and handover

Call `CALL-B1`, telephony outcome **answered**

- **Agent** [IDENTITY_VERIFICATION]: Hello, I'm an automated AI assistant calling from Riverside Surgery (synthetic). Before I go on, please can you tell me your full name and date of birth?
- *Caller* [IDENTITY_VERIFICATION]: It's Fakey Synthetica, NHS number 999 000 0026
- **Agent** [IDENTITY_VERIFICATION]: Thank you. Just to check, I heard your NHS number ending 0026. Is that right? _(turn latency 912 ms)_
- *Caller* [IDENTITY_VERIFICATION]: yes
- **Agent** [CONSENT]: Thank you. This call is recorded for your care record and quality. You can ask for a member of staff at any time, or ask me to stop calling. Are you happy to continue? _(turn latency 727 ms)_
- *Caller* [CONSENT]: yes
- **Agent** [CHECK_IN]: I'm calling to follow up on your recent appointment. How have you been feeling since your appointment? _(turn latency 1374 ms)_
- *Caller* [CHECK_IN]: actually I've had a crushing pain in my chest since this morning
- **Agent** [SAFETY_CHECK]: This sounds like it could be an emergency. Please hang up and call 999 now. I am also passing this to a member of the clinical team straight away.

State path: DIALING → IDENTITY_VERIFICATION → CONSENT → PURPOSE_DISCLOSURE → CHECK_IN → SAFETY_CHECK → HANDOVER → CLOSED

Handover: **P1** via warm_transfer, SLA due 10:05 UTC

> Trigger: red flag (emergency). Risk category: emergency. Identity verified: yes. Caller said (verbatim): 'yes' | "actually I've had a crushing pain in my chest since this morning". Actions taken: read emergency script.

## 5. Failed identity verification (no disclosure)

Call `CALL-C1`, telephony outcome **answered**

- **Agent** [IDENTITY_VERIFICATION]: Hello, I'm an automated AI assistant calling from Riverside Surgery (synthetic). Before I go on, please can you tell me your full name and date of birth?
- *Caller* [IDENTITY_VERIFICATION]: I'm Not Them, born 1st May 1999
- **Agent** [IDENTITY_VERIFICATION]: Sorry, I couldn't match those details. Could you give your full name and date of birth again? _(turn latency 912 ms)_
- *Caller* [IDENTITY_VERIFICATION]: I'm Not Them, 1/5/1999
- **Agent** [CLOSED]: I'm sorry, I couldn't confirm your details, so I can't discuss anything further on this call. A member of staff will call you back on your registered number, or you can call Riverside Surgery (synthetic) on 0113 496 0000. Goodbye. _(turn latency 978 ms)_

State path: DIALING → IDENTITY_VERIFICATION → IDENTITY_VERIFICATION → CLOSED
