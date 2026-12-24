"""Tests for the loan rules."""
# @trace verifies REQ-001

from loans import Member, can_borrow


def test_member_with_four_loans_can_borrow():
    member = Member("M-1", active_loans=["I-1", "I-2", "I-3", "I-4"])
    assert can_borrow(member)


def test_member_with_five_loans_is_refused():
    member = Member("M-2", active_loans=["I-1", "I-2", "I-3", "I-4", "I-5"])
    assert not can_borrow(member)
