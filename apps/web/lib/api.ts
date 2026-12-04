/**
 * Typed client for the ResearchVC HTTP API (`/api/v1`).
 *
 * All requests go to the same origin; Next.js rewrites proxy them to the API so the
 * httpOnly session cookie is first-party. The session token is never read or stored
 * by this code. Unsafe methods send the double-submit CSRF header read from the
 * (deliberately non-httpOnly) `rvc_csrf` cookie.
 */

export const API_PREFIX = "/api/v1";
export const CSRF_COOKIE = "rvc_csrf";
export const CSRF_HEADER = "X-RVC-CSRF";

// ---------------------------------------------------------------------------- errors

export interface ApiErrorBody {
  error: string;
  message: string;
  request_id?: string | null;
  details?: Record<string, unknown>;
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId: string | null;
  readonly details: Record<string, unknown> | undefined;

  constructor(status: number, body: Partial<ApiErrorBody>) {
    super(body.message || body.error || `Request failed (${status})`);
    this.name = "ApiError";
    this.status = status;
    this.code = body.error ?? "http_error";
    this.requestId = body.request_id ?? null;
    this.details = body.details;
  }
}

export function isApiError(e: unknown): e is ApiError {
  return e instanceof ApiError;
}

// ---------------------------------------------------------------------------- fetch wrapper

export function readCookie(name: string, source?: string): string | null {
  const jar = source ?? (typeof document !== "undefined" ? document.cookie : "");
  for (const part of jar.split(";")) {
    const [k, ...v] = part.trim().split("=");
    if (k === name) return decodeURIComponent(v.join("="));
  }
  return null;
}

type Query = Record<string, string | number | boolean | null | undefined | string[]>;

export function buildQuery(q?: Query): string {
  if (!q) return "";
  const sp = new URLSearchParams();
  for (const [k, v] of Object.entries(q)) {
    if (v === undefined || v === null || v === "") continue;
    if (Array.isArray(v)) v.forEach((x) => sp.append(k, x));
    else sp.append(k, String(v));
  }
  const s = sp.toString();
  return s ? `?${s}` : "";
}

let unauthorizedHandler: (() => void) | null = null;
/** Registered by the app shell: called on any 401 so the UI can send the user to /login. */
export function onUnauthorized(fn: (() => void) | null) {
  unauthorizedHandler = fn;
}

export interface RequestOptions {
  method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
  query?: Query;
  body?: unknown;
  signal?: AbortSignal;
  headers?: Record<string, string>;
  /** Do not trigger the global 401 redirect (used by login/me probes). */
  allow401?: boolean;
}

/** Raw request that returns the Response (used for streaming). Adds CSRF + JSON headers. */
export async function rawRequest(path: string, opts: RequestOptions = {}): Promise<Response> {
  const method = opts.method ?? "GET";
  const headers: Record<string, string> = { Accept: "application/json", ...opts.headers };
  if (opts.body !== undefined) headers["Content-Type"] = "application/json";
  if (method !== "GET") {
    const csrf = readCookie(CSRF_COOKIE);
    if (csrf) headers[CSRF_HEADER] = csrf;
  }
  const res = await fetch(`${API_PREFIX}${path}${buildQuery(opts.query)}`, {
    method,
    headers,
    body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
    credentials: "same-origin",
    signal: opts.signal,
    cache: "no-store",
  });
  if (!res.ok) {
    let body: Partial<ApiErrorBody> = {};
    try {
      body = (await res.json()) as ApiErrorBody;
    } catch {
      body = { error: "http_error", message: `${res.status} ${res.statusText}` };
    }
    const err = new ApiError(res.status, body);
    if (res.status === 401 && !opts.allow401) unauthorizedHandler?.();
    throw err;
  }
  return res;
}

export async function request<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  const res = await rawRequest(path, opts);
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

// ---------------------------------------------------------------------------- shared types

export type Role = "owner" | "admin" | "researcher" | "reviewer" | "viewer";
export const ROLES: Role[] = ["owner", "admin", "researcher", "reviewer", "viewer"];
export const ROLE_RANK: Record<Role, number> = { viewer: 0, reviewer: 1, researcher: 2, admin: 3, owner: 4 };

export interface User {
  id: string;
  email: string;
  name: string;
  created_at: string;
}

export interface Me {
  user: User;
  via: string;
  scopes: string[];
  organizations: { slug: string; name: string; role: Role }[];
}

export interface AiSettings {
  enabled?: boolean;
  allow_external?: boolean;
  provider?: string;
  models?: Record<string, string>;
  base_url?: string | null;
  has_api_key?: boolean;
  api_key_encrypted?: null;
  [k: string]: unknown;
}

export interface Project {
  id: string;
  org: string;
  slug: string;
  name: string;
  description: string;
  visibility: "private" | "org";
  default_branch: string;
  settings: { ai?: AiSettings; [k: string]: unknown };
  created_at: string;
  role: Role | null;
  version: number;
  sync_url: string;
  storage_bytes: number | null;
  commits?: number;
  refs?: Record<string, string>;
  head_ref?: string;
}

export interface Organization {
  id: string;
  slug: string;
  name: string;
  role: Role;
  plan?: string;
}

export interface Author {
  name: string;
  email?: string;
}

export interface FilesChangedCount {
  added: number;
  modified: number;
  removed: number;
  renamed: number;
}

export interface CodeRef {
  commit?: string;
  dirty?: boolean;
  repository?: string;
  remote?: string | null;
}

export interface CommitSummary {
  oid: string;
  message: string;
  subject: string;
  author: Author;
  created_at: string;
  n_experiments: number;
  n_artifacts: number;
  files_changed: FilesChangedCount | Record<string, never>;
  research_changes: string[];
  code_refs: CodeRef[];
  parents: string[] | null;
  refs?: string[];
  indexing?: boolean;
}

export interface Page<T> {
  items: T[];
  next_cursor: string | null;
}

export interface ManifestDiff {
  added: string[];
  removed: string[];
  modified: string[];
  mode_changed: string[];
  renamed: (string[] | { from: string; to: string })[];
}

export interface CommitDetail {
  oid: string;
  parents: string[];
  manifest: string;
  graph_snapshot: string;
  author: Author;
  created_at: string;
  message: string;
  code_refs: CodeRef[];
  artifact_versions: string[];
  experiment_refs: string[];
  files: ManifestDiff;
  research: {
    added: string[];
    removed: string[];
    modified: string[];
    edges_added: string[];
    edges_removed: string[];
  };
}

export interface Branch {
  name: string;
  commit: string;
  subject: string;
  updated: string;
  author: string;
  ahead: number | null;
  behind: number | null;
  default: boolean;
}

export interface Overview {
  branch: string;
  head: string | null;
  branches: number;
  empty: boolean;
  counts: Record<string, number>;
  recent_commits: CommitSummary[];
  recent_runs: { id: string; name: string | null; status: string | null; started_at: string | null; metrics: Record<string, number | null> }[];
  hypotheses: { id: string; title: string; status: string | null }[];
  findings: Record<string, number>;
  decisions: { id: string; title: string; status: string | null; at: string }[];
  manuscripts?: { id: string; title: string; root: string | null }[];
  releases?: { name: string; kind: string; commit: string; created_at: string }[];
}

export interface ActivityItem {
  id: number;
  at: string;
  kind: string;
  summary: string;
  actor: string | null;
  details: Record<string, unknown> | null;
}

// ---------------------------------------------------------------------------- graph / entities

export interface GraphNode {
  id: string;
  type: string;
  title: string;
  status: string | null;
  version: number;
}

export interface GraphEdge {
  key: string;
  id: string;
  type: string;
  source: string;
  target: string;
  source_version: string | null;
  target_version: string | null;
  origin: string;
  review_status: "accepted" | "proposed" | "rejected" | string;
  confidence: number | null;
  model: string | null;
  prompt_version: string | null;
  created_by: string | null;
  created_at: string;
  evidence: Record<string, unknown>[];
  note: string | null;
}

export interface GraphResponse {
  nodes: GraphNode[];
  edges: GraphEdge[];
  total_nodes: number;
  truncated: boolean;
}

export interface NeighborhoodResponse {
  center: string;
  nodes: GraphNode[];
  edges: GraphEdge[];
  via: "sql" | "memory";
}

export interface EntitySummary {
  id: string;
  type: string;
  version_id: string;
  version: number;
  title: string;
  status: string | null;
  created_at: string;
  author: string | null;
  data: Record<string, unknown>;
}

export interface EntityHistoryItem {
  version_id: string;
  version: number;
  created_at: string;
  author: string | null;
  status: string | null;
  title: string;
}

export interface Comment {
  id: string;
  subject: string;
  body: string;
  author: string | null;
  author_id: string;
  created_at: string;
  parent_id: string | null;
  resolved: boolean;
}

export interface EvidenceLink {
  edge: GraphEdge;
  evidence: EntitySummary | null;
  is_current_version: boolean;
  upstream: { id: string; type: string; title: string; via: string; depth: number }[];
}

export interface ReproducibilityReport {
  run: string;
  name: string | null;
  status: string | null;
  original_command: string[] | null;
  cwd: string | null;
  code: { git_commit: string | null; git_dirty: boolean | null; uncommitted_diff_recorded: boolean; remote: string | null };
  data: {
    dataset: string;
    name: string;
    used_version: string | null;
    current_version: string | null;
    is_current: boolean;
    bytes_available: boolean;
    external: boolean;
    immutable: boolean;
  }[];
  dependencies: { python: string | null; packages_recorded: number; lockfiles: { path: string; sha256: string; size: number }[] };
  environment: Record<string, unknown>;
  seeds: Record<string, unknown> | null;
  missing_artifacts: string[];
  known_nondeterminism: string[];
  limitations: string[];
  metrics: Record<string, number>;
  reproducible_in_principle: boolean;
  blockers: string[];
  exact_reproducibility: string;
}

export interface EntityDetail extends EntitySummary {
  history: EntityHistoryItem[];
  out_edges: GraphEdge[];
  in_edges: GraphEdge[];
  evidence_chain?: EvidenceLink[];
  reproducibility?: ReproducibilityReport;
  claims?: string[];
  comments: Comment[];
}

// ---------------------------------------------------------------------------- experiments / datasets

export interface ExperimentRow {
  id: string;
  version_id: string;
  name: string | null;
  status: string | null;
  group: string | null;
  started_at: string | null;
  ended_at: string | null;
  metrics: Record<string, number | null>;
  config: Record<string, unknown> | null;
  seeds: Record<string, unknown> | null;
  git: string | null;
  wall_seconds: number | null;
  datasets: { id: string; version: string | null; current: boolean }[];
  hypotheses: string[];
  limitations: string[];
}

export interface GroupStat {
  n: number;
  mean: number;
  std: number | null;
  min: number;
  max: number;
}

export interface RunCompare {
  runs: string[];
  config: Record<string, Record<string, unknown>>;
  config_differs: string[];
  metrics: Record<string, Record<string, number | null>>;
  group_stats: Record<string, Record<string, GroupStat>>;
  environment: Record<string, { python: string | null; git: string | null; seeds: unknown; gpu: (string | null)[]; resources: Record<string, unknown> | null }>;
  datasets: Record<string, { id: string; version: string | null }[]>;
  note: string;
}

export interface MetricPoint {
  step: number | null;
  value: number | null;
  ts: string | null;
}

export interface MetricSeries {
  run: string;
  series: Record<string, MetricPoint[]>;
}

export interface DatasetRow {
  id: string;
  name: string | null;
  version_label: string | null;
  records: number | null;
  splits: Record<string, number> | null;
  kind: string | null;
  schema: Record<string, string[]> | null;
  license: string | null;
  source: string | null;
  versions: number;
  used_by: number;
  used_by_previous_version: number;
}

export interface OldNew<T = number> {
  old: T | null;
  new: T | null;
  delta?: number;
}

export interface DatasetDiffBody {
  dataset?: string;
  from?: string;
  to?: string;
  records?: OldNew;
  schema?: { added_fields: string[]; removed_fields: string[]; type_changes: Record<string, unknown> };
  splits?: Record<string, OldNew>;
  label_distribution?: Record<string, OldNew>;
  missing?: Record<string, unknown>;
  duplicates?: OldNew;
  files?: { added: string[]; removed: string[]; modified: string[] };
  by_key?: {
    key: string;
    added: number;
    removed: number;
    modified: number;
    split_changed: number;
    sample_added?: string[];
    sample_removed?: string[];
    sample_modified?: string[];
  };
  [k: string]: unknown;
}

export interface DatasetDiff {
  versions: { version_id: string; label: string | null; records: number | null; created_at: string }[];
  diff: DatasetDiffBody;
}

// ---------------------------------------------------------------------------- claims / timeline

export interface ClaimValue {
  metric?: string;
  quoted?: number;
  run?: string;
  scale?: number;
  decimals?: number;
}

export interface ClaimRow {
  id: string;
  text: string | null;
  category: string | null;
  status: string | null;
  source: { path?: string; line?: number; section?: string } | null;
  evidence_status: "supported" | "contradicted" | "none";
  evidence_count: number;
  proposed_evidence: number;
  origin: string | null;
  values: ClaimValue[] | null;
  stale_evidence: boolean;
  findings: string[];
}

export interface TimelineItem {
  at: string;
  entity: string;
  type: string;
  version: number;
  title: string;
  status: string | null;
  author: string | null;
}

// ---------------------------------------------------------------------------- manuscripts

export interface ManuscriptRow {
  id: string;
  title: string;
  root: string | null;
  format: string | null;
  venue: string | null;
}

export interface ManuscriptClaimMarker {
  id: string;
  text: string | null;
  category: string | null;
  evidence: number;
  line: number;
  path: string;
}

export interface FindingEvidence {
  kind?: string;
  ref?: string;
  path?: string;
  line?: number;
  value?: unknown;
  metric?: string;
  [k: string]: unknown;
}

export interface ManuscriptFinding {
  id: string;
  code: string;
  severity: Severity;
  title: string;
  explanation: string;
  evidence: FindingEvidence[];
  entities: string[];
}

export interface Manuscript {
  id: string;
  title: string;
  root: string;
  commit: string;
  files: string[];
  abstract: string | null;
  sections: { number: string; title: string; level: number; file: string; line: number; end_line: number | null; label: string | null; sentences: number }[];
  floats: { kind: string; label: string | null; caption: string | null; file: string; line: number; rows: string[][]; graphics: string[] }[];
  citations: { keys: string[]; cmd: string; file: string; line: number; section: string | null }[];
  refs: { label: string; cmd: string; file: string; line: number; section: string | null }[];
  labels: Record<string, { kind: string; file: string; line: number; section: string | null }>;
  warnings: string[];
  bibliography: string[];
  claims: Record<string, ManuscriptClaimMarker[]>;
  findings: ManuscriptFinding[];
}

export interface ManuscriptVersion {
  commit: string;
  parent_with_change: string | null;
  message: string;
  created_at: string;
  author: string | null;
  sections: number;
  files: number;
}

export interface SentenceChange {
  section: string | null;
  op: "added" | "removed" | "modified" | string;
  old: string | null;
  new: string | null;
  file?: string;
  line?: number;
  similarity?: number;
}

export interface CellChange {
  row: string;
  col: string;
  old: number | string | null;
  new: number | string | null;
  delta?: number | null;
}

export interface ManuscriptDiff {
  manuscript?: string;
  root?: string;
  change?: string;
  title?: { old: string; new: string } | null;
  abstract_changed?: boolean;
  sections: { added: SectionRef[]; removed: SectionRef[]; modified: (SectionRef & { changes: number })[]; renamed: unknown[] };
  sentences: SentenceChange[];
  citations: { added: string[]; removed: string[] };
  floats: {
    added: unknown[];
    removed: unknown[];
    modified: { kind: string; label: string | null; caption_changed?: boolean; cell_changes?: CellChange[]; graphics_changed?: boolean }[];
  };
  numeric_changes: (Record<string, unknown> & { old?: unknown; new?: unknown })[];
  [k: string]: unknown;
}

export interface SectionRef {
  title: string;
  number: string | null;
}

export interface FileContent {
  path: string;
  text?: string;
  size?: number;
  blob?: string;
  binary?: boolean;
  external?: boolean;
  uri?: string;
  download_url?: string;
  content_type?: string | null;
}

export interface FileDiff {
  path: string;
  old: string;
  new: string;
  patch: string;
}

// ---------------------------------------------------------------------------- semantic compare

export interface MetricComparison {
  group: string;
  metric: string;
  old_mean: number | null;
  new_mean: number | null;
  delta: number | null;
  old_n: number;
  new_n: number;
  old_std: number | null;
  new_std: number | null;
  within_observed_variance: boolean | null;
  note?: string;
}

export interface KeyChange {
  key: string;
  change: "added" | "removed" | "modified" | string;
  old?: unknown;
  new?: unknown;
  delta?: number;
}

export interface RunBrief {
  id: string;
  name: string | null;
  status: string | null;
  metrics: Record<string, number | null>;
}

export interface SemanticDiff {
  from: string;
  to: string;
  files: ManifestDiff;
  configs: { path: string; changes: KeyChange[] }[];
  datasets: (DatasetDiffBody & { change: string; dataset: string })[];
  runs: { added: RunBrief[]; removed: RunBrief[]; failed_added: string[] };
  metric_comparisons: MetricComparison[];
  claims: { claim: string; change: string; old?: string | null; new?: string | null; field_changes?: KeyChange[] }[];
  hypotheses: { id: string; change: string; title: string; old?: string | null; new?: string | null }[];
  decisions: { id: string; change: string; title: string; status?: string | null }[];
  reviews: { id: string; change: string; title: string; status?: string | null }[];
  edges: { added: string[]; removed: string[]; [k: string]: string[] };
  manuscripts: (ManuscriptDiff & { manuscript: string })[];
  observations: string[];
  merge_base?: string | null;
}

// ---------------------------------------------------------------------------- releases

export interface ReleaseRow {
  name: string;
  kind: string;
  commit: string;
  id: string;
  created_at: string;
  message: string;
  runs: number;
  datasets: number;
  manuscripts: number;
  author: string | null;
}

export interface ReleaseEntityRef {
  entity: string;
  title?: string;
  version?: string;
}

export interface ReleaseDetail {
  id: string;
  name: string;
  kind: string;
  commit: string;
  created_at: string;
  message: string;
  author: Author;
  code_refs: CodeRef[];
  datasets: ReleaseEntityRef[];
  figures: ReleaseEntityRef[];
  tables: ReleaseEntityRef[];
  runs: ReleaseEntityRef[];
  manuscripts: (ReleaseEntityRef & { files?: Record<string, string>; root?: string })[];
  graph_snapshot: string;
  reproducibility?: unknown;
  [k: string]: unknown;
}

export interface ReleaseCompare {
  from: ReleaseDetail;
  to: ReleaseDetail;
  semantic: SemanticDiff;
  reviews: { id: string; reviewer: string | null; text: string | null; status: string | null; section: string | null; responses: (string | null)[] }[];
}

// ---------------------------------------------------------------------------- audit

export type Severity = "error" | "warning" | "info";
export type Tier = "deterministic" | "heuristic" | "ai";
export type FindingStatus = "open" | "acknowledged" | "resolved" | "dismissed";

export interface Finding {
  id: string;
  code: string;
  severity: Severity;
  tier: Tier | string;
  title: string;
  explanation: string;
  evidence: FindingEvidence[];
  entities: string[];
  suggestion: string;
  model: string | null;
  status: FindingStatus;
  status_note: string;
  commit: string;
  first_seen: string;
  last_seen: string;
  active: boolean;
}

export interface AuditsResponse {
  findings: Finding[];
  last_run: { status: string; at: string; error: string | null } | null;
  disclaimer: string;
}

// ---------------------------------------------------------------------------- search / assistant

export type SearchItem =
  | { kind: "entity"; id: string; type: string; title: string; status: string | null; version: number }
  | { kind: "commit"; id: string; title: string; at: string };

export interface AssistantSource {
  sid: string;
  id: string;
  kind: string;
  title: string;
  snippet: string;
  ref: { entity?: string; version?: string; via?: string; commit?: string; path?: string; line?: number; manuscript?: string; created_at?: string };
}

export interface AssistantDone {
  question: string;
  state: string;
  structured_facts?: string[];
  mode: "ai" | "retrieval" | string;
  model?: string;
  confidence?: string | null;
  label?: string;
  cited?: string[];
}

// ---------------------------------------------------------------------------- mutations

export type MutationOp =
  | { op: "set_edge_review"; key: string; status: "accepted" | "rejected" | "proposed" }
  | { op: "update_entity"; entity: string; fields: Record<string, unknown> }
  | { op: "add_entity"; type: string; data: Record<string, unknown> }
  | { op: "add_edge"; edge_type: string; source: string; target: string };

export interface MutationBody {
  branch?: string;
  ops: MutationOp[];
  message: string;
  expected_head?: string;
}

export interface MutationPreview {
  branch: string;
  expected_head: string;
  changes: Record<string, unknown>[];
  message: string;
  note: string;
}

export interface MutationApplied {
  commit: string;
  branch: string;
  changes: Record<string, unknown>[];
}

// ---------------------------------------------------------------------------- collaboration / admin

export interface ReviewRequest {
  id: string;
  title: string;
  source_ref: string;
  target_ref: string;
  status: string;
  created_at: string;
}

export interface Integration {
  id: string;
  kind: string;
  config: Record<string, unknown>;
  status: string;
  has_secret: boolean;
  last_sync_at: string | null;
  last_error: string | null;
  created_at: string;
  webhook_url?: string;
  webhook_secret?: string;
  note?: string;
}

export interface IntegrationEvent {
  id: string;
  type: string;
  at: string;
  payload: Record<string, unknown>;
}

export interface CodeLink {
  research_commit: string;
  git_commit: string | null;
  dirty: boolean | null;
  remote: string | null;
  subject: string;
}

export interface Member extends User {
  role: Role;
}

export interface BranchProtection {
  id: string;
  pattern: string;
  allow_force_push: boolean;
  allow_delete: boolean;
  min_role: Role;
}

export interface ApiToken {
  id: string;
  name: string;
  prefix: string;
  scopes: string[];
  project_id: string | null;
  created_at: string;
  expires_at: string | null;
  last_used_at: string | null;
  revoked: boolean;
}

export interface Usage {
  storage_bytes: number | null;
  objects: number | null;
  totals: Record<string, number>;
  billing: string;
}

export interface AiUsage {
  config: AiSettings & Record<string, unknown>;
  available: boolean;
  usage: { by_task: Record<string, unknown>[]; [k: string]: unknown };
}

export interface SecurityLogItem {
  at: string;
  actor: string | null;
  action: string;
  target: string | null;
  ip: string | null;
  details: Record<string, unknown> | null;
}

export interface Job {
  id: string;
  kind: string;
  status: string;
  attempts: number;
  created_at: string;
  finished_at: string | null;
  error: string;
  result: Record<string, unknown> | null;
}

// ---------------------------------------------------------------------------- endpoint functions

const enc = encodeURIComponent;

export const auth = {
  login: (email: string, password: string) =>
    request<{ user: User; token: string }>("/auth/login", { method: "POST", body: { email, password }, allow401: true }),
  register: (email: string, name: string, password: string) =>
    request<{ user: User; token: string; organization: string }>("/auth/register", {
      method: "POST",
      body: { email, name, password },
      allow401: true,
    }),
  logout: () => request<{ ok: boolean }>("/auth/logout", { method: "POST", allow401: true }),
  me: () => request<Me>("/auth/me", { allow401: true }),
  tokens: () => request<ApiToken[]>("/auth/tokens"),
  createToken: (body: { name: string; scopes: string[]; project_id?: string | null; expires_days?: number | null }) =>
    request<{ id: string; token: string; prefix: string; scopes: string[]; note: string }>("/auth/tokens", { method: "POST", body }),
  revokeToken: (id: string) => request<{ revoked: string }>(`/auth/tokens/${enc(id)}`, { method: "DELETE" }),
};

export const orgs = {
  list: () => request<Organization[]>("/organizations"),
  createProject: (
    org: string,
    body: { slug: string; name: string; description?: string; visibility?: string; default_branch?: string },
    idempotencyKey?: string,
  ) =>
    request<Project>(`/organizations/${enc(org)}/projects`, {
      method: "POST",
      body,
      headers: idempotencyKey ? { "Idempotency-Key": idempotencyKey } : undefined,
    }),
};

export const projects = {
  list: () => request<Project[]>("/projects"),
};

/** Builds the per-project API. `org`/`project` are URL slugs. */
export function projectApi(org: string, project: string) {
  const base = `/projects/${enc(org)}/${enc(project)}`;
  const g = <T>(p: string, query?: Query, signal?: AbortSignal) => request<T>(`${base}${p}`, { query, signal });
  return {
    base,
    get: () => g<Project>(""),
    patch: (body: { version: number; name?: string; description?: string; visibility?: string; default_branch?: string; settings?: Record<string, unknown> }) =>
      request<Project>(base, { method: "PATCH", body }),
    remove: (confirm: string) => request<{ deleted: string }>(base, { method: "DELETE", query: { confirm } }),
    overview: () => g<Overview>("/overview"),
    activity: (limit = 30, before?: number) => g<{ items: ActivityItem[]; next_cursor: number | null }>("/activity", { limit, before }),
    branches: () => g<Branch[]>("/branches"),
    tags: () => g<{ name: string; target: string }[]>("/tags"),
    commits: (rev?: string, cursor?: string | null, limit = 50) => g<Page<CommitSummary>>("/commits", { rev, cursor, limit }),
    commit: (rev: string) => g<CommitDetail>(`/commits/${enc(rev)}`),
    compare: (a: string, b: string) => g<SemanticDiff>("/compare", { a, b }),
    graph: (q: { rev?: string; limit?: number; types?: string[]; edge_types?: string[]; include_proposed?: boolean }) =>
      g<GraphResponse>("/graph", q),
    neighborhood: (entity: string, depth: number, direction: "both" | "dependencies" | "dependents", rev?: string) =>
      g<NeighborhoodResponse>("/graph/neighborhood", { entity, depth, direction, rev }),
    graphPath: (src: string, dst: string, rev?: string) => g<{ paths: string[][] }>("/graph/path", { src, dst, rev }),
    entities: (type?: string, rev?: string, q?: string) => g<EntitySummary[]>("/entities", { type, rev, q }),
    entity: (id: string, rev?: string) => g<EntityDetail>(`/entities/${enc(id)}`, { rev }),
    entityBlob: (id: string, field: string, rev?: string) =>
      g<{ text?: string; download_url?: string }>(`/entities/${enc(id)}/blob`, { field, rev }),
    experiments: (rev?: string) => g<ExperimentRow[]>("/experiments", { rev }),
    runMetrics: (run: string, rev?: string) => g<MetricSeries>(`/experiments/${enc(run)}/metrics`, { rev }),
    compareRuns: (runs: string[], rev?: string) =>
      request<RunCompare>(`${base}/experiments/compare`, { method: "POST", body: { runs, rev: rev ?? null } }),
    datasets: (rev?: string) => g<DatasetRow[]>("/datasets", { rev }),
    datasetDiff: (id: string, a?: string, b?: string) => g<DatasetDiff>(`/datasets/${enc(id)}/diff`, { a, b }),
    claims: (rev?: string) => g<ClaimRow[]>("/claims", { rev }),
    timeline: (rev?: string) => g<TimelineItem[]>("/timeline", { rev }),
    manuscripts: (rev?: string) => g<ManuscriptRow[]>("/manuscripts", { rev }),
    manuscript: (id: string, rev?: string) => g<Manuscript>(`/manuscripts/${enc(id)}`, { rev }),
    manuscriptHistory: (id: string) => g<ManuscriptVersion[]>(`/manuscripts/${enc(id)}/history`),
    manuscriptDiff: (id: string, a: string, b: string) => g<ManuscriptDiff>(`/manuscripts/${enc(id)}/diff`, { a, b }),
    file: (path: string, rev?: string) => g<FileContent>("/files", { path, rev }),
    fileDiff: (path: string, a: string, b: string) => g<FileDiff>("/file-diff", { path, a, b }),
    releases: () => g<ReleaseRow[]>("/releases"),
    release: (name: string) => g<ReleaseDetail>(`/releases/${enc(name)}`),
    releaseCompare: (a: string, b: string) => g<ReleaseCompare>(`/releases/${enc(a)}/compare/${enc(b)}`),
    audits: (includeInactive = false) => g<AuditsResponse>("/audits", { include_inactive: includeInactive || undefined }),
    runAudit: (rev?: string, useAi = false) =>
      request<{ job: string; status: string }>(`${base}/audits/run`, { method: "POST", body: { rev: rev ?? null, use_ai: useAi } }),
    setFinding: (id: string, status: FindingStatus, note = "") =>
      request<{ id: string; status: string }>(`${base}/audits/${enc(id)}`, { method: "PATCH", body: { status, note } }),
    jobs: () => g<Job[]>("/jobs"),
    search: (q: string, limit = 20, signal?: AbortSignal) => g<{ items: SearchItem[] }>("/search", { q, limit }, signal),
    comments: (subject?: string) => g<Comment[]>("/comments", { subject }),
    addComment: (subject: string, body: string, parent_id?: string) =>
      request<Comment>(`${base}/comments`, { method: "POST", body: { subject, body, parent_id } }),
    reviewRequests: () => g<ReviewRequest[]>("/review-requests"),
    createReviewRequest: (body: { title: string; source_ref: string; target_ref: string; reviewer_email?: string | null }) =>
      request<{ id: string }>(`${base}/review-requests`, { method: "POST", body }),
    setReviewRequest: (id: string, status: string) =>
      request<{ id: string; status: string }>(`${base}/review-requests/${enc(id)}`, { method: "PATCH", query: { status } }),
    previewMutation: (body: MutationBody) => request<MutationPreview>(`${base}/mutations/preview`, { method: "POST", body }),
    applyMutation: (body: MutationBody) => request<MutationApplied>(`${base}/mutations/apply`, { method: "POST", body }),
    integrations: () => g<Integration[]>("/integrations"),
    addIntegration: (body: { kind: string; config: Record<string, unknown>; secret?: string | null }) =>
      request<Integration>(`${base}/integrations`, { method: "POST", body }),
    deleteIntegration: (id: string) => request<{ deleted: string }>(`${base}/integrations/${enc(id)}`, { method: "DELETE" }),
    integrationEvents: (id: string) => g<IntegrationEvent[]>(`/integrations/${enc(id)}/events`),
    codeLinks: () => g<CodeLink[]>("/code-links"),
    members: () => g<Member[]>("/members"),
    addMember: (email: string, role: Role) =>
      request<{ user?: User; role: Role; invited?: string; invitation_token?: string; note?: string }>(`${base}/members`, {
        method: "POST",
        body: { email, role },
      }),
    removeMember: (userId: string) => request<{ removed: string }>(`${base}/members/${enc(userId)}`, { method: "DELETE" }),
    protections: () => g<BranchProtection[]>("/branch-protections"),
    addProtection: (body: { pattern: string; allow_force_push: boolean; allow_delete: boolean; min_role: Role }) =>
      request<BranchProtection>(`${base}/branch-protections`, { method: "POST", body }),
    deleteProtection: (id: string) => request<{ deleted: string }>(`${base}/branch-protections/${enc(id)}`, { method: "DELETE" }),
    usage: () => g<Usage>("/usage"),
    aiUsage: () => g<AiUsage>("/ai/usage"),
    securityLog: (limit = 100) => g<SecurityLogItem[]>("/security-log", { limit }),
    /** Server-sent events; caller parses with `parseSSE`. */
    assistantStream: (question: string, rev: string | undefined, signal: AbortSignal) =>
      rawRequest(`${base}/assistant/stream`, {
        method: "POST",
        body: { question, rev: rev ?? null, use_ai: true },
        signal,
        headers: { Accept: "text/event-stream" },
      }),
  };
}

export type ProjectApi = ReturnType<typeof projectApi>;

// ---------------------------------------------------------------------------- allowed workflow states (mirrors rvc_core.research)

export const HYPOTHESIS_STATES = ["proposed", "investigating", "supported", "contradicted", "inconclusive", "abandoned", "superseded"] as const;
export const REVIEW_STATES = ["open", "addressed", "wontfix", "deferred"] as const;
