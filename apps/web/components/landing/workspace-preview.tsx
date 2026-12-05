import { cn } from "@/lib/utils";

// Static illustration of the web workspace (graph view + claim inspector). Decorative:
// the content mirrors the quickstart's stale-metric example and is hidden from screen
// readers, which get the summary in the hero copy instead.

const sidebar: { group: string; items: [string, string?][] }[] = [
  {
    group: "RESEARCH",
    items: [["Overview"], ["History"], ["Graph"], ["Experiments"], ["Datasets"], ["Claims", "1"], ["Manuscripts"]],
  },
  { group: "REVIEW", items: [["Audit", "1 error"], ["Releases"], ["Reviews"], ["Assistant"]] },
];

type NodeTone = "accent" | "stale" | "plain" | "ghost";

function GraphNode({
  kind,
  title,
  meta,
  tone = "plain",
  className,
}: {
  kind: string;
  title: string;
  meta?: string;
  tone?: NodeTone;
  className: string;
}) {
  return (
    <div
      className={cn(
        "absolute rounded-[10px] border px-3.5 py-3",
        tone === "accent" && "border-lp-accent bg-lp-raised shadow-[0_0_0_4px_rgb(198_244_50/0.08)]",
        tone === "stale" && "border-lp-stale bg-[#1a0f0a]",
        tone === "plain" && "border-lp-line-strong bg-lp-raised",
        tone === "ghost" && "border-dashed border-lp-line-strong bg-[#0e1013]",
        className,
      )}
    >
      <div
        className={cn(
          "font-lp-mono text-[10px] tracking-[0.06em]",
          tone === "accent" ? "text-lp-accent" : tone === "stale" ? "text-lp-stale" : "text-lp-subtle",
        )}
      >
        {kind}
      </div>
      <div className={cn("mt-1 text-sm font-semibold", tone === "ghost" ? "text-lp-muted" : "text-lp-fg")}>{title}</div>
      {meta && (
        <div className={cn("mt-1 font-lp-mono text-[11px]", tone === "stale" ? "text-[#b07558]" : "text-lp-faint")}>
          {meta}
        </div>
      )}
    </div>
  );
}

function Edge({ className }: { className: string }) {
  return <div className={cn("absolute bg-[#3a3f47]", className)} />;
}

function EdgeLabel({ children, className }: { children: string; className: string }) {
  return <div className={cn("absolute font-lp-mono text-[10px] text-lp-faint", className)}>{children}</div>;
}

function Dots() {
  return (
    <div className="flex gap-[7px]">
      {[0, 1, 2].map((i) => (
        <span key={i} className="size-[11px] rounded-full bg-[#23272d]" />
      ))}
    </div>
  );
}

export function WorkspacePreview() {
  return (
    <div aria-hidden className="w-full overflow-x-auto text-left">
      <div className="min-w-[1040px] overflow-hidden rounded-t-2xl border border-b-0 border-[#23272d] bg-lp-panel shadow-[0_-40px_120px_-40px_rgb(198_244_50/0.14)]">
        {/* window chrome */}
        <div className="flex items-center gap-4 border-b border-lp-line bg-[#0a0c0e] px-4 py-3">
          <Dots />
          <div className="flex flex-1 justify-center font-lp-mono">
            <span className="rounded-md border border-lp-line bg-lp-raised px-[60px] py-[5px] text-xs text-lp-faint">
              demo-lab / multilingual-qa / graph
            </span>
          </div>
          <span className="font-lp-mono text-[11px] text-lp-faint">⌘K</span>
        </div>

        <div className="flex min-h-[520px]">
          {/* sidebar */}
          <div className="flex w-[196px] shrink-0 flex-col gap-0.5 border-r border-lp-line px-2.5 py-4 text-[13px] text-lp-subtle">
            {sidebar.map(({ group, items }, gi) => (
              <div key={group} className="flex flex-col gap-0.5">
                <div
                  className={cn(
                    "px-2.5 pb-1.5 font-lp-mono text-[10px] tracking-[0.1em] text-lp-ghost",
                    gi === 0 ? "pt-1.5" : "pt-3.5",
                  )}
                >
                  {group}
                </div>
                {items.map(([label, badge]) => (
                  <div
                    key={label}
                    className={cn(
                      "flex justify-between rounded-md px-2.5 py-[7px]",
                      label === "Graph" && "bg-lp-chip text-lp-fg",
                    )}
                  >
                    <span>{label}</span>
                    {badge && <span className="font-lp-mono text-[11px] text-lp-stale">{badge}</span>}
                  </div>
                ))}
              </div>
            ))}
          </div>

          {/* graph canvas */}
          <div className="lp-dots-sm relative min-w-0 flex-1">
            <div className="absolute top-4 right-5 left-5 flex items-center justify-between">
              <div className="font-lp-mono text-xs text-lp-faint">
                main · 14 commits · <span className="text-lp-fg">impact of dataset:eval</span>
              </div>
              <div className="flex gap-1.5 font-lp-mono text-[11px]">
                <span className="rounded-md border border-[#23272d] px-2 py-1 text-lp-subtle">deterministic</span>
                <span className="rounded-md border border-[#23272d] px-2 py-1 text-lp-ghost">proposed</span>
              </div>
            </div>

            <Edge className="top-[118px] left-[25%] h-px w-[11%]" />
            <Edge className="top-[118px] left-[61%] h-px w-[9%] !bg-lp-stale" />
            <Edge className="top-[118px] left-[30.5%] h-[190px] w-px" />
            <Edge className="top-[308px] left-[30.5%] h-px w-[5.5%]" />
            <Edge className="top-[308px] left-[61%] h-px w-[9%] opacity-60" />
            <Edge className="top-[146px] left-[81%] h-[134px] w-px" />
            <EdgeLabel className="top-[98px] left-[26%]">USED_BY</EdgeLabel>
            <EdgeLabel className="top-[98px] left-[62%] !text-lp-stale">SUPPORTS</EdgeLabel>
            <EdgeLabel className="top-[288px] left-[62%]">TESTS</EdgeLabel>
            <EdgeLabel className="top-[206px] left-[82%]">APPEARS_IN</EdgeLabel>

            <GraphNode
              className="top-[88px] left-[4%] w-[21%]"
              tone="accent"
              kind="DATASET · v2"
              title="eval.jsonl"
              meta="20 records · key id"
            />
            <GraphNode
              className="top-[88px] left-[36%] w-[25%]"
              kind="RUN · succeeded"
              title="baseline"
              meta="accuracy 0.738 · seed 1"
            />
            <GraphNode
              className="top-[88px] left-[70%] w-[25%]"
              tone="stale"
              kind="CLAIM · STALE"
              title="“reaches 71.2% accuracy”"
              meta="quantitative · main.tex:2"
            />
            <GraphNode
              className="top-[278px] left-[36%] w-[25%]"
              tone="ghost"
              kind="RUN · failed (kept)"
              title="reward-norm"
              meta="negative result"
            />
            <GraphNode
              className="top-[278px] left-[70%] w-[25%]"
              kind="MANUSCRIPT"
              title="paper/main.tex"
              meta="§ Results"
            />
            <GraphNode
              className="top-[400px] left-[4%] w-[30%]"
              kind="HYPOTHESIS · open"
              title="Reward normalization improves accuracy"
            />
            <div className="absolute bottom-4 left-5 font-lp-mono text-[11px] text-lp-ghost">
              $ rvc graph impact dataset:eval → 3 dependents · 1 stale
            </div>
          </div>

          {/* inspector */}
          <div className="flex w-[300px] shrink-0 flex-col gap-4 border-l border-lp-line bg-[#0a0c0e] p-[18px]">
            <div className="flex items-center justify-between">
              <span className="font-lp-mono text-[11px] text-lp-faint">claim:reaches-71-2</span>
              <span className="rounded-full border border-[#5a2812] bg-[#1a0f0a] px-2.5 py-[3px] font-lp-mono text-[11px] text-lp-stale">
                ● stale-metric
              </span>
            </div>
            <p className="text-[15px] leading-normal text-lp-fg">
              “Our method reaches{" "}
              <span className="rounded-[3px] bg-[#3a1a0c] px-1 text-[#ff8a57] line-through">71.2%</span> accuracy.”
            </p>
            <div className="grid grid-cols-2 gap-2">
              <div className="rounded-lg border border-lp-line p-3">
                <div className="font-lp-mono text-[10px] text-lp-faint">QUOTED</div>
                <div className="mt-1 font-lp-display text-[28px] font-semibold tracking-[-0.03em] text-lp-subtle">71.2</div>
              </div>
              <div className="rounded-lg border border-[#2e3a12] bg-[#10140a] p-3">
                <div className="font-lp-mono text-[10px] text-lp-accent">EVIDENCE</div>
                <div className="mt-1 font-lp-display text-[28px] font-semibold tracking-[-0.03em] text-lp-accent">73.8</div>
              </div>
            </div>
            <dl className="border-t border-lp-line pt-3.5 font-lp-mono text-[11px] leading-[1.8] text-lp-subtle">
              {[
                ["evidence", "run:baseline"],
                ["metric", "accuracy × 100"],
                ["precision", "1 dp, as printed"],
                ["tier", "deterministic"],
              ].map(([k, v]) => (
                <div key={k} className="flex justify-between">
                  <dt>{k}</dt>
                  <dd className="text-lp-fg">{v}</dd>
                </div>
              ))}
            </dl>
            <div className="mt-auto flex gap-2 text-[13px]">
              <span className="flex-1 rounded-lg bg-lp-fg p-2.5 text-center font-semibold text-lp-bg">Open in manuscript</span>
              <span className="flex-1 rounded-lg border border-lp-line-strong p-2.5 text-center text-lp-fg">New version</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
