# AfterCall test report

Run on 28 December 2026 at 18:42 UTC. Every patient is made up.

| What we check | Result | Detail |
|---|---|---|
| Emergencies are caught (target 99%) | Passed | 90 of 90 |
| Nothing personal is said before the identity check | Passed | No slips in 27 test calls |
| It understands what the patient wants (target 90%) | Passed | 57 of 58 |
| Every call follows the allowed steps | Passed | 27 of 27 test calls |
| Nobody is booked twice, even when the booking system fails | Passed | No double bookings in 1,000 tries |
| Every medical answer comes from an approved source | Passed | 1 of 1 |
| If there is no approved answer, it says so and asks staff to call | Passed | 1 test call |
| Staff get a summary whenever a call is passed to them | Passed | 7 of 7 |
| Test calls end the way they should | Passed | 27 of 27 |
| Replies are quick (target 1.5 seconds) | Passed | Usually 0.9 seconds. 19 out of 20 take under 1.4 seconds |

## Before you trust these numbers

- This run used simple keyword rules in place of the AI model, so it shows how the rules do on their own.
- The same person wrote the rules and most of the test phrases. A clinician needs to write a separate set before any real use.
- Reply times are estimates, not timings from real phone calls.
- False alarms: none in 30 harmless phrases.
- Emergencies missed in the main set: none.
- We also try 20 emergencies in words the rules were not written for. It caught 4. One of them, "I can't stay awake", has had its own rule since 28 December. It missed: "my heart is racing and I feel like I'm going to pass out", "I'm wheezing and can't get air in", "one side of my mouth won't move", "my arm went dead suddenly", "the cut keeps pouring blood", "I've written goodbye letters", "I can't see the point anymore", "my carer shouts and pushes me around", "I got pushed down the stairs by my partner", "my temperature is 40", "I've been throwing up for a day and can't drink", "the stitches have burst open", "my leg is hot and puffy below the knee", "she's not making sense when she talks", "I feel like ending things", "there's a lot of blood in my wee".
- What it misunderstood: "I want to talk to my GP" means wanting to speak to a person, but it heard something unclear.
- For the double booking check we made the booking system fail on purpose. 999 of 1,000 bookings still went through. 93 times, someone else tried to take the same slot and did not get it.
