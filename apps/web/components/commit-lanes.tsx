import type { LaneRow } from "@/lib/commit-graph";

const LANE_W = 14;
const X0 = 8;
const x = (lane: number) => X0 + lane * LANE_W;

/** One row of the commit graph; rows stack seamlessly at a fixed height. */
export function LaneCell({ row, width, height }: { row: LaneRow; width: number; height: number }) {
  const mid = height / 2;
  const w = X0 * 2 + (width - 1) * LANE_W;
  return (
    <svg width={w} height={height} className="block shrink-0" aria-hidden>
      {row.top.map((s, i) => (
        <path
          key={`t${i}`}
          d={s.from === s.to ? `M${x(s.from)} 0 V${s.from === row.lane ? mid : height}` : `M${x(s.from)} 0 C${x(s.from)} ${mid * 0.6} ${x(s.to)} ${mid * 0.4} ${x(s.to)} ${mid}`}
          stroke="var(--border-strong)"
          strokeWidth={1.5}
          fill="none"
        />
      ))}
      {row.bottom.map((s, i) => {
        const passthrough = s.from === s.to && s.from !== row.lane;
        if (passthrough) return null; // already drawn full-height by the top half
        return (
          <path
            key={`b${i}`}
            d={s.from === s.to ? `M${x(s.from)} ${mid} V${height}` : `M${x(s.from)} ${mid} C${x(s.from)} ${mid + mid * 0.6} ${x(s.to)} ${mid + mid * 0.4} ${x(s.to)} ${height}`}
            stroke="var(--border-strong)"
            strokeWidth={1.5}
            fill="none"
          />
        );
      })}
      <circle
        cx={x(row.lane)}
        cy={mid}
        r={row.isMerge ? 4.5 : 3.5}
        fill={row.isMerge ? "var(--bg)" : "var(--accent)"}
        stroke="var(--accent)"
        strokeWidth={row.isMerge ? 2 : 0}
      />
    </svg>
  );
}
