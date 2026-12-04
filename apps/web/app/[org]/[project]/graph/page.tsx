"use client";

import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Background,
  Controls,
  Handle,
  MarkerType,
  MiniMap,
  Position,
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
  type Edge,
  type Node,
  type NodeProps,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { ArrowDownToLine, ArrowUpFromLine, Check, Download, Route, RotateCcw, X } from "lucide-react";
import type { GraphEdge, GraphNode, MutationOp } from "@/lib/api";
import { useProject } from "@/lib/project-context";
import { layoutGraph } from "@/lib/graph-layout";
import { typeMeta, TYPE_ORDER } from "@/lib/entities";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input, NativeSelect } from "@/components/ui/input";
import { AiBadge, EmptyProjectNotice, ErrorState, LoadingState, PageHeader, StatusBadge, useDocumentTitle } from "@/components/common";
import { MutationDialog } from "@/components/mutation-dialog";
import { isApiError } from "@/lib/api";

type EntityNodeData = { node: GraphNode; dim: boolean; hit: boolean; center: boolean };
type FlowNode = Node<EntityNodeData, "entity">;
type FlowEdge = Edge<{ edge: GraphEdge }>;

function EntityNode({ data, selected }: NodeProps<FlowNode>) {
  const n = data.node;
  const meta = typeMeta(n.type);
  return (
    <div
      className={cn(
        "w-[200px] rounded-md border bg-elevated px-2 py-1.5 text-left shadow-sm transition-opacity",
        selected ? "border-accent ring-2 ring-accent/30" : data.center ? "border-accent" : "border-border",
        data.hit && "ring-2 ring-warning/60",
        data.dim && "opacity-30",
      )}
      data-testid="graph-node"
    >
      <Handle type="target" position={Position.Left} className="!size-1.5 !border-0 !bg-border-strong" />
      <div className="flex items-center gap-1.5 text-[10px] text-fg-subtle">
        <span className="inline-block size-2 rounded-full" style={{ background: meta.color }} aria-hidden />
        {meta.label}
        {n.version > 1 ? <span className="font-mono">v{n.version}</span> : null}
      </div>
      <div className="truncate text-[12px] leading-tight font-medium text-fg" title={n.title}>
        {n.title || n.id}
      </div>
      {n.status ? <div className="mt-0.5 truncate text-[10px] text-fg-muted">{n.status}</div> : null}
      <Handle type="source" position={Position.Right} className="!size-1.5 !border-0 !bg-border-strong" />
    </div>
  );
}

const nodeTypes = { entity: EntityNode };

const LIMITS = [100, 300, 600, 1000];

export default function GraphPage() {
  useDocumentTitle("Research graph");
  return (
    <ReactFlowProvider>
      <GraphExplorer />
    </ReactFlowProvider>
  );
}

function GraphExplorer() {
  const { api, rev, revKey, inspect, can } = useProject();
  const flow = useReactFlow();
  const [limit, setLimit] = React.useState(300);
  const [hiddenTypes, setHiddenTypes] = React.useState<Set<string>>(new Set());
  const [hiddenEdgeTypes, setHiddenEdgeTypes] = React.useState<Set<string>>(new Set());
  const [showProposed, setShowProposed] = React.useState(true);
  const [search, setSearch] = React.useState("");
  const [selected, setSelected] = React.useState<string | null>(null);
  const [selectedEdge, setSelectedEdge] = React.useState<GraphEdge | null>(null);
  const [extra, setExtra] = React.useState<{ nodes: GraphNode[]; edges: GraphEdge[] }>({ nodes: [], edges: [] });
  const [focus, setFocus] = React.useState<{ center: string; ids: Set<string>; edgeKeys: Set<string>; label: string } | null>(null);
  const [review, setReview] = React.useState<{ edge: GraphEdge; status: "accepted" | "rejected" } | null>(null);
  const [expandError, setExpandError] = React.useState<string | null>(null);
  const [expanding, setExpanding] = React.useState(false);

  const q = useQuery({
    queryKey: ["p", api.base, "graph", revKey, limit],
    queryFn: () => api.graph({ rev, limit, include_proposed: true }),
  });

  // reset local expansions when the revision changes
  React.useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- reset view when switching revisions
    setExtra({ nodes: [], edges: [] });
    setFocus(null);
    setSelected(null);
    setSelectedEdge(null);
  }, [revKey]);

  const all = React.useMemo(() => {
    const nodes = new Map<string, GraphNode>();
    const edges = new Map<string, GraphEdge>();
    for (const n of q.data?.nodes ?? []) nodes.set(n.id, n);
    for (const n of extra.nodes) nodes.set(n.id, n);
    for (const e of q.data?.edges ?? []) edges.set(e.key, e);
    for (const e of extra.edges) edges.set(e.key, e);
    return { nodes: [...nodes.values()], edges: [...edges.values()] };
  }, [q.data, extra]);

  const nodeTypesPresent = React.useMemo(() => {
    const s = new Set(all.nodes.map((n) => n.type));
    return [...TYPE_ORDER.filter((t) => s.has(t)), ...[...s].filter((t) => !TYPE_ORDER.includes(t))];
  }, [all.nodes]);
  const edgeTypesPresent = React.useMemo(() => [...new Set(all.edges.map((e) => e.type))].sort(), [all.edges]);

  const visible = React.useMemo(() => {
    const nodes = all.nodes.filter((n) => !hiddenTypes.has(n.type));
    const ids = new Set(nodes.map((n) => n.id));
    const edges = all.edges.filter(
      (e) =>
        ids.has(e.source) &&
        ids.has(e.target) &&
        !hiddenEdgeTypes.has(e.type) &&
        (showProposed || e.review_status === "accepted"),
    );
    return { nodes, edges };
  }, [all, hiddenTypes, hiddenEdgeTypes, showProposed]);

  const positions = React.useMemo(() => layoutGraph(visible.nodes, visible.edges), [visible]);
  const ql = search.trim().toLowerCase();

  const rfNodes: FlowNode[] = React.useMemo(
    () =>
      visible.nodes.map((n) => {
        const hit = !!ql && (n.title.toLowerCase().includes(ql) || n.id.toLowerCase().includes(ql));
        const dim = (focus ? !focus.ids.has(n.id) : false) || (!!ql && !hit);
        return {
          id: n.id,
          type: "entity",
          position: positions.get(n.id) ?? { x: 0, y: 0 },
          data: { node: n, dim, hit, center: focus?.center === n.id },
          selected: n.id === selected,
          ariaLabel: `${typeMeta(n.type).label}: ${n.title}`,
        };
      }),
    [visible.nodes, positions, ql, focus, selected],
  );

  const rfEdges: FlowEdge[] = React.useMemo(
    () =>
      visible.edges.map((e) => {
        const proposed = e.review_status === "proposed";
        const rejected = e.review_status === "rejected";
        const onPath = focus?.edgeKeys.has(e.key);
        const dim = focus ? !onPath : false;
        const stroke = onPath ? "var(--accent)" : proposed ? "var(--ai)" : rejected ? "var(--danger)" : "var(--border-strong)";
        return {
          id: e.key,
          source: e.source,
          target: e.target,
          data: { edge: e },
          label: selectedEdge?.key === e.key || onPath ? e.type : undefined,
          animated: false,
          selected: selectedEdge?.key === e.key,
          markerEnd: { type: MarkerType.ArrowClosed, width: 14, height: 14, color: stroke },
          style: {
            stroke,
            strokeWidth: onPath ? 2 : 1.2,
            strokeDasharray: proposed ? "5 4" : rejected ? "2 3" : undefined,
            opacity: dim ? 0.15 : 1,
          },
        };
      }),
    [visible.edges, focus, selectedEdge],
  );

  const expand = async (direction: "dependencies" | "dependents" | "both", depth: number, asPath = false) => {
    if (!selected) return;
    setExpanding(true);
    setExpandError(null);
    try {
      const res = await api.neighborhood(selected, depth, direction, rev);
      setExtra((x) => ({ nodes: [...x.nodes, ...res.nodes], edges: [...x.edges, ...res.edges] }));
      const ids = new Set(res.nodes.map((n) => n.id));
      setFocus({
        center: selected,
        ids,
        edgeKeys: new Set(res.edges.filter((e) => ids.has(e.source) && ids.has(e.target)).map((e) => e.key)),
        label: asPath ? "evidence paths" : direction,
      });
      // make sure newly added types are visible
      setHiddenTypes((h) => {
        const n = new Set(h);
        res.nodes.forEach((x) => n.delete(x.type));
        return n;
      });
      setTimeout(() => void flow.fitView({ nodes: [...ids].map((id) => ({ id })), padding: 0.2, duration: 300 }), 50);
    } catch (e) {
      setExpandError(isApiError(e) ? e.message : (e as Error).message);
    } finally {
      setExpanding(false);
    }
  };

  const exportJson = () => {
    const blob = new Blob(
      [JSON.stringify({ rev: rev ?? "default", exported_at: new Date().toISOString(), nodes: visible.nodes, edges: visible.edges }, null, 2)],
      { type: "application/json" },
    );
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `research-graph-${rev ?? "head"}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const toggleSet = (set: Set<string>, v: string) => {
    const n = new Set(set);
    if (n.has(v)) n.delete(v);
    else n.add(v);
    return n;
  };

  if (q.isLoading) return <LoadingState rows={10} />;
  if (q.error) return <ErrorState error={q.error} retry={() => void q.refetch()} />;
  if (q.data && q.data.total_nodes === 0) {
    return (
      <div>
        <PageHeader title="Research graph" />
        <div className="rounded-lg border border-border">
          <EmptyProjectNotice />
        </div>
      </div>
    );
  }
  const selNode = all.nodes.find((n) => n.id === selected) ?? null;
  const proposedCount = all.edges.filter((e) => e.review_status === "proposed").length;

  const reviewOps: MutationOp[] | null = review ? [{ op: "set_edge_review", key: review.edge.key, status: review.status }] : null;

  return (
    <div className="flex h-[calc(100vh-5.5rem)] min-h-[480px] flex-col">
      <PageHeader
        title="Research graph"
        description="Provenance and evidence relationships between research entities. Click a node to inspect it; expand dependencies or dependents from the selection."
        meta={
          <>
            <span>
              {visible.nodes.length} of {q.data?.total_nodes ?? 0} nodes · {visible.edges.length} edges
            </span>
            {q.data?.truncated ? <Badge tone="warning">truncated to {limit} nodes</Badge> : null}
            {proposedCount ? <Badge tone="ai">{proposedCount} proposed edges awaiting review</Badge> : null}
            {rev ? <Badge tone="accent">historical: {rev.slice(0, 16)}</Badge> : null}
          </>
        }
        actions={
          <>
            <label htmlFor="graph-limit" className="text-xs text-fg-subtle">
              Node limit
            </label>
            <NativeSelect id="graph-limit" value={limit} onChange={(e) => setLimit(Number(e.target.value))} className="h-7 w-20 text-xs">
              {LIMITS.map((l) => (
                <option key={l} value={l}>
                  {l}
                </option>
              ))}
            </NativeSelect>
            <Button size="sm" onClick={exportJson}>
              <Download /> Export JSON
            </Button>
          </>
        }
      />
      <div className="mb-2 flex flex-wrap items-center gap-x-3 gap-y-2">
        <Input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Highlight nodes…"
          aria-label="Highlight nodes matching text"
          className="h-7 w-56 text-xs"
        />
        <fieldset className="flex flex-wrap items-center gap-1">
          <legend className="sr-only">Node types</legend>
          {nodeTypesPresent.map((t) => (
            <button
              key={t}
              type="button"
              aria-pressed={!hiddenTypes.has(t)}
              onClick={() => setHiddenTypes((h) => toggleSet(h, t))}
              className={cn(
                "inline-flex items-center gap-1 rounded border px-1.5 py-0.5 text-[11px]",
                hiddenTypes.has(t) ? "border-border text-fg-subtle line-through" : "border-border-strong bg-subtle text-fg",
              )}
            >
              <span className="size-1.5 rounded-full" style={{ background: typeMeta(t).color }} aria-hidden />
              {typeMeta(t).plural}
            </button>
          ))}
        </fieldset>
        <details className="relative">
          <summary className="cursor-pointer rounded border border-border px-1.5 py-0.5 text-[11px] text-fg-muted">
            Edge types ({edgeTypesPresent.length - hiddenEdgeTypes.size}/{edgeTypesPresent.length})
          </summary>
          <div className="absolute z-20 mt-1 w-56 space-y-1 rounded-md border border-border bg-elevated p-2 shadow-pop">
            {edgeTypesPresent.map((t) => (
              <label key={t} className="flex items-center gap-1.5 font-mono text-[11px]">
                <input type="checkbox" checked={!hiddenEdgeTypes.has(t)} onChange={() => setHiddenEdgeTypes((h) => toggleSet(h, t))} />
                {t}
              </label>
            ))}
            <label className="flex items-center gap-1.5 border-t border-border pt-1 text-[11px]">
              <input type="checkbox" checked={showProposed} onChange={(e) => setShowProposed(e.target.checked)} />
              Show proposed / rejected edges
            </label>
          </div>
        </details>
        {focus ? (
          <Button size="sm" variant="ghost" onClick={() => setFocus(null)}>
            <RotateCcw /> Clear focus ({focus.label})
          </Button>
        ) : null}
      </div>

      <div className="relative flex min-h-0 flex-1 overflow-hidden rounded-lg border border-border">
        <div className="rvc-flow min-w-0 flex-1" data-testid="graph-canvas">
          <ReactFlow
            nodes={rfNodes}
            edges={rfEdges}
            nodeTypes={nodeTypes}
            fitView
            minZoom={0.1}
            maxZoom={2}
            nodesDraggable={false}
            nodesConnectable={false}
            edgesFocusable
            onlyRenderVisibleElements
            proOptions={{ hideAttribution: true }}
            onNodeClick={(_, n) => {
              setSelected(n.id);
              setSelectedEdge(null);
              inspect(n.id);
            }}
            onEdgeClick={(_, e) => {
              setSelectedEdge((e as FlowEdge).data?.edge ?? null);
            }}
            onPaneClick={() => {
              setSelected(null);
              setSelectedEdge(null);
            }}
          >
            <Background gap={16} size={1} />
            <Controls showInteractive={false} />
            <MiniMap pannable zoomable nodeColor={(n) => typeMeta((n as FlowNode).data.node.type).color} />
          </ReactFlow>
        </div>

        {selNode || selectedEdge ? (
          <div className="absolute top-2 left-2 z-10 w-80 rounded-lg border border-border bg-elevated p-3 shadow-pop">
            {selectedEdge ? (
              <EdgePanel
                edge={selectedEdge}
                canReview={can("researcher")}
                onClose={() => setSelectedEdge(null)}
                onReview={(status) => setReview({ edge: selectedEdge, status })}
              />
            ) : selNode ? (
              <div className="space-y-2">
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <div className="text-[11px] text-fg-subtle">{typeMeta(selNode.type).label}</div>
                    <div className="truncate text-[13px] font-medium">{selNode.title}</div>
                  </div>
                  <button type="button" className="rounded p-0.5 text-fg-subtle hover:bg-hover" aria-label="Clear selection" onClick={() => setSelected(null)}>
                    <X className="size-3.5" />
                  </button>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  <Button size="sm" disabled={expanding} onClick={() => void expand("dependencies", 2)}>
                    <ArrowUpFromLine /> Dependencies
                  </Button>
                  <Button size="sm" disabled={expanding} onClick={() => void expand("dependents", 2)}>
                    <ArrowDownToLine /> Dependents
                  </Button>
                  {selNode.type === "claim" ? (
                    <Button size="sm" variant="primary" disabled={expanding} onClick={() => void expand("dependencies", 4, true)}>
                      <Route /> Evidence paths
                    </Button>
                  ) : null}
                </div>
                {expandError ? <p className="text-xs text-danger">{expandError}</p> : null}
                <p className="text-[11px] text-fg-subtle">Details are shown in the inspector panel.</p>
              </div>
            ) : null}
          </div>
        ) : null}
      </div>
      <MutationDialog
        open={!!review}
        onOpenChange={(o) => !o && setReview(null)}
        title={review?.status === "accepted" ? "Approve proposed edge" : "Reject proposed edge"}
        ops={reviewOps}
        defaultMessage={review ? `${review.status === "accepted" ? "Approve" : "Reject"} ${review.edge.type} ${review.edge.source} → ${review.edge.target}` : ""}
        onApplied={() => {
          setSelectedEdge(null);
          setExtra({ nodes: [], edges: [] });
        }}
      />
    </div>
  );
}

function EdgePanel({
  edge,
  canReview,
  onClose,
  onReview,
}: {
  edge: GraphEdge;
  canReview: boolean;
  onClose: () => void;
  onReview: (s: "accepted" | "rejected") => void;
}) {
  const machine = edge.origin !== "declared" || !!edge.model;
  return (
    <div className="space-y-2 text-[12px]" data-testid="edge-panel">
      <div className="flex items-start justify-between gap-2">
        <div>
          <div className="font-mono text-[11px] text-fg-subtle">{edge.type}</div>
          <div className="break-all">
            <span className="font-mono">{edge.source}</span> → <span className="font-mono">{edge.target}</span>
          </div>
        </div>
        <button type="button" className="rounded p-0.5 text-fg-subtle hover:bg-hover" aria-label="Close edge details" onClick={onClose}>
          <X className="size-3.5" />
        </button>
      </div>
      <div className="flex flex-wrap items-center gap-1.5">
        <StatusBadge status={edge.review_status} />
        <Badge tone="outline">origin: {edge.origin}</Badge>
        {machine ? <AiBadge model={edge.model} /> : null}
        {edge.confidence !== null ? <Badge tone="outline">confidence {edge.confidence}</Badge> : null}
      </div>
      {edge.note ? <p className="text-fg-muted">{edge.note}</p> : null}
      {edge.review_status === "proposed" ? (
        canReview ? (
          <div className="flex gap-1.5 border-t border-border pt-2">
            <Button size="sm" variant="primary" onClick={() => onReview("accepted")}>
              <Check /> Approve
            </Button>
            <Button size="sm" variant="danger-outline" onClick={() => onReview("rejected")}>
              <X /> Reject
            </Button>
          </div>
        ) : (
          <p className="text-fg-subtle">Reviewing proposed edges requires the researcher role.</p>
        )
      ) : null}
    </div>
  );
}
