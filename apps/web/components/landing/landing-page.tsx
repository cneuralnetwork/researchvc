import Link from "next/link";
import { Logo } from "@/components/shell/sidebar";
import { cn } from "@/lib/utils";
import { CopyCommand } from "./copy-command";
import { landingFontVars } from "./fonts";
import { WorkspacePreview } from "./workspace-preview";

// Public docs site and source repository are deployment-specific (both default to unset,
// in which case the links that need them are not shown).
const DOCS_URL = process.env.NEXT_PUBLIC_RVC_DOCS_URL?.replace(/\/$/, "");
const REPO_URL = process.env.NEXT_PUBLIC_RVC_REPO_URL;

function docs(path = ""): string | undefined {
  return DOCS_URL ? `${DOCS_URL}/${path}` : undefined;
}

const container = "mx-auto max-w-[1280px] px-6";
const pillPrimary =
  "inline-flex items-center rounded-full bg-lp-accent px-6 py-4 text-base font-semibold text-lp-bg transition-[filter] hover:brightness-110";
const pillSecondary =
  "inline-flex items-center rounded-full border border-lp-line-strong bg-[#0e1013] px-6 py-[15px] text-base font-medium text-lp-fg transition-colors hover:border-lp-faint";

function Serif({ children, className }: { children: React.ReactNode; className?: string }) {
  return <span className={cn("font-lp-serif font-normal tracking-[-0.01em] italic", className)}>{children}</span>;
}

function Eyebrow({ children }: { children: React.ReactNode }) {
  return <div className="font-lp-mono text-xs tracking-[0.06em] text-lp-accent">{children}</div>;
}

function H2({ children, className }: { children: React.ReactNode; className?: string }) {
  return (
    <h2
      className={cn(
        "m-0 font-lp-display text-[clamp(36px,5vw,68px)] leading-none font-semibold tracking-[-0.045em]",
        className,
      )}
    >
      {children}
    </h2>
  );
}

function SmartLink({ href, className, children }: { href: string; className?: string; children: React.ReactNode }) {
  if (href.startsWith("/") || href.startsWith("#")) {
    return (
      <Link href={href} className={className}>
        {children}
      </Link>
    );
  }
  return (
    <a href={href} className={className} rel="noreferrer">
      {children}
    </a>
  );
}

function WindowDots() {
  return (
    <div className="flex gap-[7px]" aria-hidden>
      {[0, 1, 2].map((i) => (
        <span key={i} className="size-[11px] rounded-full bg-[#23272d]" />
      ))}
    </div>
  );
}

/* ---------------------------------------------------------------- header */

function Header() {
  const nav: [string, string][] = [
    ["Product", "#product"],
    ["Audit", "#audit"],
    ["Workflow", "#workflow"],
    ["Self-host", "#selfhost"],
  ];
  const docsHref = docs();
  if (docsHref) nav.push(["Docs", docsHref]);
  return (
    <>
      <div className="border-b border-lp-line px-4 py-2.5 text-center font-lp-mono text-xs tracking-[0.02em] text-lp-subtle">
        <span className="text-lp-accent" aria-hidden>
          ●
        </span>
        &nbsp; Early software. What works, what’s tested and what’s missing is documented in the open.
      </div>
      <header className="border-b border-lp-line">
        <nav aria-label="Main" className={cn(container, "flex flex-wrap items-center justify-between gap-x-6 gap-y-3 py-3.5")}>
          <Link href="/" className="flex items-center gap-2.5 py-2 font-lp-display text-lg font-semibold tracking-[-0.02em]">
            <Logo className="size-6 text-lp-accent" />
            ResearchVC
          </Link>
          <div className="hidden items-center gap-7 text-sm md:flex">
            {nav.map(([label, href]) => (
              <SmartLink key={label} href={href} className="py-3 text-lp-muted transition-colors hover:text-lp-fg">
                {label}
              </SmartLink>
            ))}
          </div>
          <div className="flex items-center gap-2.5">
            <Link
              href="/login"
              className="rounded-full border border-lp-line-strong px-4 py-3 text-sm text-lp-fg transition-colors hover:border-lp-faint"
            >
              Sign in
            </Link>
            <Link
              href="/projects"
              className="rounded-full bg-lp-accent px-[18px] py-3 text-sm font-semibold text-lp-bg transition-[filter] hover:brightness-110"
            >
              Open workspace
            </Link>
          </div>
        </nav>
      </header>
    </>
  );
}

/* ---------------------------------------------------------------- hero */

function Hero() {
  return (
    <section className="lp-dots border-b border-lp-line">
      <div className={cn(container, "flex flex-col items-center gap-7 pt-24 text-center")}>
        <div className="inline-flex flex-wrap items-center justify-center gap-2 rounded-full border border-[#23272d] bg-[#0e1013] py-1.5 pr-2 pl-3.5 font-lp-mono text-xs text-lp-muted">
          <span>Version control for scientific research</span>
          <span className="rounded-full border border-[#23272d] bg-lp-chip px-2.5 py-[3px] text-lp-fg">
            local-first · Git-compatible
          </span>
        </div>
        <h1 className="m-0 max-w-[1100px] font-lp-display text-[clamp(48px,8.2vw,116px)] leading-[0.94] font-semibold tracking-[-0.055em]">
          Your paper says 71.2.
          <br />
          <span className="text-[#5d636c]">Your run says</span>{" "}
          <Serif className="text-[1.08em] tracking-[-0.03em] text-lp-accent">73.8.</Serif>
        </h1>
        <p className="m-0 max-w-[640px] text-[clamp(17px,1.6vw,20px)] leading-[1.55] text-lp-muted">
          Git tracks files. ResearchVC tracks the research — runs and their provenance, datasets, manuscripts,
          claims and the evidence linking them — as immutable, branchable history. Then it tells you when they stop
          agreeing.
        </p>
        <div className="flex flex-wrap justify-center gap-3">
          <SmartLink href={docs("quickstart/") ?? "#workflow"} className={pillPrimary}>
            Start in five commands
          </SmartLink>
          <Link href="#product" className={pillSecondary}>
            Tour the workspace
          </Link>
        </div>
        <CopyCommand command="uv sync && rvc init" />
        <div id="product" className="mt-12 w-full scroll-mt-6">
          <WorkspacePreview />
        </div>
      </div>
    </section>
  );
}

function Integrations() {
  return (
    <section className="border-b border-lp-line">
      <div className={cn(container, "flex flex-wrap items-center justify-between gap-x-10 gap-y-4 py-7")}>
        <div className="font-lp-mono text-xs tracking-[0.04em] text-lp-faint">WORKS ALONGSIDE</div>
        <ul className="m-0 flex list-none flex-wrap gap-x-11 gap-y-3 p-0 font-lp-display text-[19px] font-semibold tracking-[-0.02em] text-[#5d636c]">
          {["Git", "GitHub", "Hugging Face", "Weights & Biases", "MLflow", "DVC", "Jupyter"].map((n) => (
            <li key={n}>{n}</li>
          ))}
        </ul>
      </div>
    </section>
  );
}

/* ---------------------------------------------------------------- git vs rvc */

function DiffComparison() {
  return (
    <section className="border-b border-lp-line">
      <div className={cn(container, "flex flex-col gap-14 py-[120px]")}>
        <div className="flex flex-wrap items-end justify-between gap-x-20 gap-y-6">
          <H2 className="min-w-0 flex-[1_1_560px]">
            Same change.
            <br />
            <Serif className="text-lp-subtle">Two very different</Serif> diffs.
          </H2>
          <p className="m-0 min-w-0 flex-[1_1_320px] text-[17px] leading-relaxed text-lp-subtle">
            You re-ran training on a corrected eval set. Git sees bytes. ResearchVC sees what it means for your
            results.
          </p>
        </div>
        <div className="flex flex-wrap gap-4">
          <figure className="m-0 min-w-0 flex-[1_1_420px] overflow-hidden rounded-2xl border border-lp-line bg-lp-panel">
            <figcaption className="flex justify-between border-b border-lp-line px-5 py-3.5 font-lp-mono text-xs text-lp-faint">
              <span>git diff --stat</span>
              <span>files</span>
            </figcaption>
            <pre className="m-0 overflow-x-auto px-5 py-6 font-lp-mono text-sm leading-loose text-lp-faint">
              <span className="text-lp-muted">train.py</span>
              {"             | 2 +-\n"}
              <span className="text-lp-muted">data/eval.jsonl</span>
              {"      | Bin 4.1K → 4.3K\n"}
              <span className="text-lp-muted">outputs/metrics.json</span>
              {" | 2 +-\n\n"}
              <span className="text-lp-ghost">{"3 files changed\n— which number in the paper moved? —"}</span>
            </pre>
          </figure>
          <figure className="m-0 min-w-0 flex-[1_1_420px] overflow-hidden rounded-2xl border border-[#2e3a12] bg-[#0c0f0a]">
            <figcaption className="flex justify-between border-b border-[#1e260c] px-5 py-3.5 font-lp-mono text-xs text-lp-accent">
              <span>rvc diff HEAD~1 HEAD --semantic</span>
              <span>research state</span>
            </figcaption>
            <div className="overflow-x-auto px-5 py-6 font-lp-mono text-sm leading-loose text-lp-muted">
              <div>
                <span className="text-lp-accent">dataset</span> eval v1 → v2 ·{" "}
                <span className="text-lp-fg">records changed, keyed by id</span>
              </div>
              <div>
                <span className="text-lp-accent">run</span> baseline · accuracy <span className="text-lp-fg">0.738</span>
              </div>
              <div>
                <span className="text-lp-accent">split</span> train ∩ test overlap · <span className="text-lp-fg">checked</span>
              </div>
              <div>
                <span className="text-lp-stale">claim</span> “reaches 71.2%” → <span className="text-lp-stale">stale</span>
              </div>
              <div className="mt-3 text-lp-faint">impact: 1 manuscript sentence needs a new version</div>
            </div>
          </figure>
        </div>
      </div>
    </section>
  );
}

/* ---------------------------------------------------------------- feature bento */

function FeatureCard({
  command,
  title,
  body,
  children,
  className,
}: {
  command: string;
  title: string;
  body: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <article className={cn("flex flex-col gap-5 rounded-2xl border border-lp-line bg-lp-panel p-7", className)}>
      <div className="font-lp-mono text-[11px] text-lp-faint">{command}</div>
      <div aria-hidden className="rounded-[10px] border border-lp-line bg-lp-bg">
        {children}
      </div>
      <div className="mt-auto">
        <h3 className="m-0 mb-2 font-lp-display text-[22px] font-semibold tracking-[-0.02em]">{title}</h3>
        <p className="m-0 text-[15px] leading-relaxed text-lp-subtle">{body}</p>
      </div>
    </article>
  );
}

function KeyValueRows({ rows }: { rows: [string, string, string?][] }) {
  return (
    <div className="p-4 font-lp-mono text-xs leading-[2] text-lp-subtle">
      {rows.map(([k, v, tone]) => (
        <div key={k} className="flex justify-between gap-4">
          <span>{k}</span>
          <span className={tone ?? "text-lp-accent"}>{v}</span>
        </div>
      ))}
    </div>
  );
}

const audit: { level: "ERROR" | "WARN" | "INFO"; rule: string; detail: string }[] = [
  { level: "ERROR", rule: "stale-metric", detail: "paper/main.tex:2 · says 71.2, run reports 73.8" },
  { level: "WARN", rule: "outdated-dataset", detail: "evidence used eval v1; current is v2" },
  { level: "WARN", rule: "missing-evidence", detail: "quantitative claim with no bound run" },
  { level: "INFO", rule: "unresolved-review", detail: "reviewer comment without a rebuttal" },
];

function Features() {
  const rowsGrid = "grid grid-cols-[28px_48px_minmax(0,1fr)] px-3 py-2";
  return (
    <section id="audit" className="scroll-mt-6 border-b border-lp-line">
      <div className={cn(container, "flex flex-col gap-14 py-[120px]")}>
        <div className="flex max-w-[820px] flex-col gap-[18px]">
          <Eyebrow>[ 01 ] THE RESEARCH STATE</Eyebrow>
          <H2>
            Everything a result depends on, <Serif className="text-lp-subtle">versioned together.</Serif>
          </H2>
        </div>

        <div className="grid grid-cols-[repeat(auto-fit,minmax(min(340px,100%),1fr))] gap-4">
          <FeatureCard
            command="rvc run"
            title="Runs with full provenance"
            body="Wrap any command or use the Python SDK. Failed runs are kept as negative results, never thrown away."
          >
            <KeyValueRows
              rows={[
                ["command", "✓ captured"],
                ["git state", "✓ captured"],
                ["data versions · seeds", "✓ captured"],
                ["hardware · GPU", "✓ captured"],
                ["env (allowlisted)", "✓ captured"],
                ["logs", "secrets redacted", "text-lp-fg"],
              ]}
            />
          </FeatureCard>

          <FeatureCard
            command="rvc dataset diff eval"
            title="Datasets, record by record"
            body="Keyed diffs, schema, label and split stats, and train/test overlap detection."
          >
            <div className="overflow-hidden font-lp-mono text-xs">
              <div className={cn(rowsGrid, "border-b border-lp-line text-lp-ghost")}>
                <span />
                <span>id</span>
                <span>q</span>
              </div>
              <div className={cn(rowsGrid, "bg-[#1a0f0a] text-[#ff8a57]")}>
                <span>−</span>
                <span>7</span>
                <span>question 7 (dup)</span>
              </div>
              <div className={cn(rowsGrid, "bg-[#10140a] text-lp-accent")}>
                <span>+</span>
                <span>7</span>
                <span>question 7</span>
              </div>
              <div className={cn(rowsGrid, "text-lp-faint")}>
                <span />
                <span>8</span>
                <span>question 8</span>
              </div>
              <div className={cn(rowsGrid, "bg-[#10140a] text-lp-accent")}>
                <span>+</span>
                <span>20</span>
                <span>question 20</span>
              </div>
            </div>
          </FeatureCard>

          <FeatureCard
            command="rvc merge reward-norm"
            title="Branch research directions"
            body="Three-way merges understand configs, datasets and claims. Runs are append-only; a claim changed on both sides always conflicts."
          >
            <div className="relative h-[148px]">
              <div className="absolute top-11 right-6 left-6 h-0.5 bg-[#3a3f47]" />
              <div className="absolute top-11 left-[34%] h-[52px] w-0.5 bg-lp-accent" />
              <div className="absolute top-24 right-[30%] left-[34%] h-0.5 bg-lp-accent" />
              <div className="absolute top-11 right-[30%] h-[54px] w-0.5 bg-lp-accent" />
              <span className="absolute top-[38px] left-[18px] size-3.5 rounded-full bg-lp-fg" />
              <span className="absolute top-[38px] left-[calc(34%-6px)] size-3.5 rounded-full bg-lp-fg" />
              <span className="absolute top-[90px] left-1/2 size-3.5 rounded-full bg-lp-accent" />
              <span className="absolute top-[38px] right-[calc(30%-6px)] size-3.5 rounded-full border-2 border-lp-stale bg-lp-bg" />
              <span className="absolute top-3.5 left-[18px] font-lp-mono text-[10px] text-lp-faint">main</span>
              <span className="absolute top-[110px] left-[40%] font-lp-mono text-[10px] text-lp-accent">reward-norm</span>
              <span className="absolute top-3.5 right-3 font-lp-mono text-[10px] text-lp-stale">claim conflict</span>
            </div>
          </FeatureCard>

          {/* audit: full width */}
          <article className="col-span-full flex flex-wrap gap-8 rounded-2xl border border-lp-line bg-lp-panel p-7">
            <div className="flex min-w-0 flex-[1_1_320px] flex-col justify-between gap-3.5">
              <div className="font-lp-mono text-[11px] text-lp-faint">rvc audit</div>
              <div>
                <h3 className="m-0 mb-2.5 font-lp-display text-[clamp(26px,2.6vw,34px)] leading-[1.1] font-semibold tracking-[-0.03em]">
                  An audit that reads your paper the way a reviewer would.
                </h3>
                <p className="m-0 text-[15px] leading-relaxed text-lp-subtle">
                  Numeric comparisons are deterministic — the quoted value against the metric, at the precision you
                  printed. Heuristic and AI tiers run only when you ask, and are always labelled.
                </p>
              </div>
            </div>
            <div className="flex min-w-0 flex-[1.3_1_480px] flex-col gap-2">
              <ul className="m-0 flex list-none flex-col gap-2 p-0">
                {audit.map((f) => (
                  <li
                    key={f.rule}
                    className={cn(
                      "flex flex-wrap items-center justify-between gap-x-4 gap-y-2 rounded-[10px] border px-4 py-3.5 font-lp-mono text-[13px]",
                      f.level === "ERROR" ? "border-[#5a2812] bg-[#140c08]" : "border-lp-line",
                    )}
                  >
                    <span className="flex items-center gap-3">
                      <span
                        className={cn(
                          "font-semibold",
                          f.level === "ERROR" ? "text-lp-stale" : f.level === "WARN" ? "text-lp-warn" : "text-lp-subtle",
                        )}
                      >
                        {f.level}
                      </span>
                      <span className="text-lp-fg">{f.rule}</span>
                    </span>
                    <span className={f.level === "ERROR" ? "text-[#b07558]" : "text-lp-faint"}>{f.detail}</span>
                  </li>
                ))}
              </ul>
              <div className="mt-2 flex flex-wrap gap-2 font-lp-mono text-[11px]">
                <span className="rounded-full border border-lp-accent px-3 py-[5px] text-lp-accent">deterministic · always on</span>
                <span className="rounded-full border border-lp-line-strong px-3 py-[5px] text-lp-subtle">heuristic · opt-in</span>
                <span className="rounded-full border border-lp-line-strong px-3 py-[5px] text-lp-subtle">AI · opt-in, labelled</span>
              </div>
            </div>
          </article>

          <FeatureCard
            command="rvc release create acl-submission"
            title="Submissions and peer review"
            body="Freeze each submission. Link reviewer comments to rebuttals and to the changes they caused."
          >
            <ul className="m-0 flex list-none flex-col gap-3 p-4 font-lp-mono text-xs leading-relaxed">
              {[
                ["◆", "acl-submission", "immutable release · submission", true],
                ["◇", "review R2.3", "“report variance across seeds”", false],
                ["◇", "rebuttal → 3 new runs", "linked to the comment", false],
              ].map(([icon, title, sub, on]) => (
                <li key={String(title)} className="flex gap-3">
                  <span className={on ? "text-lp-accent" : "text-lp-subtle"}>{icon}</span>
                  <span>
                    <span className="text-lp-fg">{title}</span>
                    <br />
                    <span className="text-lp-faint">{sub}</span>
                  </span>
                </li>
              ))}
            </ul>
          </FeatureCard>

          <FeatureCard
            command="rvc reproduce run:baseline"
            title="Reproducibility reports"
            body="See exactly what would differ before you re-run, then compare the results side by side."
          >
            <KeyValueRows
              rows={[
                ["code", "same commit"],
                ["data", "same version"],
                ["environment", "1 package differs", "text-lp-warn"],
                ["re-run", "compared metric by metric", "text-lp-fg"],
              ]}
            />
          </FeatureCard>

          <FeatureCard
            command="rvc ask"
            title="Ask your research history"
            body="Hybrid retrieval with validated citations. Bring your own provider, or run it locally with Ollama."
          >
            <div className="flex flex-col gap-3 p-4 text-[13px] leading-relaxed">
              <div className="font-lp-mono text-lp-fg">› Which experiments failed?</div>
              <div className="text-lp-muted">
                One run failed:{" "}
                <code className="rounded bg-lp-chip px-1.5 py-px font-lp-mono text-xs text-lp-fg">run:reward-norm</code>{" "}
                — kept as a negative result for the reward-normalization hypothesis.
              </div>
              <div className="font-lp-mono text-[10px] text-lp-faint">AI · cited · answers only from your history</div>
            </div>
          </FeatureCard>
        </div>
      </div>
    </section>
  );
}

/* ---------------------------------------------------------------- principles */

const principles: [string, string][] = [
  ["Immutable history", "Content-addressed objects. Corrections are new versions — nothing is rewritten."],
  ["Local-first", "The CLI and engine need no server, no network and no model. Sync when you choose."],
  [
    "Proposed, not asserted",
    "Inferred links are stored separately, marked proposed, and record the model and prompt version.",
  ],
  [
    "Private by default",
    "Allowlisted environment capture, redacted logs, and external providers only on explicit opt-in.",
  ],
];

function Principles() {
  return (
    <section className="lp-grid border-b border-lp-line">
      <div className={cn(container, "flex flex-col gap-[72px] py-[140px]")}>
        <Eyebrow>[ 02 ] PRINCIPLES</Eyebrow>
        <h2 className="m-0 max-w-[1120px] font-lp-display text-[clamp(44px,7.4vw,108px)] leading-[0.96] font-semibold tracking-[-0.055em]">
          AI interprets.
          <br />
          <Serif className="text-lp-accent">It never decides</Serif>
          <br />
          <span className="text-[#5d636c]">what history contains.</span>
        </h2>
        <ol className="m-0 grid list-none grid-cols-[repeat(auto-fit,minmax(240px,1fr))] border-t border-[#23272d] p-0">
          {principles.map(([title, body], i) => (
            <li key={title} className="flex flex-col gap-2.5 pt-7 pr-7">
              <span className="font-lp-mono text-xs text-lp-faint">{String(i + 1).padStart(2, "0")}</span>
              <h3 className="m-0 font-lp-display text-xl font-semibold tracking-[-0.02em]">{title}</h3>
              <p className="m-0 text-[15px] leading-relaxed text-lp-subtle">{body}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}

/* ---------------------------------------------------------------- workflow */

const steps: [string, string][] = [
  ["Initialise", "in a new folder or an existing Git repo."],
  ["Track the dataset", "keyed, so diffs show rows."],
  ["Run and commit", "provenance captured automatically."],
  ["Bind the claim", "sentence, run, metric, value."],
  ["Audit", "and catch it before reviewers do."],
];

function Prompt({ n, children }: { n?: string; children: React.ReactNode }) {
  return (
    <div>
      <span className="inline-block w-9 text-lp-ghost">{n}</span>
      <span className="text-lp-accent">$</span> {children}
    </div>
  );
}

function Output({ children }: { children: string }) {
  return <div className="pl-9 text-lp-faint">{`  ${children}`}</div>;
}

function Workflow() {
  return (
    <section id="workflow" className="scroll-mt-6 border-b border-lp-line">
      <div className={cn(container, "flex flex-wrap gap-x-16 gap-y-14 py-[120px]")}>
        <div className="flex min-w-0 flex-[1_1_380px] flex-col gap-7">
          <Eyebrow>[ 03 ] QUICKSTART</Eyebrow>
          <H2 className="text-[clamp(36px,4.4vw,60px)]">
            From <Serif className="text-lp-subtle">rvc init</Serif> to a checked paper in five commands.
          </H2>
          <ol className="m-0 list-none p-0">
            {steps.map(([title, body], i) => (
              <li
                key={title}
                className={cn("flex gap-5 border-t border-lp-line py-[18px] text-base", i === steps.length - 1 && "border-b")}
              >
                <span
                  className={cn(
                    "pt-[3px] font-lp-mono text-xs",
                    i === steps.length - 1 ? "text-lp-accent" : "text-lp-faint",
                  )}
                >
                  {String(i + 1).padStart(2, "0")}
                </span>
                <span>
                  <span className="font-semibold">{title}</span> <span className="text-lp-subtle">— {body}</span>
                </span>
              </li>
            ))}
          </ol>
          {docs("quickstart/") && (
            <a href={docs("quickstart/")} className={cn(pillSecondary, "self-start")}>
              Full quickstart →
            </a>
          )}
        </div>
        <figure className="m-0 min-w-0 flex-[1.25_1_520px] self-start overflow-hidden rounded-2xl border border-[#23272d] bg-lp-panel">
          <figcaption className="flex items-center justify-between border-b border-lp-line px-4 py-3">
            <WindowDots />
            <span className="font-lp-mono text-xs text-lp-faint">~/study</span>
            <span className="w-10" />
          </figcaption>
          <div className="overflow-x-auto p-6 font-lp-mono text-[13.5px] leading-[1.9] whitespace-pre text-lp-muted">
            <Prompt n="01">rvc init</Prompt>
            <Prompt n="02">rvc dataset add data/eval.jsonl --name eval --key id</Prompt>
            <Output>+ dataset:eval v1 · 20 records</Output>
            <Prompt n="03">rvc run --name baseline -d eval -- python train.py</Prompt>
            <Output>+ run:baseline · accuracy 0.738</Output>
            <Prompt>rvc commit -m &quot;Baseline on eval&quot;</Prompt>
            <Prompt n="04">rvc claim add &quot;Our method reaches 71.2% accuracy.&quot; \</Prompt>
            <div className="pl-9">{"    --source paper/main.tex:2 --evidence $RUN \\"}</div>
            <div className="pl-9">{"    --metric accuracy --value 71.2"}</div>
            <Prompt n="05">rvc audit</Prompt>
            <div className="mt-2.5 ml-9 inline-block border-l-2 border-lp-stale py-1.5 pl-3.5 whitespace-normal">
              <div>
                <span className="font-semibold text-lp-stale">error</span> <span className="text-lp-fg">stale-metric</span>{" "}
                <span className="text-lp-faint">paper/main.tex:2</span>
              </div>
              <div className="text-lp-fg">manuscript says 71.2 but the run reports 0.738 (73.8%)</div>
            </div>
          </div>
        </figure>
      </div>
    </section>
  );
}

/* ---------------------------------------------------------------- self-host */

const topology: { tag: string; title: string; meta: string; on?: boolean; link?: string }[] = [
  { tag: "YOU", title: "CLI · Python SDK", meta: "import researchvc as rvc", link: "→" },
  { tag: "LOCAL · OFFLINE", title: ".rvc repository", meta: "objects · refs · index", on: true, link: "push ⇄ pull" },
  { tag: "SELF-HOSTED", title: "API + worker", meta: "Postgres · S3 or disk", link: "→" },
  { tag: "TEAM", title: "Web workspace", meta: "graph · audit · reviews" },
];

function SelfHost() {
  return (
    <section id="selfhost" className="scroll-mt-6 border-b border-lp-line">
      <div className={cn(container, "flex flex-col gap-14 py-[120px]")}>
        <div className="flex flex-wrap items-end justify-between gap-x-20 gap-y-6">
          <div className="flex min-w-0 flex-[1_1_560px] flex-col gap-[18px]">
            <Eyebrow>[ 04 ] YOUR INFRASTRUCTURE</Eyebrow>
            <H2>
              Works alone. <Serif className="text-lp-subtle">Scales to the lab.</Serif>
            </H2>
          </div>
          <p className="m-0 min-w-0 flex-[1_1_320px] text-[17px] leading-relaxed text-lp-subtle">
            Push to your own server for sync, review, background audits and a shared web workspace. One{" "}
            <code className="font-lp-mono text-[15px] text-lp-fg">docker compose up</code>, no paid services.
          </p>
        </div>
        <div className="flex flex-wrap items-stretch gap-3">
          {topology.map((n) => (
            <div key={n.title} className="contents">
              <div
                className={cn(
                  "flex min-w-0 flex-[1_1_200px] flex-col gap-2 rounded-[14px] border p-[22px]",
                  n.on ? "border-lp-accent bg-[#0f120a]" : "border-[#23272d] bg-lp-panel",
                )}
              >
                <div className={cn("font-lp-mono text-[11px]", n.on ? "text-lp-accent" : "text-lp-faint")}>{n.tag}</div>
                <div className="font-lp-display text-xl font-semibold tracking-[-0.02em]">{n.title}</div>
                <div className="font-lp-mono text-xs text-lp-subtle">{n.meta}</div>
              </div>
              {n.link && (
                <div aria-hidden className="flex items-center justify-center px-1 font-lp-mono text-xs text-lp-ghost">
                  {n.link}
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

/* ---------------------------------------------------------------- CTA + footer */

function ClosingCta() {
  return (
    <section>
      <div className={cn(container, "flex flex-col items-center gap-7 pt-[140px] pb-[72px] text-center")}>
        <h2 className="m-0 max-w-[1000px] font-lp-display text-[clamp(44px,6.6vw,96px)] leading-[0.96] font-semibold tracking-[-0.055em]">
          Catch the stale number <Serif className="text-lp-accent">before your reviewers do.</Serif>
        </h2>
        <p className="m-0 max-w-[560px] text-lg leading-[1.55] text-lp-subtle">
          Install with uv, run the quickstart, and audit your first paper. Python 3.11+.
        </p>
        <div className="flex flex-wrap justify-center gap-3">
          <SmartLink href={docs("quickstart/") ?? "#workflow"} className={pillPrimary}>
            Read the quickstart
          </SmartLink>
          {REPO_URL ? (
            <a href={REPO_URL} rel="noreferrer" className={pillSecondary}>
              View on GitHub
            </a>
          ) : (
            <Link href="/login" className={pillSecondary}>
              Sign in to your workspace
            </Link>
          )}
        </div>
      </div>
    </section>
  );
}

function Footer() {
  const columns: [string, [string, string | undefined][]][] = [
    [
      "LEARN",
      [
        ["Quickstart", docs("quickstart/")],
        ["Concepts", docs("concepts/")],
        ["CLI reference", docs("reference/cli/")],
        ["Python SDK", docs("sdk/")],
      ],
    ],
    [
      "OPERATE",
      [
        ["Deployment", docs("deployment/")],
        ["Integrations", docs("integrations/")],
        ["Security", docs("security/")],
        ["AI privacy", docs("ai-privacy/")],
      ],
    ],
    [
      "WORKSPACE",
      [
        ["Sign in", "/login"],
        ["Create account", "/register"],
        ["Projects", "/projects"],
        ["Source", REPO_URL],
      ],
    ],
  ];
  return (
    <footer className="border-t border-lp-line">
      <div className={cn(container, "flex flex-wrap justify-between gap-10 pt-12")}>
        <div className="flex flex-[1_1_260px] flex-col gap-3">
          <div className="flex items-center gap-2.5 font-lp-display text-[17px] font-semibold">
            <Logo className="size-[22px] text-lp-accent" />
            ResearchVC
          </div>
          <p className="m-0 max-w-[300px] text-sm leading-relaxed text-lp-faint">
            Version control for scientific research. Deterministic, local-first, Git-compatible.
          </p>
        </div>
        <div className="flex flex-wrap gap-x-16 gap-y-8 text-sm">
          {columns.map(([heading, links]) => {
            const present = links.filter((l): l is [string, string] => Boolean(l[1]));
            if (!present.length) return null;
            return (
              <div key={heading} className="flex flex-col gap-1">
                <div className="pb-1.5 font-lp-mono text-[11px] text-lp-ghost">{heading}</div>
                {present.map(([label, href]) => (
                  <SmartLink key={label} href={href} className="py-1.5 text-lp-muted transition-colors hover:text-lp-fg">
                    {label}
                  </SmartLink>
                ))}
              </div>
            );
          })}
        </div>
      </div>
      <div
        aria-hidden
        className={cn(
          container,
          "overflow-hidden pt-10 font-lp-display text-[clamp(64px,16.5vw,236px)] leading-[0.8] font-semibold tracking-[-0.07em] whitespace-nowrap text-[#121418] select-none",
        )}
      >
        researchvc
      </div>
      <div
        className={cn(
          container,
          "flex flex-wrap justify-between gap-2 border-t border-lp-line pt-5 pb-7 font-lp-mono text-[11px] text-lp-ghost",
        )}
      >
        <span>Self-hosted ResearchVC</span>
        <span>Example data shown is illustrative.</span>
      </div>
    </footer>
  );
}

export function LandingPage() {
  return (
    <div
      className={cn(
        landingFontVars,
        "min-h-screen overflow-x-clip bg-lp-bg font-lp-sans text-base text-lp-fg antialiased selection:bg-lp-accent selection:text-lp-bg",
      )}
    >
      <Header />
      <main>
        <Hero />
        <Integrations />
        <DiffComparison />
        <Features />
        <Principles />
        <Workflow />
        <SelfHost />
        <ClosingCta />
      </main>
      <Footer />
    </div>
  );
}
