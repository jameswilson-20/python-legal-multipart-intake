"""Small Infrai REST client for the storage calls used by this example."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from typing import Any


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail
        self.status = status


class InfraiClient:
    def __init__(self, api_key: str | None = None, base_url: str = "https://api.infrai.cc"):
        self.api_key = api_key or os.environ["INFRAI_API_KEY"]
        self.base_url = base_url.rstrip("/")

    def call(self, method: str, path: str, body: dict[str, Any] | None = None) -> Any:
        payload = None if body is None else json.dumps(body).encode()
        for attempt in range(4):
            request = urllib.request.Request(
                self.base_url + path,
                data=payload,
                method=method,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
            )
            try:
                with urllib.request.urlopen(request, timeout=30) as response:
                    status = response.status
                    raw = response.read()
            except urllib.error.HTTPError as error:
                status = error.code
                raw = error.read()
                if status == 429 and attempt < 3:
                    retry_after = error.headers.get("Retry-After")
                    delay = float(retry_after) if retry_after else 2**attempt
                    time.sleep(delay)
                    continue
                if status >= 500:
                    raise RuntimeError(f"Infrai transport error: HTTP {status}") from error
            except urllib.error.URLError as error:
                raise RuntimeError(f"Infrai transport error: {error.reason}") from error

            envelope = json.loads(raw.decode())
            if not envelope.get("ok"):
                detail = envelope.get("error", {})
                raise InfraiError(detail.get("code", "REQUEST_REJECTED"), detail, status)
            return envelope.get("data")
        raise RuntimeError("Infrai request retry budget exhausted")

    def create_bucket(self, name: str) -> Any:
        return self.call("POST", "/v1/storage/bucket/create", {"name": name})

    def create_upload(self, bucket: str, key: str, content_type: str, request_id: str) -> Any:
        return self.call("POST", f"/v1/storage/multipart/create/{bucket}", {
            "key": key,
            "content_type": content_type,
            "idempotency_key": request_id,
        })

    def presign_part(self, upload_id: str, part_number: int, request_id: str) -> Any:
        return self.call("POST", f"/v1/storage/multipart/presign_part/{upload_id}/{part_number}", {
            "upload_id": upload_id,
            "part_number": part_number,
            "idempotency_key": request_id,
        })

    def upload_part(self, upload_url: str, part_number: int, content: bytes) -> dict[str, Any]:
        request = urllib.request.Request(upload_url, data=content, method="PUT")
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return {"part_number": part_number, "etag": response.headers["ETag"]}
        except urllib.error.HTTPError as error:
            raise RuntimeError(f"signed part upload failed: HTTP {error.code}") from error

    def complete_upload(self, upload_id: str, parts: list[dict[str, Any]], request_id: str) -> Any:
        return self.call("POST", f"/v1/storage/multipart/complete/{upload_id}", {
            "parts": parts,
            "idempotency_key": request_id,
        })

    def presign_delivery(self, bucket: str, key: str, request_id: str) -> Any:
        return self.call("POST", f"/v1/storage/object/presign/{bucket}/{key}", {
            "op": "get",
            "expires_seconds": 900,
            "response_disposition": "attachment",
            "idempotency_key": request_id,
        })
