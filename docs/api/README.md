---
kicker: "REFERENCE · REST API"
---

# REST API endpoints

Generated from the server's OpenAPI schema (`scripts/gen_docs.py`). Browse it interactively in the [API explorer](explorer.md); a running server serves the live schema at `/api/v1/openapi.json`.

| Method | Path | Summary | Tag |
|---|---|---|---|
| POST | `/api/v1/auth/login` | Login | auth |
| POST | `/api/v1/auth/logout` | Logout | auth |
| GET | `/api/v1/auth/me` | Me | auth |
| POST | `/api/v1/auth/register` | Register | auth |
| GET | `/api/v1/auth/tokens` | List Tokens | auth |
| POST | `/api/v1/auth/tokens` | Create Token | auth |
| DELETE | `/api/v1/auth/tokens/{token_id}` | Revoke Token | auth |
| GET | `/api/v1/blobs/{repo_id}/{oid}` | Signed Blob | objects |
| POST | `/api/v1/integrations/github/webhook/{cid}` | Github Webhook | integrations |
| POST | `/api/v1/invitations/accept` | Accept Invitation | organizations |
| GET | `/api/v1/organizations` | List Orgs | organizations |
| POST | `/api/v1/organizations` | Create Org | organizations |
| GET | `/api/v1/organizations/{org}/members` | Org Members | organizations |
| POST | `/api/v1/organizations/{org}/members` | Org Add Member | organizations |
| POST | `/api/v1/organizations/{org}/projects` | Create Project | projects |
| GET | `/api/v1/projects` | List Projects | projects |
| DELETE | `/api/v1/projects/{org}/{project}` | Delete Project | projects |
| GET | `/api/v1/projects/{org}/{project}` | Get Project | projects |
| PATCH | `/api/v1/projects/{org}/{project}` | Patch Project | projects |
| GET | `/api/v1/projects/{org}/{project}/activity` | Activity | projects |
| GET | `/api/v1/projects/{org}/{project}/ai/usage` | Ai Usage | usage |
| POST | `/api/v1/projects/{org}/{project}/assistant/ask` | Assistant Ask | assistant |
| POST | `/api/v1/projects/{org}/{project}/assistant/stream` | Assistant Stream | assistant |
| GET | `/api/v1/projects/{org}/{project}/audits` | Findings | audits |
| POST | `/api/v1/projects/{org}/{project}/audits/run` | Run Audit Job | audits |
| PATCH | `/api/v1/projects/{org}/{project}/audits/{finding_id}` | Set Finding | audits |
| GET | `/api/v1/projects/{org}/{project}/branch-protections` | List Protections | projects |
| POST | `/api/v1/projects/{org}/{project}/branch-protections` | Add Protection | projects |
| DELETE | `/api/v1/projects/{org}/{project}/branch-protections/{pid}` | Del Protection | projects |
| GET | `/api/v1/projects/{org}/{project}/branches` | Branches | branches |
| GET | `/api/v1/projects/{org}/{project}/claims` | Claims | claims |
| GET | `/api/v1/projects/{org}/{project}/code-links` | Code Links | integrations |
| GET | `/api/v1/projects/{org}/{project}/comments` | List Comments | collaboration |
| POST | `/api/v1/projects/{org}/{project}/comments` | Add Comment | collaboration |
| PATCH | `/api/v1/projects/{org}/{project}/comments/{comment_id}` | Edit Comment | collaboration |
| GET | `/api/v1/projects/{org}/{project}/commits` | List Commits | commits |
| GET | `/api/v1/projects/{org}/{project}/commits/{rev}` | Get Commit | commits |
| GET | `/api/v1/projects/{org}/{project}/compare` | Compare | commits |
| GET | `/api/v1/projects/{org}/{project}/datasets` | Datasets | datasets |
| GET | `/api/v1/projects/{org}/{project}/datasets/{entity_id}/diff` | Dataset Diff | datasets |
| GET | `/api/v1/projects/{org}/{project}/editor/annotations` | Editor Annotations | editor |
| GET | `/api/v1/projects/{org}/{project}/editor/diff` | Editor Semantic Diff | editor |
| POST | `/api/v1/projects/{org}/{project}/editor/snapshots` | Editor Snapshot | editor |
| GET | `/api/v1/projects/{org}/{project}/entities` | Entities | graph |
| GET | `/api/v1/projects/{org}/{project}/entities/{entity_id}` | Entity | graph |
| GET | `/api/v1/projects/{org}/{project}/entities/{entity_id}/blob` | Entity Blob | objects |
| GET | `/api/v1/projects/{org}/{project}/experiments` | Experiments | experiments |
| POST | `/api/v1/projects/{org}/{project}/experiments/compare` | Compare Runs | experiments |
| GET | `/api/v1/projects/{org}/{project}/experiments/{run_id}/metrics` | Run Metric Series | experiments |
| GET | `/api/v1/projects/{org}/{project}/file-diff` | File Diff | objects |
| GET | `/api/v1/projects/{org}/{project}/files` | File Content | objects |
| GET | `/api/v1/projects/{org}/{project}/graph` | Graph | graph |
| GET | `/api/v1/projects/{org}/{project}/graph/history` | Graph History | graph |
| GET | `/api/v1/projects/{org}/{project}/graph/impact` | Graph Impact | graph |
| GET | `/api/v1/projects/{org}/{project}/graph/neighborhood` | Neighborhood | graph |
| GET | `/api/v1/projects/{org}/{project}/graph/path` | Graph Path | graph |
| GET | `/api/v1/projects/{org}/{project}/graph/stale` | Graph Stale | graph |
| GET | `/api/v1/projects/{org}/{project}/integrations` | List Connections | integrations |
| POST | `/api/v1/projects/{org}/{project}/integrations` | Add Connection | integrations |
| DELETE | `/api/v1/projects/{org}/{project}/integrations/{cid}` | Delete Connection | integrations |
| GET | `/api/v1/projects/{org}/{project}/integrations/{cid}/events` | Connection Events | integrations |
| GET | `/api/v1/projects/{org}/{project}/jobs` | Jobs | jobs |
| GET | `/api/v1/projects/{org}/{project}/manuscripts` | Manuscripts | manuscripts |
| GET | `/api/v1/projects/{org}/{project}/manuscripts/{ms_id}` | Manuscript | manuscripts |
| GET | `/api/v1/projects/{org}/{project}/manuscripts/{ms_id}/diff` | Manuscript Diff | manuscripts |
| GET | `/api/v1/projects/{org}/{project}/manuscripts/{ms_id}/history` | Manuscript Hist | manuscripts |
| GET | `/api/v1/projects/{org}/{project}/members` | Project Members | projects |
| POST | `/api/v1/projects/{org}/{project}/members` | Project Add Member | projects |
| DELETE | `/api/v1/projects/{org}/{project}/members/{user_id}` | Project Remove Member | projects |
| POST | `/api/v1/projects/{org}/{project}/mutations/apply` | Apply | mutations |
| POST | `/api/v1/projects/{org}/{project}/mutations/preview` | Preview | mutations |
| GET | `/api/v1/projects/{org}/{project}/objects/{oid}/signed-url` | Signed Url | objects |
| GET | `/api/v1/projects/{org}/{project}/overview` | Overview | projects |
| GET | `/api/v1/projects/{org}/{project}/releases` | Releases | releases |
| GET | `/api/v1/projects/{org}/{project}/releases/{a}/compare/{b}` | Release Compare | releases |
| GET | `/api/v1/projects/{org}/{project}/releases/{name}` | Release | releases |
| GET | `/api/v1/projects/{org}/{project}/review-requests` | List Review Requests | reviews |
| POST | `/api/v1/projects/{org}/{project}/review-requests` | Create Review Request | reviews |
| PATCH | `/api/v1/projects/{org}/{project}/review-requests/{rid}` | Update Review Request | reviews |
| GET | `/api/v1/projects/{org}/{project}/search` | Search | search |
| GET | `/api/v1/projects/{org}/{project}/security-log` | Security Log | projects |
| GET | `/api/v1/projects/{org}/{project}/tags` | Tags | tags |
| GET | `/api/v1/projects/{org}/{project}/timeline` | Research Timeline | decisions |
| GET | `/api/v1/projects/{org}/{project}/tree` | Tree | objects |
| GET | `/api/v1/projects/{org}/{project}/usage` | Usage | usage |
| POST | `/api/v1/sync/{org}/{project}/closure` | Closure | sync |
| GET | `/api/v1/sync/{org}/{project}/info` | Info | sync |
| POST | `/api/v1/sync/{org}/{project}/objects/fetch` | Fetch Pack | sync |
| POST | `/api/v1/sync/{org}/{project}/objects/missing` | Missing | sync |
| POST | `/api/v1/sync/{org}/{project}/objects/pack` | Receive Pack | sync |
| GET | `/api/v1/sync/{org}/{project}/objects/{oid}` | Get Object | sync |
| GET | `/api/v1/sync/{org}/{project}/refs` | Get Refs | sync |
| POST | `/api/v1/sync/{org}/{project}/refs/update` | Update Refs | sync |
| POST | `/api/v1/sync/{org}/{project}/uploads` | Start Upload | sync |
| PUT | `/api/v1/sync/{org}/{project}/uploads/{upload_id}` | Upload Chunk | sync |
| POST | `/api/v1/sync/{org}/{project}/uploads/{upload_id}/complete` | Complete Upload | sync |
| GET | `/health` | Health | ops |
| GET | `/ready` | Ready | ops |
