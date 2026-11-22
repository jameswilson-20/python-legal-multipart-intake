"""Legal matter intake workflow: upload, deliver, then decide a follow-up."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

from .infrai_client import InfraiClient


@dataclass(frozen=True)
class MatterIntake:
    matter_id: str
    client_name: str
    document_key: str
    deadline: date


@dataclass(frozen=True)
class FollowUp:
    matter_id: str
    status: str
    days_remaining: int


class LegalMediaService:
    def __init__(self, client: InfraiClient, bucket: str = "legal-matter-media"):
        self.client = client
        self.bucket = bucket
        self.client.create_bucket(bucket)

    def upload_document(self, matter: MatterIntake, media: bytes, part_size: int = 5 * 1024 * 1024) -> Any:
        request_id = f"matter-{matter.matter_id}"
        upload = self.client.create_upload(self.bucket, matter.document_key, "application/pdf", request_id)
        upload_id = upload["upload_id"]
        parts: list[dict[str, Any]] = []
        for number, start in enumerate(range(0, len(media), part_size), start=1):
            signed = self.client.presign_part(upload_id, number, f"{request_id}-part-{number}")
            parts.append(self.client.upload_part(signed["url"], number, media[start : start + part_size]))
        return self.client.complete_upload(upload_id, parts, f"{request_id}-complete")

    def signed_delivery(self, matter: MatterIntake) -> Any:
        return self.client.presign_delivery(self.bucket, matter.document_key, f"deliver-{matter.matter_id}")

    @staticmethod
    def follow_up(matter: MatterIntake, today: date) -> FollowUp:
        days = (matter.deadline - today).days
        status = "follow-up-due" if days <= 2 else "scheduled"
        return FollowUp(matter.matter_id, status, days)
