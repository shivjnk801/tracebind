"""Loan rules for the synthetic library-lending example."""
# @trace implements REQ-001, REQ-002

from dataclasses import dataclass, field
from datetime import date, timedelta

MAX_ACTIVE_LOANS = 5
LOAN_PERIOD = timedelta(days=21)


@dataclass
class Member:
    member_id: str
    active_loans: list[str] = field(default_factory=list)


def can_borrow(member: Member) -> bool:
    """Return True when the member is below the active-loan limit."""
    return len(member.active_loans) < MAX_ACTIVE_LOANS


def due_date(checkout: date) -> date:
    """Return the due date for a loan checked out on ``checkout``."""
    return checkout + LOAN_PERIOD
