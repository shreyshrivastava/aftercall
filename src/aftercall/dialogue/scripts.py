"""Everything AfterCall says outside the safety scripts and the approved answers."""

CALLBACK_NUMBER = "0113 496 0000"  # Ofcom drama range: not a real number

# CLINICAL_APPROVAL_PENDING: every patient-facing script below needs clinical and IG sign-off.
# Says only "your recent appointment" before identity is confirmed: nothing about why.
GREETING = ("Hi, I'm an automated AI assistant, just giving you a quick follow-up call after your recent "
            "appointment. Before we start, could you tell me your name and your date of birth or case number?")
CONSENT_ASK = ("Lovely, thanks. Just so you know, this call is recorded for your care record. You can ask for "
               "a real person at any point, or tell me to stop calling. Is it OK to carry on?")
CHECK_IN_QUESTION = "How have you been getting on since then?"  # CLINICAL_APPROVAL_PENDING
# Anyone in the household may hear a voicemail: no name, no reason, nothing medical.
VOICEMAIL = (f"Hi, sorry we missed you. When you get a moment, please give us a call back on {CALLBACK_NUMBER}. "
             "Thanks, bye for now.")
VERIFY_FAILED = ("I'm sorry, I couldn't match those details, so I can't go any further on this call. "
                 f"Someone from the team will ring you back on your registered number, or you can call us "
                 f"on {CALLBACK_NUMBER}. Take care.")
OPT_OUT_ACK = "No problem at all, I won't call you about this again. If you need us, just ring the practice. Take care."
HUMAN_ACK = "Of course. I'll get someone from the team to speak with you."
NO_REPLY = "I can't hear anything, so I'll end the call here. Someone from the team will be in touch. Bye for now."
SYSTEM_FAULT = ("I'm sorry, something's gone wrong on my side. If this is an emergency, please call 999 now. For "
                "urgent advice, call NHS 111. Someone from the team will call you back.")
ANYTHING_ELSE = "Is there anything else, such as your appointment time?"
GOODBYE = "Thanks for your time today. Take care, bye for now."
TELL_ME_MORE = "Could you tell me a little more about how you've been?"
CLARIFY = "Sorry, I didn't quite catch that. Could you say it another way?"
