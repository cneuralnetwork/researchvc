# ADR 0002 — Per-repository object namespaces on the server

Status: accepted (2026-12-04)

A global content-addressed store would deduplicate identical files across tenants, but the
sync protocol must answer "which of these objects do you lack?". With global storage, any user
could learn whether *another* tenant holds a given dataset or manuscript by hashing it and
asking. We therefore namespace storage per repository (`repos/<repo_id>/objects/…`) and accept
the lost cross-tenant deduplication. Within a repository, deduplication is complete.
