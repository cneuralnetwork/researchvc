# Contributing

1. `make setup`; run `make test lint typecheck` (and `cd apps/web && npm run lint typecheck test build`).
2. Keep the engine deterministic and offline; AI features need a deterministic fallback.
3. Any change to object schemas, canonical serialization or the sync protocol needs an ADR,
   a schema/format version bump, a migration path, and tests.
4. Add tests with every change: unit tests for engine logic, integration tests for API
   behaviour (including authorization), security tests for anything that parses untrusted input.
5. Do not document behaviour that is not implemented; update `PROGRESS.md` and the docs in the
   same change.
6. Never commit secrets; demo data must be synthetic and labelled as such.
