"""Runnable command for one matter intake and deadline decision."""

from datetime import date, timedelta

from src.matter_intake import LegalMediaService, MatterIntake
from src.infrai_client import InfraiClient


def main() -> None:
    matter = MatterIntake(
        matter_id="matter-17",
        client_name="Northwind Legal",
        document_key="matter-17/intake.pdf",
        deadline=date.today() + timedelta(days=2),
    )
    service = LegalMediaService(InfraiClient())
    result = service.upload_document(matter, b"sample legal media\n")
    delivery = service.signed_delivery(matter)
    follow_up = service.follow_up(matter, date.today())
    print({"upload": result, "delivery": delivery, "follow_up": follow_up.__dict__})


if __name__ == "__main__":
    main()
