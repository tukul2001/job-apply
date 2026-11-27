"""The 13 application-tracking statuses.

Order defines kanban column order. Terminal states: HIRED, REJECTED, WITHDRAWN.
"""

STATUSES = [
    "INTERESTED",
    "APPLIED",
    "SCREENING_CALL",
    "TECHNICAL_INTERVIEW",
    "BEHAVIORAL_INTERVIEW",
    "ON_SITE_INTERVIEW",
    "OFFER_RECEIVED",
    "NEGOTIATION",
    "HIRED",
    "REJECTED",
    "WITHDRAWN",
    "ON_HOLD",
    "FOLLOW_UP",
]

TERMINAL = {"HIRED", "REJECTED", "WITHDRAWN"}

VALID = set(STATUSES)


def is_valid(status: str) -> bool:
    return status in VALID
