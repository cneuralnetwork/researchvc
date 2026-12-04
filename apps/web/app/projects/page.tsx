"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { orgs, projects as projectsApi } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Field, Input, NativeSelect, Textarea } from "@/components/ui/input";
import { EmptyState, ErrorState, LoadingState, useDocumentTitle } from "@/components/common";
import { Logo } from "@/components/shell/sidebar";
import { UserMenu } from "@/components/shell/topbar";

export default function ProjectsPage() {
  useDocumentTitle("Projects");
  const list = useQuery({ queryKey: ["projects"], queryFn: () => projectsApi.list() });
  const [open, setOpen] = React.useState(false);

  return (
    <div className="min-h-screen bg-bg">
      <header className="flex h-11 items-center gap-2 border-b border-border px-4">
        <Logo />
        <span className="text-[13px] font-semibold">ResearchVC</span>
        <div className="ml-auto">
          <UserMenu />
        </div>
      </header>
      <main id="main" className="mx-auto max-w-4xl px-4 py-6">
        <div className="mb-4 flex items-center justify-between">
          <div>
            <h1 className="text-base font-semibold">Projects</h1>
            <p className="text-[13px] text-fg-muted">Research repositories you can access.</p>
          </div>
          <Button variant="primary" onClick={() => setOpen(true)} data-testid="new-project">
            <Plus /> New project
          </Button>
        </div>
        <div className="rounded-lg border border-border">
          {list.isLoading ? <LoadingState rows={4} /> : null}
          {list.error ? <ErrorState error={list.error} retry={() => void list.refetch()} /> : null}
          {list.data && list.data.length === 0 ? (
            <EmptyState title="No projects yet" action={<Button onClick={() => setOpen(true)}>Create a project</Button>}>
              Create a project, then push an existing <code className="font-mono">rvc</code> repository to it.
            </EmptyState>
          ) : null}
          {list.data && list.data.length > 0 ? (
            <ul className="divide-y divide-border" data-testid="project-list">
              {list.data.map((p) => (
                <li key={p.id}>
                  <Link href={`/${p.org}/${p.slug}`} className="flex items-center gap-3 px-4 py-3 hover:bg-subtle">
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2">
                        <span className="text-fg-muted">{p.org} /</span>
                        <span className="font-medium">{p.name}</span>
                        <Badge tone="outline">{p.visibility}</Badge>
                      </div>
                      {p.description ? <p className="truncate text-[13px] text-fg-muted">{p.description}</p> : null}
                    </div>
                    <div className="hidden text-right text-xs text-fg-subtle sm:block">
                      <div>{p.role}</div>
                      <div>created {formatDate(p.created_at)}</div>
                    </div>
                  </Link>
                </li>
              ))}
            </ul>
          ) : null}
        </div>
      </main>
      <NewProjectDialog open={open} onOpenChange={setOpen} />
    </div>
  );
}

function slugify(s: string) {
  return s
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 60);
}

function NewProjectDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (o: boolean) => void }) {
  const router = useRouter();
  const qc = useQueryClient();
  const orgList = useQuery({ queryKey: ["orgs"], queryFn: () => orgs.list(), enabled: open });
  const [org, setOrg] = React.useState("");
  const [name, setName] = React.useState("");
  const [slug, setSlug] = React.useState("");
  const [slugTouched, setSlugTouched] = React.useState(false);
  const [description, setDescription] = React.useState("");
  const [visibility, setVisibility] = React.useState("private");
  const idem = React.useMemo(() => (open ? crypto.randomUUID() : ""), [open]);
  const eligible = orgList.data?.filter((o) => o.role !== "viewer" && o.role !== "reviewer") ?? [];
  const selectedOrg = org || eligible[0]?.slug || "";

  const create = useMutation({
    mutationFn: () =>
      orgs.createProject(selectedOrg, { slug: slug || slugify(name), name, description, visibility, default_branch: "main" }, idem),
    onSuccess: (p) => {
      void qc.invalidateQueries({ queryKey: ["projects"] });
      onOpenChange(false);
      router.push(`/${p.org}/${p.slug}`);
    },
  });

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent title="New project" description="A project holds one research repository and its derived views.">
        <form
          className="space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            create.mutate();
          }}
        >
          <Field label="Organization" htmlFor="np-org">
            <NativeSelect id="np-org" value={selectedOrg} onChange={(e) => setOrg(e.target.value)} required>
              {eligible.map((o) => (
                <option key={o.slug} value={o.slug}>
                  {o.name} ({o.slug})
                </option>
              ))}
            </NativeSelect>
          </Field>
          <Field label="Name" htmlFor="np-name">
            <Input
              id="np-name"
              required
              value={name}
              onChange={(e) => {
                setName(e.target.value);
                if (!slugTouched) setSlug(slugify(e.target.value));
              }}
            />
          </Field>
          <Field label="Slug" htmlFor="np-slug" hint="Lowercase letters, digits and dashes. Used in URLs and the sync remote.">
            <Input
              id="np-slug"
              required
              pattern="[a-z0-9][a-z0-9-]*"
              value={slug}
              onChange={(e) => {
                setSlugTouched(true);
                setSlug(e.target.value);
              }}
              className="font-mono"
            />
          </Field>
          <Field label="Description" htmlFor="np-desc">
            <Textarea id="np-desc" rows={2} value={description} onChange={(e) => setDescription(e.target.value)} />
          </Field>
          <Field label="Visibility" htmlFor="np-vis">
            <NativeSelect id="np-vis" value={visibility} onChange={(e) => setVisibility(e.target.value)}>
              <option value="private">Private — members only</option>
              <option value="org">Organization — all org members can read</option>
            </NativeSelect>
          </Field>
          {create.error ? (
            <p role="alert" className="text-[13px] text-danger">
              {(create.error as Error).message}
            </p>
          ) : null}
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" disabled={create.isPending || !selectedOrg}>
              {create.isPending ? "Creating…" : "Create project"}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
