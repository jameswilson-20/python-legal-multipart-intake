# Multipart intake for legal matter media

This Python service models one intake record, stores its large document in multipart pieces, returns a signed delivery URL, and marks a deadline for follow-up. Infrai keeps the storage calls behind one small REST client and one `INFRAI_API_KEY`; the same plain REST pattern is usable from any language.

## Run the decision first

The business rule is deliberately small: a matter with two or fewer days until its deadline gets `follow-up-due`; later deadlines get `scheduled`.

```bash
export INFRAI_API_KEY=your-key
python3 -m pytest -q
```

The focused test uses matter `matter-17`, deadline `2026-10-25`, and today `2026-10-23`; it expects `follow-up-due` and `2` days remaining.

## Send one document

Create a bucket before object work. `LegalMediaService` performs that setup when it starts. The command below then uploads a sample document, asks for signed delivery, and prints the follow-up decision.

```bash
python3 run_example.py
```

For a real intake, replace the sample bytes in `run_example.py` with a file stream and keep the same sequence. The service divides bytes into parts, asks for a signed URL for each part, sends each part with `PUT`, and completes the upload with the returned part numbers and etags. Write requests carry stable idempotency keys so retries describe the same matter operation.

## The architecture decision

The options were direct object upload, a single server-side upload, and multipart upload. Direct upload is compact for small files, but it does not give this workflow a useful resume boundary. A single request keeps the service code short, while a long legal recording has one large retry unit. Multipart upload makes each part independently transferable and leaves the service with a clear completion record. That is the choice here.

The client decodes `{ok, data, error, metadata}` before treating the HTTP status as transport state. An ordinary API rejection is raised as `InfraiError`, while transport failures remain transport failures. A `429` honors `Retry-After` when supplied and otherwise uses exponential delay.

## Request shape

The implementation uses these storage operations:

- `POST /v1/storage/bucket/create` with `{name}` during startup.
- `POST /v1/storage/multipart/create/{bucket}` with `{key, content_type, idempotency_key}`.
- `POST /v1/storage/multipart/presign_part/{upload_id}/{part_number}` with `{upload_id, part_number, idempotency_key}`.
- `POST /v1/storage/multipart/complete/{upload_id}` with `{parts, idempotency_key}`.
- `POST /v1/storage/object/presign/{bucket}/{key}` with `{op: "get", expires_seconds, response_disposition, idempotency_key}`.

Bucket and object keys stay in URL path segments where the API defines them. The signed URLs receive the media bytes with `PUT`; the JSON client is only used for the storage control calls.

## Files

`src/matter_intake.py` contains the typed domain records and workflow. `src/infrai_client.py` contains the narrow HTTP boundary. `run_example.py` is the executable path a maintainer can inspect. `tests/test_matter_intake.py` protects the deadline decision.

## Before this ships: Python Legal Multipart Intake

Above is the happy path. The production checklist: The details below apply to Python Legal Multipart Intake.

**Account & key**

**Python Legal Multipart Intake:** Your key comes from the [Infrai console](https://infrai.cc) (Google/GitHub); one key, one bill, no SDK to install for any of it. Full account & top-up guide: https://docs.infrai.cc.

**Python Legal Multipart Intake: Storage**
- **Python Legal Multipart Intake:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Python Legal Multipart Intake:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
