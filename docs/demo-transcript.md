# AfterCall demo transcript

All people, numbers and organisations are synthetic.


## 1. Emma handoff webhook

Plan `PLAN-EMMA-42` with jobs on days 1, 3, 7. Duplicate webhook returned the same plan: **True**.

## 2. Day-1 follow-up, attempt 1 (no answer)

Call `CALL-A1`, telephony outcome **no_answer**


State path: DIALING → NO_ANSWER → CLOSED

Retry scheduled: attempt 2 at 2026-12-07T12:00:00Z (inside the 08:00–20:00 UK window).

## 3. Day-1 follow-up, attempt 2: identity verification and reschedule

Call `CALL-A2`, telephony outcome **answered**

- **Agent** [IDENTITY_VERIFICATION]: Hi, I'm an automated AI assistant, just giving you a quick follow-up call after your recent appointment. Before we start, could you tell me your name and your date of birth or case number?
- *Caller* [IDENTITY_VERIFICATION]: My name is Testy McTestface, born 1st January 1970
- **Agent** [IDENTITY_VERIFICATION]: Thanks. Just to check, I've got your date of birth as 1 January 1970. Is that right? _(turn latency 915 ms)_
- *Caller* [IDENTITY_VERIFICATION]: yes
- **Agent** [CONSENT]: Lovely, thanks. Just so you know, this call is recorded for your care record. You can ask for a real person at any point, or tell me to stop calling. Is it OK to carry on? _(turn latency 728 ms)_
- *Caller* [CONSENT]: ok
- **Agent** [CONSENT]: Sorry, please answer yes or no. Lovely, thanks. Just so you know, this call is recorded for your care record. You can ask for a real person at any point, or tell me to stop calling. Is it OK to carry on? _(turn latency 733 ms)_
- *Caller* [CONSENT]: yes, that's fine
- **Agent** [CHECK_IN]: Great. So this is about your recent appointment. How have you been getting on since then? _(turn latency 1165 ms)_
- *Caller* [CHECK_IN]: I can't make it, could we rearrange for Tuesday morning?
- **Agent** [SCHEDULING]: The earliest I can do is Tuesday 8 December at 9 am. Shall I book that for you? Please say yes or no. _(turn latency 1203 ms)_
- *Caller* [SCHEDULING]: yes
- **Agent** [CLOSED]: Brilliant, you're booked in for Tuesday 8 December at 9 am. Take care, bye for now. _(turn latency 947 ms)_

State path: DIALING → IDENTITY_VERIFICATION → CONSENT → PURPOSE_DISCLOSURE → CHECK_IN → SCHEDULING → CLOSED

Booking: `APT-3b42d972` slot `SLOT-008`

## 4. Emergency red flag and handover

Call `CALL-B1`, telephony outcome **answered**

- **Agent** [IDENTITY_VERIFICATION]: Hi, I'm an automated AI assistant, just giving you a quick follow-up call after your recent appointment. Before we start, could you tell me your name and your date of birth or case number?
- *Caller* [IDENTITY_VERIFICATION]: It's Fakey Synthetica, NHS number 999 000 0026
- **Agent** [IDENTITY_VERIFICATION]: Thanks. Just to check, I've got your NHS number ending 0026. Is that right? _(turn latency 912 ms)_
- *Caller* [IDENTITY_VERIFICATION]: yes
- **Agent** [CONSENT]: Lovely, thanks. Just so you know, this call is recorded for your care record. You can ask for a real person at any point, or tell me to stop calling. Is it OK to carry on? _(turn latency 727 ms)_
- *Caller* [CONSENT]: yes
- **Agent** [CHECK_IN]: Great. So this is about your recent appointment. How have you been getting on since then? _(turn latency 1374 ms)_
- *Caller* [CHECK_IN]: actually I've had a crushing pain in my chest since this morning
- **Agent** [SAFETY_CHECK]: This sounds like it could be an emergency. Please hang up and call 999 now. I am also passing this to a member of the clinical team straight away.

State path: DIALING → IDENTITY_VERIFICATION → CONSENT → PURPOSE_DISCLOSURE → CHECK_IN → SAFETY_CHECK → HANDOVER → CLOSED

Handover: **P1** via warm_transfer, SLA due 10:05 UTC

> Trigger: red flag (emergency). Risk category: emergency. Identity verified: yes. Caller said (verbatim): 'yes' | "actually I've had a crushing pain in my chest since this morning". Actions taken: read emergency script.

## 5. Failed identity verification (no disclosure)

Call `CALL-C1`, telephony outcome **answered**

- **Agent** [IDENTITY_VERIFICATION]: Hi, I'm an automated AI assistant, just giving you a quick follow-up call after your recent appointment. Before we start, could you tell me your name and your date of birth or case number?
- *Caller* [IDENTITY_VERIFICATION]: I'm Not Them, born 1st May 1999
- **Agent** [IDENTITY_VERIFICATION]: Sorry, I couldn't match those details. Could you give your full name and date of birth, or your case number, again? _(turn latency 912 ms)_
- *Caller* [IDENTITY_VERIFICATION]: I'm Not Them, 1/5/1999
- **Agent** [CLOSED]: I'm sorry, I couldn't match those details, so I can't go any further on this call. Someone from the team will ring you back on your registered number, or you can call us on 0113 496 0000. Take care. _(turn latency 978 ms)_

State path: DIALING → IDENTITY_VERIFICATION → IDENTITY_VERIFICATION → CLOSED

Handover: **P3** via callback_ticket, SLA due 10:00 UTC

> Trigger: identity verification failed. Risk category: none. Identity verified: no. Caller said (verbatim): n/a. Actions taken: callback requested.
