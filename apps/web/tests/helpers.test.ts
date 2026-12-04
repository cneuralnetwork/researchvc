import { describe, expect, it } from "vitest";
import { SSEParser, parseSSE } from "@/lib/sse";
import { entityType, formatBytes, parseRef, shortHash, splitCitations } from "@/lib/format";
import { computeLanes } from "@/lib/commit-graph";
import { layoutGraph } from "@/lib/graph-layout";

describe("SSE parser", () => {
  it("parses events split across arbitrary chunk boundaries", () => {
    const p = new SSEParser();
    const out = [
      ...p.push('event: sources\ndata: [{"sid"'),
      ...p.push(':"S1"}]\n\nevent: delta\r\ndata: hel'),
      ...p.push("lo\n\n: comment\n\nevent: done\ndata: {}\n\n"),
    ];
    expect(out.map((e) => e.event)).toEqual(["sources", "delta", "done"]);
    expect(JSON.parse(out[0]!.data)).toEqual([{ sid: "S1" }]);
    expect(out[1]!.data).toBe("hello");
  });
  it("joins multi-line data and flushes an unterminated event", () => {
    expect(parseSSE("data: a\ndata: b\n\n")[0]!.data).toBe("a\nb");
    const p = new SSEParser();
    expect(p.push("event: error\ndata: boom")).toEqual([]);
    expect(p.flush()[0]).toMatchObject({ event: "error", data: "boom" });
  });
});

describe("format helpers", () => {
  it("formats refs, hashes, bytes and entity ids", () => {
    expect(parseRef("refs/heads/rebuttal/reviewer-2")).toEqual({ kind: "branch", name: "rebuttal/reviewer-2" });
    expect(parseRef("refs/releases/initial-submission").kind).toBe("release");
    expect(shortHash("abcdef0123456789")).toBe("abcdef01");
    expect(entityType("claim:8a28f8662b")).toBe("claim");
    expect(formatBytes(2048)).toMatch(/2(\.0)? ?KB|KiB/);
  });
  it("splits assistant citations", () => {
    expect(splitCitations("See [S1] and [S12].")).toEqual([
      { kind: "text", text: "See " }, { kind: "cite", sid: "S1" }, { kind: "text", text: " and " },
      { kind: "cite", sid: "S12" }, { kind: "text", text: "." },
    ]);
  });
});

describe("commit lanes", () => {
  it("places a merge and its two parents on distinct lanes", () => {
    const { rows, maxWidth } = computeLanes([
      { oid: "m", parents: ["a", "b"] },
      { oid: "b", parents: ["base"] },
      { oid: "a", parents: ["base"] },
      { oid: "base", parents: [] },
    ]);
    expect(rows[0]!.isMerge).toBe(true);
    expect(rows.find((r) => r.oid === "a")!.lane).not.toBe(rows.find((r) => r.oid === "b")!.lane);
    expect(maxWidth).toBeGreaterThanOrEqual(2);
    expect(rows.at(-1)!.lane).toBe(0);
  });
});

describe("graph layout", () => {
  it("is deterministic and puts each type in its own column", () => {
    const nodes = [
      { id: "run:a", type: "run", title: "a" }, { id: "run:b", type: "run", title: "b" },
      { id: "dataset:d", type: "dataset", title: "d" }, { id: "claim:c", type: "claim", title: "c" },
    ];
    const edges = [{ source: "run:a", target: "dataset:d" }, { source: "run:b", target: "claim:c" }];
    const p1 = layoutGraph(nodes, edges);
    const p2 = layoutGraph([...nodes].reverse(), edges);
    expect([...p1.entries()].sort()).toEqual([...p2.entries()].sort());
    expect(p1.get("run:a")!.x).toBe(p1.get("run:b")!.x);
    expect(p1.get("run:a")!.x).not.toBe(p1.get("dataset:d")!.x);
  });
});
