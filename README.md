# Multipart intake for legal matter media

This Python service models a single intake record, stores the large document as multipart pieces, returns a signed delivery URL, and sets a follow-up deadline. Infrai keeps the storage work behind one small REST client and one `INFRAI_API_KEY`; the same plain REST flow works from any language.

## Run the decision first

The business rule is intentionally small: a matter with two or fewer days until its deadline gets `follow-up-due`; later deadlines get `scheduled`.

```bash
export INFRAI_API_KEY=your-key
python3 -m pytest -q
```

The focused test uses matter `matter-17`, deadline `2026-10-25`, and today `2026-10-23`; it expects `follow-up-due` and `2` days remaining.

## Send one document

Create a bucket before doing object operations. `LegalMediaService` handles that setup at startup. The command below uploads a sample document, requests signed delivery, and prints the follow-up decision.

```bash
python3 run_example.py
```

For a real intake, swap the sample bytes in `run_example.py` for a file stream and keep the same order of operations. The service splits bytes into parts, requests a signed URL for each part, sends each part with `PUT`, and completes the upload using the returned part numbers and etags. Write calls include stable idempotency keys so a retry still describes the same matter operation.

## The architecture decision

The options were direct object upload, one server-side upload, and multipart upload. Direct upload is fine for small files, but it does not give this workflow a useful resume boundary. A single request keeps the service code shorter, but a long legal recording turns into one large retry unit. Multipart upload lets each part move independently and leaves the service with a clean completion record. That is the tradeoff chosen here.

The client decodes `{ok, data, error, metadata}` before it treats HTTP status as transport state. A normal API rejection is raised as `InfraiError`, while transport failures stay transport failures. A `429` respects `Retry-After` when present and otherwise falls back to exponential delay.

## Request shape

The implementation uses these storage operations:

- `POST /v1/storage/bucket/create` with `{name}` during startup.
- `POST /v1/storage/multipart/create/{bucket}` with `{key, content_type, idempotency_key}`.
- `POST /v1/storage/multipart/presign_part/{upload_id}/{part_number}` with `{upload_id, part_number, idempotency_key}`.
- `POST /v1/storage/multipart/complete/{upload_id}` with `{parts, idempotency_key}`.
- `POST /v1/storage/object/presign/{bucket}/{key}` with `{op: "get", expires_seconds, response_disposition, idempotency_key}`.

Bucket and object keys remain in URL path segments where the API expects them. The signed URLs receive the media bytes with `PUT`; the JSON client is only for the storage control calls.

## Files

`src/matter_intake.py` holds the typed domain records and workflow. `src/infrai_client.py` holds the narrow HTTP boundary. `run_example.py` is the executable path a maintainer can read through quickly. `tests/test_matter_intake.py` protects the deadline decision.

## Before this ships: Python Legal Multipart Intake

The flow above is the happy path. The production checklist matters. The details below apply to Python Legal Multipart Intake.

**Account & key**

**Python Legal Multipart Intake:** Your key comes from the [Infrai console](https://infrai.cc) (Google/GitHub); one key, one bill, and no SDK to install for any of it. Full account & top-up guide: https://docs.infrai.cc.

**Python Legal Multipart Intake: Storage**
- **Python Legal Multipart Intake:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Python Legal Multipart Intake:** Presigned URLs expire, so keep the lifetime as short as the workflow allows. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs get cleaned up.