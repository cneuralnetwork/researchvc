"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Trash2 } from "lucide-react";
import { auth, isApiError, ROLES, type Project, type Role } from "@/lib/api";
import { useProject } from "@/lib/project-context";
import { formatBytes, formatDateTime, relativeTime } from "@/lib/format";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Checkbox, Field, Input, NativeSelect, Textarea } from "@/components/ui/input";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { CodeBlock, EmptyState, ErrorState, JsonView, KeyValue, LoadingState, PageHeader, Section, Stat, useDocumentTitle } from "@/components/common";

export default function SettingsPage() {
  useDocumentTitle("Settings");
  const { info, can } = useProject();
  if (!info) return <LoadingState rows={6} />;
  return (
    <div>
      <PageHeader title="Settings" description={`Project ${info.org}/${info.slug} · your role: ${info.role}`} />
      <Tabs defaultValue="general">
        <TabsList className="flex-wrap">
          <TabsTrigger value="general">General</TabsTrigger>
          <TabsTrigger value="members">Members</TabsTrigger>
          <TabsTrigger value="branches">Branch protection</TabsTrigger>
          <TabsTrigger value="ai">AI</TabsTrigger>
          <TabsTrigger value="tokens">API tokens</TabsTrigger>
          <TabsTrigger value="usage">Usage</TabsTrigger>
          {can("admin") ? <TabsTrigger value="security">Security log</TabsTrigger> : null}
          <TabsTrigger value="export">Data export</TabsTrigger>
          {can("owner") ? <TabsTrigger value="danger">Danger zone</TabsTrigger> : null}
        </TabsList>
        <TabsContent value="general">
          <General project={info} />
        </TabsContent>
        <TabsContent value="members">
          <Members />
        </TabsContent>
        <TabsContent value="branches">
          <Protections />
        </TabsContent>
        <TabsContent value="ai">
          <AiSettings project={info} />
        </TabsContent>
        <TabsContent value="tokens">
          <Tokens projectId={info.id} />
        </TabsContent>
        <TabsContent value="usage">
          <UsageTab />
        </TabsContent>
        {can("admin") ? (
          <TabsContent value="security">
            <SecurityLog />
          </TabsContent>
        ) : null}
        <TabsContent value="export">
          <ExportTab project={info} />
        </TabsContent>
        {can("owner") ? (
          <TabsContent value="danger">
            <Danger project={info} />
          </TabsContent>
        ) : null}
      </Tabs>
    </div>
  );
}

function usePatch() {
  const { api, org, project } = useProject();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Parameters<typeof api.patch>[0]) => api.patch(body),
    onSuccess: (p) => {
      qc.setQueryData(["project", org, project], (old: Project | undefined) => ({ ...old, ...p }));
      void qc.invalidateQueries({ queryKey: ["project", org, project] });
      void qc.invalidateQueries({ queryKey: ["p", api.base, "ai-usage"] });
    },
  });
}

function conflictMessage(e: unknown): string {
  if (isApiError(e) && e.code === "version_conflict") return "Someone else changed these settings since you loaded them. Reload the page and try again.";
  return (e as Error).message;
}

function General({ project }: { project: Project }) {
  const { can } = useProject();
  const patch = usePatch();
  const [name, setName] = React.useState(project.name);
  const [description, setDescription] = React.useState(project.description);
  const [visibility, setVisibility] = React.useState(project.visibility);
  const [defaultBranch, setDefaultBranch] = React.useState(project.default_branch);
  const editable = can("admin");
  return (
    <Section title="Project" description={editable ? "Changes use optimistic concurrency: a concurrent edit is rejected rather than overwritten." : "Only admins can change project settings."}>
      <form
        className="max-w-xl space-y-3 p-3"
        onSubmit={(e) => {
          e.preventDefault();
          patch.mutate({ version: project.version, name, description, visibility, default_branch: defaultBranch });
        }}
      >
        <Field label="Name" htmlFor="s-name">
          <Input id="s-name" value={name} onChange={(e) => setName(e.target.value)} disabled={!editable} required />
        </Field>
        <Field label="Description" htmlFor="s-desc">
          <Textarea id="s-desc" rows={2} value={description} onChange={(e) => setDescription(e.target.value)} disabled={!editable} />
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Visibility" htmlFor="s-vis">
            <NativeSelect id="s-vis" value={visibility} onChange={(e) => setVisibility(e.target.value as Project["visibility"])} disabled={!editable}>
              <option value="private">private</option>
              <option value="org">org</option>
            </NativeSelect>
          </Field>
          <Field label="Default branch" htmlFor="s-branch">
            <Input id="s-branch" value={defaultBranch} onChange={(e) => setDefaultBranch(e.target.value)} disabled={!editable} className="font-mono" />
          </Field>
        </div>
        <KeyValue items={[["Sync URL", <code key="u" className="font-mono text-[12px]">{project.sync_url}</code>], ["Settings version", project.version]]} />
        {patch.error ? <p className="text-[13px] text-danger">{conflictMessage(patch.error)}</p> : null}
        {patch.isSuccess ? <p className="text-[13px] text-success">Saved.</p> : null}
        {editable ? (
          <Button type="submit" variant="primary" disabled={patch.isPending}>
            Save
          </Button>
        ) : null}
      </form>
    </Section>
  );
}

function Members() {
  const { api, can, me } = useProject();
  const qc = useQueryClient();
  const key = ["p", api.base, "members"];
  const q = useQuery({ queryKey: key, queryFn: () => api.members() });
  const [email, setEmail] = React.useState("");
  const [role, setRole] = React.useState<Role>("researcher");
  const [invite, setInvite] = React.useState<{ email: string; token: string } | null>(null);
  const add = useMutation({
    mutationFn: () => api.addMember(email, role),
    onSuccess: (r) => {
      setEmail("");
      if (r.invitation_token) setInvite({ email: r.invited ?? email, token: r.invitation_token });
      void qc.invalidateQueries({ queryKey: key });
    },
  });
  const remove = useMutation({ mutationFn: (id: string) => api.removeMember(id), onSuccess: () => void qc.invalidateQueries({ queryKey: key }) });
  const admin = can("admin");
  return (
    <Section title="Members" description="owner > admin > researcher > reviewer > viewer. Reviewers can comment and record reviewer comments; researchers can change research state.">
      {q.isLoading ? <LoadingState rows={3} /> : null}
      {q.error ? <ErrorState error={q.error} /> : null}
      {q.data ? (
        <Table>
          <THead>
            <TR>
              <TH>Name</TH>
              <TH>Email</TH>
              <TH>Role</TH>
              <TH>
                <span className="sr-only">Actions</span>
              </TH>
            </TR>
          </THead>
          <TBody>
            {q.data.map((m) => (
              <TR key={m.id}>
                <TD>
                  {m.name} {m.id === me?.user.id ? <Badge tone="outline">you</Badge> : null}
                </TD>
                <TD className="text-fg-muted">{m.email}</TD>
                <TD>
                  {admin ? (
                    <NativeSelect
                      aria-label={`Role of ${m.name}`}
                      className="h-7 w-32 text-xs"
                      value={m.role}
                      onChange={(e) => api.addMember(m.email, e.target.value as Role).then(() => qc.invalidateQueries({ queryKey: key }))}
                    >
                      {ROLES.map((r) => (
                        <option key={r} value={r}>
                          {r}
                        </option>
                      ))}
                    </NativeSelect>
                  ) : (
                    <Badge>{m.role}</Badge>
                  )}
                </TD>
                <TD className="text-right">
                  {admin ? (
                    <Button size="icon" variant="ghost" aria-label={`Remove ${m.name}`} onClick={() => remove.mutate(m.id)}>
                      <Trash2 />
                    </Button>
                  ) : null}
                </TD>
              </TR>
            ))}
          </TBody>
        </Table>
      ) : null}
      {remove.error ? <p className="px-3 py-1 text-[13px] text-danger">{(remove.error as Error).message}</p> : null}
      {admin ? (
        <form
          className="flex flex-wrap items-end gap-2 border-t border-border p-3"
          onSubmit={(e) => {
            e.preventDefault();
            add.mutate();
          }}
        >
          <Field label="Add or invite by email" htmlFor="m-email" className="w-72">
            <Input id="m-email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
          </Field>
          <Field label="Role" htmlFor="m-role">
            <NativeSelect id="m-role" value={role} onChange={(e) => setRole(e.target.value as Role)}>
              {ROLES.map((r) => (
                <option key={r} value={r}>
                  {r}
                </option>
              ))}
            </NativeSelect>
          </Field>
          <Button type="submit" variant="primary" disabled={add.isPending}>
            <Plus /> Add
          </Button>
          {add.error ? <p className="w-full text-[13px] text-danger">{(add.error as Error).message}</p> : null}
        </form>
      ) : null}
      {invite ? (
        <div className="border-t border-border p-3" role="status">
          <p className="text-[13px]">
            No account exists for <span className="font-medium">{invite.email}</span>. Send them this invitation token (shown once); they accept it after registering.
          </p>
          <CodeBlock className="mt-2" text={invite.token} />
        </div>
      ) : null}
    </Section>
  );
}

function Protections() {
  const { api, can } = useProject();
  const qc = useQueryClient();
  const key = ["p", api.base, "protections"];
  const q = useQuery({ queryKey: key, queryFn: () => api.protections() });
  const [pattern, setPattern] = React.useState("main");
  const [minRole, setMinRole] = React.useState<Role>("researcher");
  const [force, setForce] = React.useState(false);
  const [del, setDel] = React.useState(false);
  const add = useMutation({
    mutationFn: () => api.addProtection({ pattern, min_role: minRole, allow_force_push: force, allow_delete: del }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: key }),
  });
  const remove = useMutation({ mutationFn: (id: string) => api.deleteProtection(id), onSuccess: () => void qc.invalidateQueries({ queryKey: key }) });
  const admin = can("admin");
  return (
    <Section title="Branch protection" description="Restrict who can update matching branches (pushes and web commits).">
      {q.isLoading ? <LoadingState rows={2} /> : null}
      {q.error ? <ErrorState error={q.error} /> : null}
      {q.data && !q.data.length ? <EmptyState title="No protected branches" /> : null}
      {q.data?.length ? (
        <Table>
          <THead>
            <TR>
              <TH>Pattern</TH>
              <TH>Minimum role</TH>
              <TH>Force push</TH>
              <TH>Delete</TH>
              <TH>
                <span className="sr-only">Actions</span>
              </TH>
            </TR>
          </THead>
          <TBody>
            {q.data.map((p) => (
              <TR key={p.id}>
                <TD className="font-mono">{p.pattern}</TD>
                <TD>{p.min_role}</TD>
                <TD>{p.allow_force_push ? "allowed" : "blocked"}</TD>
                <TD>{p.allow_delete ? "allowed" : "blocked"}</TD>
                <TD className="text-right">
                  {admin ? (
                    <Button size="icon" variant="ghost" aria-label={`Remove protection ${p.pattern}`} onClick={() => remove.mutate(p.id)}>
                      <Trash2 />
                    </Button>
                  ) : null}
                </TD>
              </TR>
            ))}
          </TBody>
        </Table>
      ) : null}
      {admin ? (
        <form
          className="flex flex-wrap items-end gap-3 border-t border-border p-3"
          onSubmit={(e) => {
            e.preventDefault();
            add.mutate();
          }}
        >
          <Field label="Branch pattern (glob)" htmlFor="bp-pattern">
            <Input id="bp-pattern" required value={pattern} onChange={(e) => setPattern(e.target.value)} className="w-48 font-mono" />
          </Field>
          <Field label="Minimum role" htmlFor="bp-role">
            <NativeSelect id="bp-role" value={minRole} onChange={(e) => setMinRole(e.target.value as Role)}>
              {ROLES.map((r) => (
                <option key={r} value={r}>
                  {r}
                </option>
              ))}
            </NativeSelect>
          </Field>
          <Checkbox label="Allow force push" checked={force} onChange={(e) => setForce(e.target.checked)} />
          <Checkbox label="Allow delete" checked={del} onChange={(e) => setDel(e.target.checked)} />
          <Button type="submit" variant="primary" disabled={add.isPending}>
            <Plus /> Protect
          </Button>
          {add.error ? <p className="w-full text-[13px] text-danger">{(add.error as Error).message}</p> : null}
        </form>
      ) : null}
    </Section>
  );
}

const PROVIDERS = [
  { v: "none", label: "None (retrieval only)", external: false },
  { v: "anthropic", label: "Anthropic", external: true },
  { v: "openai", label: "OpenAI", external: true },
  { v: "openrouter", label: "OpenRouter", external: true },
  { v: "gemini", label: "Google Gemini", external: true },
  { v: "openai_compatible", label: "OpenAI-compatible endpoint", external: true },
  { v: "ollama", label: "Ollama (local)", external: false },
];

function AiSettings({ project }: { project: Project }) {
  const { api, can } = useProject();
  const ai = project.settings.ai ?? {};
  const patch = usePatch();
  const usage = useQuery({ queryKey: ["p", api.base, "ai-usage"], queryFn: () => api.aiUsage() });
  const [enabled, setEnabled] = React.useState(!!ai.enabled);
  const [allowExternal, setAllowExternal] = React.useState(!!ai.allow_external);
  const [provider, setProvider] = React.useState(ai.provider ?? "none");
  const [synthesis, setSynthesis] = React.useState(ai.models?.synthesis ?? "");
  const [extraction, setExtraction] = React.useState(ai.models?.extraction ?? "");
  const [baseUrl, setBaseUrl] = React.useState(ai.base_url ?? "");
  const [apiKey, setApiKey] = React.useState("");
  const editable = can("admin");
  const external = PROVIDERS.find((p) => p.v === provider)?.external ?? true;
  return (
    <div className="grid gap-4 lg:grid-cols-3">
      <Section title="AI provider" className="lg:col-span-2" description="AI is optional. Without it, the assistant and audit run in deterministic retrieval mode.">
        <form
          className="max-w-xl space-y-3 p-3"
          onSubmit={(e) => {
            e.preventDefault();
            const models: Record<string, string> = {};
            if (synthesis) models.synthesis = synthesis;
            if (extraction) models.extraction = extraction;
            patch.mutate(
              {
                version: project.version,
                settings: { ai: { enabled, allow_external: allowExternal, provider, models, base_url: baseUrl || null, ...(apiKey ? { api_key: apiKey } : {}) } },
              },
              { onSuccess: () => setApiKey("") },
            );
          }}
        >
          <div className="rounded-md border border-border bg-subtle p-3 text-[13px]" role="note">
            <p className="font-medium">Privacy</p>
            <p className="mt-0.5 text-fg-muted">
              When AI is enabled with an external provider, excerpts of this project&apos;s research records (entity text, metrics, manuscript sentences)
              are sent to that provider to answer questions and generate audit observations. Nothing is sent unless both “Enable AI” and “Allow
              external providers” are on. AI output is always labelled and never changes research history on its own.
            </p>
          </div>
          <Checkbox label="Enable AI features" checked={enabled} onChange={(e) => setEnabled(e.target.checked)} disabled={!editable} />
          <Checkbox
            label="Allow sending data to external providers"
            checked={allowExternal}
            onChange={(e) => setAllowExternal(e.target.checked)}
            disabled={!editable}
          />
          <Field label="Provider" htmlFor="ai-provider">
            <NativeSelect id="ai-provider" value={provider} onChange={(e) => setProvider(e.target.value)} disabled={!editable}>
              {PROVIDERS.map((p) => (
                <option key={p.v} value={p.v}>
                  {p.label}
                </option>
              ))}
            </NativeSelect>
          </Field>
          {external && provider !== "none" && !allowExternal ? (
            <p className="text-[13px] text-warning">This provider is external; it will not be used until external providers are allowed.</p>
          ) : null}
          <div className="grid grid-cols-2 gap-3">
            <Field label="Synthesis model" htmlFor="ai-syn">
              <Input id="ai-syn" value={synthesis} onChange={(e) => setSynthesis(e.target.value)} disabled={!editable} className="font-mono" placeholder="provider default" />
            </Field>
            <Field label="Extraction model" htmlFor="ai-ext">
              <Input id="ai-ext" value={extraction} onChange={(e) => setExtraction(e.target.value)} disabled={!editable} className="font-mono" placeholder="provider default" />
            </Field>
          </div>
          <Field label="Base URL (optional)" htmlFor="ai-url">
            <Input id="ai-url" value={baseUrl} onChange={(e) => setBaseUrl(e.target.value)} disabled={!editable} className="font-mono" />
          </Field>
          <Field
            label="API key"
            htmlFor="ai-key"
            hint={ai.has_api_key ? "A key is stored (encrypted). Enter a new one to replace it; it is never shown." : "Write-only; stored encrypted and never returned."}
          >
            <Input id="ai-key" type="password" autoComplete="off" value={apiKey} onChange={(e) => setApiKey(e.target.value)} disabled={!editable} placeholder={ai.has_api_key ? "•••••••• stored" : ""} />
          </Field>
          {patch.error ? <p className="text-[13px] text-danger">{conflictMessage(patch.error)}</p> : null}
          {patch.isSuccess ? <p className="text-[13px] text-success">Saved.</p> : null}
          {editable ? (
            <Button type="submit" variant="primary" disabled={patch.isPending}>
              Save AI settings
            </Button>
          ) : null}
        </form>
      </Section>
      <Section title="Effective configuration">
        <div className="p-3">
          {usage.isLoading ? <LoadingState rows={3} /> : null}
          {usage.data ? (
            <>
              <p className="mb-2 text-[13px]">
                Model available: <Badge tone={usage.data.available ? "success" : "neutral"}>{usage.data.available ? "yes" : "no — retrieval only"}</Badge>
              </p>
              <JsonView value={usage.data.config} />
            </>
          ) : null}
        </div>
      </Section>
    </div>
  );
}

function Tokens({ projectId }: { projectId: string }) {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["tokens"], queryFn: () => auth.tokens() });
  const [name, setName] = React.useState("");
  const [scopes, setScopes] = React.useState<Set<string>>(new Set(["read", "write"]));
  const [scoped, setScoped] = React.useState(true);
  const [days, setDays] = React.useState(90);
  const [created, setCreated] = React.useState<string | null>(null);
  const create = useMutation({
    mutationFn: () => auth.createToken({ name, scopes: [...scopes], project_id: scoped ? projectId : null, expires_days: days }),
    onSuccess: (r) => {
      setCreated(r.token);
      setName("");
      void qc.invalidateQueries({ queryKey: ["tokens"] });
    },
  });
  const revoke = useMutation({ mutationFn: (id: string) => auth.revokeToken(id), onSuccess: () => void qc.invalidateQueries({ queryKey: ["tokens"] }) });
  return (
    <Section title="Personal API tokens" description="For the rvc CLI and automation. Tokens are shown once.">
      {created ? (
        <div className="border-b border-border bg-warning-soft p-3" role="status" data-testid="new-token">
          <p className="text-[13px] font-medium">Copy this token now — it cannot be shown again.</p>
          <CodeBlock className="mt-2" text={created} />
          <Button size="sm" className="mt-2" onClick={() => setCreated(null)}>
            Done
          </Button>
        </div>
      ) : null}
      {q.isLoading ? <LoadingState rows={2} /> : null}
      {q.error ? <ErrorState error={q.error} /> : null}
      {q.data && !q.data.length ? <EmptyState title="No tokens" /> : null}
      {q.data?.length ? (
        <Table>
          <THead>
            <TR>
              <TH>Name</TH>
              <TH>Prefix</TH>
              <TH>Scopes</TH>
              <TH>Project</TH>
              <TH>Last used</TH>
              <TH>Expires</TH>
              <TH>
                <span className="sr-only">Actions</span>
              </TH>
            </TR>
          </THead>
          <TBody>
            {q.data.map((t) => (
              <TR key={t.id} className={t.revoked ? "opacity-50" : undefined}>
                <TD>
                  {t.name} {t.revoked ? <Badge>revoked</Badge> : null}
                </TD>
                <TD className="font-mono text-[12px]">{t.prefix}…</TD>
                <TD className="text-xs">{t.scopes.join(", ")}</TD>
                <TD className="text-xs">{t.project_id ? (t.project_id === projectId ? "this project" : "other project") : "all projects"}</TD>
                <TD className="text-xs text-fg-subtle">{t.last_used_at ? relativeTime(t.last_used_at) : "never"}</TD>
                <TD className="text-xs text-fg-subtle">{t.expires_at ? formatDateTime(t.expires_at) : "never"}</TD>
                <TD className="text-right">
                  {!t.revoked ? (
                    <Button size="sm" variant="danger-outline" onClick={() => revoke.mutate(t.id)}>
                      Revoke
                    </Button>
                  ) : null}
                </TD>
              </TR>
            ))}
          </TBody>
        </Table>
      ) : null}
      <form
        className="flex flex-wrap items-end gap-3 border-t border-border p-3"
        onSubmit={(e) => {
          e.preventDefault();
          create.mutate();
        }}
      >
        <Field label="Token name" htmlFor="t-name">
          <Input id="t-name" required value={name} onChange={(e) => setName(e.target.value)} className="w-56" />
        </Field>
        <fieldset className="flex items-center gap-3 pb-1.5">
          <legend className="sr-only">Scopes</legend>
          {["read", "write", "admin"].map((s) => (
            <Checkbox
              key={s}
              label={s}
              checked={scopes.has(s)}
              onChange={() =>
                setScopes((x) => {
                  const n = new Set(x);
                  if (n.has(s)) n.delete(s);
                  else n.add(s);
                  return n;
                })
              }
            />
          ))}
        </fieldset>
        <Checkbox label="Restrict to this project" checked={scoped} onChange={(e) => setScoped(e.target.checked)} className="pb-1.5" />
        <Field label="Expires (days)" htmlFor="t-days">
          <Input id="t-days" type="number" min={1} max={3650} value={days} onChange={(e) => setDays(Number(e.target.value))} className="w-24" />
        </Field>
        <Button type="submit" variant="primary" disabled={create.isPending || !scopes.size}>
          <Plus /> Create token
        </Button>
        {create.error ? <p className="w-full text-[13px] text-danger">{(create.error as Error).message}</p> : null}
      </form>
    </Section>
  );
}

function UsageTab() {
  const { api } = useProject();
  const u = useQuery({ queryKey: ["p", api.base, "usage"], queryFn: () => api.usage() });
  const ai = useQuery({ queryKey: ["p", api.base, "ai-usage"], queryFn: () => api.aiUsage() });
  if (u.isLoading) return <LoadingState rows={3} />;
  if (u.error) return <ErrorState error={u.error} />;
  const d = u.data!;
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
        <Stat label="Storage" value={formatBytes(d.storage_bytes)} />
        <Stat label="Objects" value={d.objects ?? "—"} />
        {Object.entries(d.totals).map(([k, v]) => (
          <Stat key={k} label={k} value={v} />
        ))}
      </div>
      <p className="text-xs text-fg-subtle">Billing: {d.billing}</p>
      <Section title="AI usage">
        <div className="p-3">{ai.data ? ai.data.usage.by_task.length ? <JsonView value={ai.data.usage} /> : <p className="text-[13px] text-fg-subtle">No AI calls recorded.</p> : <LoadingState rows={2} />}</div>
      </Section>
    </div>
  );
}

function SecurityLog() {
  const { api } = useProject();
  const q = useQuery({ queryKey: ["p", api.base, "security-log"], queryFn: () => api.securityLog(200) });
  if (q.isLoading) return <LoadingState rows={4} />;
  if (q.error) return <ErrorState error={q.error} />;
  return (
    <Section title="Security log" description="Authentication and permission-relevant events for this project (admins only).">
      {q.data?.length ? (
        <Table>
          <THead>
            <TR>
              <TH>When</TH>
              <TH>Action</TH>
              <TH>Actor</TH>
              <TH>Target</TH>
              <TH>IP</TH>
              <TH>Details</TH>
            </TR>
          </THead>
          <TBody>
            {q.data.map((r, i) => (
              <TR key={i}>
                <TD className="text-xs whitespace-nowrap text-fg-subtle">{formatDateTime(r.at)}</TD>
                <TD className="font-mono text-[12px]">{r.action}</TD>
                <TD className="font-mono text-[11px] text-fg-muted">{r.actor?.slice(0, 8) ?? "—"}</TD>
                <TD className="text-xs">{r.target ?? "—"}</TD>
                <TD className="font-mono text-[11px]">{r.ip ?? "—"}</TD>
                <TD className="font-mono text-[11px] text-fg-muted">{r.details && Object.keys(r.details).length ? JSON.stringify(r.details) : ""}</TD>
              </TR>
            ))}
          </TBody>
        </Table>
      ) : (
        <EmptyState title="No events" />
      )}
    </Section>
  );
}

function ExportTab({ project }: { project: Project }) {
  return (
    <Section title="Export your data" description="Your research history is portable. The server holds a copy; the repository is the source of truth.">
      <div className="space-y-3 p-3 text-[13px]">
        <p>Clone the full repository (all commits, objects, releases):</p>
        <CodeBlock text={`rvc clone ${project.sync_url} ${project.slug}`} />
        <p>Export a self-contained archive from a local clone:</p>
        <CodeBlock text={`cd ${project.slug}\nrvc export ${project.slug}.rvcbundle`} />
        <p className="text-xs text-fg-subtle">Use an API token from the API tokens tab when the CLI asks for credentials.</p>
      </div>
    </Section>
  );
}

function Danger({ project }: { project: Project }) {
  const { api } = useProject();
  const router = useRouter();
  const qc = useQueryClient();
  const [open, setOpen] = React.useState(false);
  const [typed, setTyped] = React.useState("");
  const expected = `${project.org}/${project.slug}`;
  const del = useMutation({
    mutationFn: () => api.remove(expected),
    onSuccess: () => {
      qc.clear();
      router.replace("/projects");
    },
  });
  return (
    <Section title="Danger zone" className="border-danger/40">
      <div className="flex flex-wrap items-center justify-between gap-3 p-3">
        <div>
          <p className="text-[13px] font-medium">Delete this project</p>
          <p className="text-[13px] text-fg-muted">Permanently deletes the server copy, its history, findings, comments and integrations. Local clones are not affected.</p>
        </div>
        <Button variant="danger-outline" onClick={() => setOpen(true)}>
          Delete project
        </Button>
      </div>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent title="Delete project permanently" description="This cannot be undone.">
          <form
            className="space-y-3"
            onSubmit={(e) => {
              e.preventDefault();
              if (typed === expected) del.mutate();
            }}
          >
            <Field label={`Type ${expected} to confirm`} htmlFor="del-confirm">
              <Input id="del-confirm" value={typed} onChange={(e) => setTyped(e.target.value)} className="font-mono" autoComplete="off" />
            </Field>
            {del.error ? <p className="text-[13px] text-danger">{(del.error as Error).message}</p> : null}
            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" variant="danger" disabled={typed !== expected || del.isPending}>
                Delete permanently
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </Section>
  );
}
