"use client";

import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Trash2 } from "lucide-react";
import type { Integration } from "@/lib/api";
import { useProject } from "@/lib/project-context";
import { formatDateTime, relativeTime, shortHash } from "@/lib/format";
import { Badge, type BadgeProps } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Field, Input, NativeSelect, Textarea } from "@/components/ui/input";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { CodeBlock, CommitLink, EmptyState, ErrorState, JsonView, LoadingState, Mono, PageHeader, Section, useDocumentTitle } from "@/components/common";

const KINDS: { kind: string; label: string; hint: string; configKeys: string[]; secretLabel?: string }[] = [
  { kind: "github", label: "GitHub", hint: "Receives signed push webhooks and links research commits to code commits.", configKeys: ["repository"] },
  { kind: "huggingface", label: "Hugging Face", hint: "Dataset and model references.", configKeys: ["repo_id"], secretLabel: "Access token" },
  { kind: "wandb", label: "Weights & Biases", hint: "Import run metadata.", configKeys: ["entity", "project"], secretLabel: "API key" },
  { kind: "mlflow", label: "MLflow", hint: "Import runs from a tracking server.", configKeys: ["tracking_uri"], secretLabel: "Token (optional)" },
  { kind: "dvc", label: "DVC", hint: "Read DVC-tracked data references. No credentials needed.", configKeys: ["remote"] },
  { kind: "jupyter", label: "Jupyter", hint: "Notebook capture. No credentials needed.", configKeys: [] },
  { kind: "lattedit", label: "Lattedit", hint: "External LaTeX editor snapshots.", configKeys: ["document"], secretLabel: "Editor token" },
  { kind: "editor", label: "Other editor", hint: "Generic editor snapshot API.", configKeys: ["name"], secretLabel: "Editor token" },
];

/** Status is shown exactly as the server reports it — "connected" only when the server says ok. */
function integrationStatus(s: string): { label: string; tone: BadgeProps["tone"] } {
  switch (s) {
    case "ok":
      return { label: "connected", tone: "success" };
    case "configured":
      return { label: "configured · not yet verified", tone: "info" };
    case "needs_credentials":
      return { label: "needs credentials", tone: "warning" };
    case "error":
      return { label: "error", tone: "danger" };
    default:
      return { label: s, tone: "neutral" };
  }
}

export default function IntegrationsPage() {
  useDocumentTitle("Integrations");
  const { api, can } = useProject();
  const qc = useQueryClient();
  const key = ["p", api.base, "integrations"];
  const q = useQuery({ queryKey: key, queryFn: () => api.integrations() });
  const links = useQuery({ queryKey: ["p", api.base, "code-links"], queryFn: () => api.codeLinks() });
  const [adding, setAdding] = React.useState(false);
  const [created, setCreated] = React.useState<Integration | null>(null);
  const [deleting, setDeleting] = React.useState<Integration | null>(null);
  const [eventsFor, setEventsFor] = React.useState<string | null>(null);
  const del = useMutation({
    mutationFn: (id: string) => api.deleteIntegration(id),
    onSuccess: () => {
      setDeleting(null);
      void qc.invalidateQueries({ queryKey: key });
    },
  });
  const admin = can("admin");

  return (
    <div className="space-y-4">
      <PageHeader
        title="Integrations"
        description="Connections to code hosting, experiment trackers and editors. Credentials are stored encrypted and never shown again."
        actions={
          admin ? (
            <Button size="sm" variant="primary" onClick={() => setAdding(true)} data-testid="add-integration">
              <Plus /> Add connection
            </Button>
          ) : null
        }
      />
      {created?.webhook_secret ? (
        <div className="rounded-lg border border-warning/40 bg-warning-soft p-3" role="status" data-testid="webhook-secret">
          <p className="text-[13px] font-medium">GitHub webhook created — copy the secret now; it will not be shown again.</p>
          <p className="mt-0.5 text-xs text-fg-muted">{created.note}</p>
          <div className="mt-2 grid gap-2 md:grid-cols-2">
            <div>
              <div className="mb-0.5 text-xs text-fg-subtle">Payload URL</div>
              <WebhookUrl path={created.webhook_url ?? ""} />
            </div>
            <div>
              <div className="mb-0.5 text-xs text-fg-subtle">Secret</div>
              <CodeBlock text={created.webhook_secret} />
            </div>
          </div>
          <Button size="sm" className="mt-2" onClick={() => setCreated(null)}>
            I have saved it
          </Button>
        </div>
      ) : null}
      <Section title="Connections">
        {q.isLoading ? <LoadingState rows={3} /> : null}
        {q.error ? <ErrorState error={q.error} retry={() => void q.refetch()} /> : null}
        {q.data && !q.data.length ? <EmptyState title="No connections">Connect GitHub to link research commits to code pushes.</EmptyState> : null}
        {q.data?.length ? (
          <Table>
            <THead>
              <TR>
                <TH>Kind</TH>
                <TH>Status</TH>
                <TH>Config</TH>
                <TH>Credentials</TH>
                <TH>Last sync</TH>
                <TH>Last error</TH>
                <TH>
                  <span className="sr-only">Actions</span>
                </TH>
              </TR>
            </THead>
            <TBody>
              {q.data.map((c) => {
                const st = integrationStatus(c.status);
                return (
                  <React.Fragment key={c.id}>
                    <TR>
                      <TD className="font-medium">{KINDS.find((k) => k.kind === c.kind)?.label ?? c.kind}</TD>
                      <TD>
                        <Badge tone={st.tone} data-testid="integration-status">
                          {st.label}
                        </Badge>
                      </TD>
                      <TD className="font-mono text-[12px]">{Object.entries(c.config).map(([k, v]) => `${k}=${String(v)}`).join(" ") || "—"}</TD>
                      <TD className="text-xs">{c.has_secret ? "stored (encrypted)" : "none"}</TD>
                      <TD className="text-xs text-fg-subtle" title={formatDateTime(c.last_sync_at)}>
                        {c.last_sync_at ? relativeTime(c.last_sync_at) : "never"}
                      </TD>
                      <TD className="max-w-xs text-xs text-danger">{c.last_error ?? <span className="text-fg-subtle">—</span>}</TD>
                      <TD className="text-right whitespace-nowrap">
                        <Button size="sm" variant="ghost" onClick={() => setEventsFor(eventsFor === c.id ? null : c.id)} aria-expanded={eventsFor === c.id}>
                          Events
                        </Button>
                        {admin ? (
                          <Button size="icon" variant="ghost" aria-label={`Delete ${c.kind} connection`} onClick={() => setDeleting(c)}>
                            <Trash2 />
                          </Button>
                        ) : null}
                      </TD>
                    </TR>
                    {eventsFor === c.id ? (
                      <tr>
                        <td colSpan={7} className="border-b border-border bg-subtle p-3">
                          <Events id={c.id} />
                        </td>
                      </tr>
                    ) : null}
                  </React.Fragment>
                );
              })}
            </TBody>
          </Table>
        ) : null}
      </Section>
      <Section title="Code links" description="Research commits and the Git commits recorded with them.">
        {links.isLoading ? <LoadingState rows={3} /> : null}
        {links.error ? <ErrorState error={links.error} /> : null}
        {links.data && !links.data.length ? <EmptyState title="No code references recorded" /> : null}
        {links.data?.length ? (
          <Table>
            <THead>
              <TR>
                <TH>Research commit</TH>
                <TH>Subject</TH>
                <TH>Git commit</TH>
                <TH>Remote</TH>
              </TR>
            </THead>
            <TBody>
              {links.data.map((l, i) => (
                <TR key={`${l.research_commit}:${i}`}>
                  <TD>
                    <CommitLink oid={l.research_commit} />
                  </TD>
                  <TD className="max-w-md truncate">{l.subject}</TD>
                  <TD>
                    <Mono>{shortHash(l.git_commit ?? "", 10) || "—"}</Mono> {l.dirty ? <Badge tone="warning">dirty</Badge> : null}
                  </TD>
                  <TD className="text-xs text-fg-muted">{l.remote ?? "—"}</TD>
                </TR>
              ))}
            </TBody>
          </Table>
        ) : null}
      </Section>
      <AddDialog
        open={adding}
        onOpenChange={setAdding}
        onCreated={(c) => {
          setAdding(false);
          setCreated(c);
          void qc.invalidateQueries({ queryKey: key });
        }}
      />
      <Dialog open={!!deleting} onOpenChange={(o) => !o && setDeleting(null)}>
        <DialogContent title="Delete connection" description="Stored credentials are deleted. Webhook deliveries to this connection will be rejected.">
          <p className="text-[13px]">
            Delete the <span className="font-medium">{deleting?.kind}</span> connection?
          </p>
          {del.error ? <p className="mt-2 text-[13px] text-danger">{(del.error as Error).message}</p> : null}
          <div className="mt-4 flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setDeleting(null)}>
              Cancel
            </Button>
            <Button variant="danger" onClick={() => deleting && del.mutate(deleting.id)} disabled={del.isPending}>
              Delete
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}

function WebhookUrl({ path }: { path: string }) {
  const { info } = useProject();
  let origin = "";
  try {
    origin = info?.sync_url ? new URL(info.sync_url).origin : "";
  } catch {
    origin = "";
  }
  return <CodeBlock text={`${origin}${path}`} />;
}

function Events({ id }: { id: string }) {
  const { api } = useProject();
  const q = useQuery({ queryKey: ["p", api.base, "integration-events", id], queryFn: () => api.integrationEvents(id) });
  if (q.isLoading) return <LoadingState rows={2} />;
  if (q.error) return <ErrorState error={q.error} />;
  if (!q.data?.length) return <p className="text-[13px] text-fg-subtle">No events received.</p>;
  return (
    <ul className="space-y-2">
      {q.data.map((e) => (
        <li key={e.id} className="text-[12px]">
          <span className="font-mono">{e.type}</span> <span className="text-fg-subtle">{formatDateTime(e.at)}</span>
          <div className="mt-0.5">
            <JsonView value={e.payload} />
          </div>
        </li>
      ))}
    </ul>
  );
}

function AddDialog({ open, onOpenChange, onCreated }: { open: boolean; onOpenChange: (o: boolean) => void; onCreated: (c: Integration) => void }) {
  const { api } = useProject();
  const [kind, setKind] = React.useState("github");
  const [config, setConfig] = React.useState<Record<string, string>>({});
  const [extra, setExtra] = React.useState("");
  const [secret, setSecret] = React.useState("");
  const meta = KINDS.find((k) => k.kind === kind)!;
  const create = useMutation({
    mutationFn: () => {
      let parsed: Record<string, unknown> = {};
      if (extra.trim()) parsed = JSON.parse(extra) as Record<string, unknown>;
      const cfg = { ...parsed, ...Object.fromEntries(Object.entries(config).filter(([, v]) => v.trim())) };
      return api.addIntegration({ kind, config: cfg, secret: secret || null });
    },
    onSuccess: (c) => {
      setSecret("");
      setConfig({});
      setExtra("");
      onCreated(c);
    },
  });
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent title="Add connection" description="Credentials go in the secret field only; they are encrypted at rest and never returned.">
        <form
          className="space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            create.mutate();
          }}
        >
          <Field label="Kind" htmlFor="int-kind" hint={meta.hint}>
            <NativeSelect
              id="int-kind"
              value={kind}
              onChange={(e) => {
                setKind(e.target.value);
                setConfig({});
              }}
            >
              {KINDS.map((k) => (
                <option key={k.kind} value={k.kind}>
                  {k.label}
                </option>
              ))}
            </NativeSelect>
          </Field>
          {meta.configKeys.map((k) => (
            <Field key={k} label={k} htmlFor={`int-${k}`}>
              <Input id={`int-${k}`} value={config[k] ?? ""} onChange={(e) => setConfig((c) => ({ ...c, [k]: e.target.value }))} className="font-mono" />
            </Field>
          ))}
          <Field label="Additional config (JSON, optional)" htmlFor="int-extra">
            <Textarea id="int-extra" rows={2} value={extra} onChange={(e) => setExtra(e.target.value)} className="font-mono text-[12px]" placeholder="{}" />
          </Field>
          {meta.secretLabel ? (
            <Field label={meta.secretLabel} htmlFor="int-secret" hint="Write-only.">
              <Input id="int-secret" type="password" autoComplete="off" value={secret} onChange={(e) => setSecret(e.target.value)} />
            </Field>
          ) : kind === "github" ? (
            <p className="text-xs text-fg-subtle">A webhook signing secret is generated for you and shown once after creation.</p>
          ) : null}
          {create.error ? <p className="text-[13px] text-danger">{(create.error as Error).message}</p> : null}
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" disabled={create.isPending}>
              Create
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
