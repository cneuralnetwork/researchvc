"use client";

import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { MetricPoint } from "@/lib/api";
import { formatMetric } from "@/lib/format";

/** Single-series line chart for a run metric (x = step). Loaded lazily by the run page. */
export default function MetricChart({ name, points }: { name: string; points: MetricPoint[] }) {
  const data = points.map((p, i) => ({ step: p.step ?? i + 1, value: p.value }));
  return (
    <figure className="rounded-md border border-border p-2" aria-label={`${name} by step`}>
      <figcaption className="mb-1 font-mono text-[12px] text-fg-muted">{name}</figcaption>
      <div className="h-48">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 6, right: 12, bottom: 4, left: 0 }}>
            <CartesianGrid stroke="var(--border)" strokeDasharray="2 3" vertical={false} />
            <XAxis dataKey="step" tick={{ fontSize: 11, fill: "var(--fg-subtle)" }} stroke="var(--border-strong)" tickLine={false} />
            <YAxis
              tick={{ fontSize: 11, fill: "var(--fg-subtle)" }}
              stroke="var(--border-strong)"
              tickLine={false}
              width={48}
              tickFormatter={(v: number) => formatMetric(v, 3)}
              domain={["auto", "auto"]}
            />
            <Tooltip
              contentStyle={{ background: "var(--bg-elevated)", border: "1px solid var(--border)", borderRadius: 6, fontSize: 12 }}
              labelStyle={{ color: "var(--fg-muted)" }}
              itemStyle={{ color: "var(--fg)" }}
              labelFormatter={(l) => `step ${String(l)}`}
              formatter={(v) => [formatMetric(typeof v === "number" ? v : Number(v)), name]}
            />
            <Line type="monotone" dataKey="value" stroke="var(--accent)" strokeWidth={1.75} dot={{ r: 2 }} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </figure>
  );
}
