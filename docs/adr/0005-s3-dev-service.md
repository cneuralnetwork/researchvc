# ADR 0005 — SeaweedFS as the S3-compatible service in the dev stack

Status: accepted (2026-12-04)

The spec suggests MinIO. In this environment neither `minio/minio` (Docker Hub) nor
`quay.io/minio/minio` could be pulled. SeaweedFS provides the S3 API, was pullable, and the S3
backend test (`tests/integration/test_s3_backend.py`, push + cold-cache clone) passes against
it. The server only uses standard S3 calls through boto3, so MinIO, AWS S3, R2, etc. work by
changing `RVC_S3_*`.
