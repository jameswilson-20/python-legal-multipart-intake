from datetime import date

from src.matter_intake import LegalMediaService, MatterIntake


def test_deadline_with_two_days_remaining_needs_follow_up():
    matter = MatterIntake("matter-17", "Northwind Legal", "matter-17/intake.pdf", date(2026, 10, 25))

    decision = LegalMediaService.follow_up(matter, date(2026, 10, 23))

    assert decision.status == "follow-up-due"
    assert decision.days_remaining == 2
