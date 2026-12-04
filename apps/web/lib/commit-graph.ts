/**
 * Lane assignment for drawing a commit graph next to a newest-first commit list.
 * Pure function; each row says where the commit dot sits and which lane segments to draw
 * in the top half (from the row above into the dot) and bottom half (from the dot down).
 */

export interface LaneInput {
  oid: string;
  parents: string[];
}

export interface LaneSegment {
  from: number;
  to: number;
}

export interface LaneRow {
  oid: string;
  lane: number;
  /** segments from the top edge of the row (lane `from`) to the middle (lane `to`) */
  top: LaneSegment[];
  /** segments from the middle (lane `from`) to the bottom edge (lane `to`) */
  bottom: LaneSegment[];
  width: number;
  isMerge: boolean;
}

export function computeLanes(commits: LaneInput[]): { rows: LaneRow[]; maxWidth: number } {
  const lanes: (string | null)[] = [];
  const rows: LaneRow[] = [];
  let maxWidth = 1;

  const firstFree = () => {
    const i = lanes.indexOf(null);
    if (i !== -1) return i;
    lanes.push(null);
    return lanes.length - 1;
  };

  for (const c of commits) {
    const top: LaneSegment[] = [];
    const bottom: LaneSegment[] = [];
    // lanes waiting for this commit
    const waiting: number[] = [];
    lanes.forEach((o, i) => {
      if (o === c.oid) waiting.push(i);
    });
    const lane = waiting.length > 0 ? (waiting[0] as number) : firstFree();
    // pass-through lanes and lanes converging into this commit
    lanes.forEach((o, i) => {
      if (o === null) return;
      if (o === c.oid) top.push({ from: i, to: lane });
      else top.push({ from: i, to: i });
    });
    for (const i of waiting) lanes[i] = null;
    lanes[lane] = null;

    // continue pass-through lanes to the bottom
    lanes.forEach((o, i) => {
      if (o !== null) bottom.push({ from: i, to: i });
    });

    c.parents.forEach((p, idx) => {
      const existing = lanes.indexOf(p);
      // The first parent stays on this commit's lane even if another lane already awaits it;
      // both lanes then converge on the parent's row (into the lowest waiting lane).
      const keepOwnLane = idx === 0 && lanes[lane] === null;
      if (existing !== -1 && !keepOwnLane) {
        bottom.push({ from: lane, to: existing });
        return;
      }
      const target = idx === 0 && lanes[lane] === null ? lane : firstFree();
      lanes[target] = p;
      bottom.push({ from: lane, to: target });
    });

    // trim trailing empty lanes
    while (lanes.length > 0 && lanes[lanes.length - 1] === null) lanes.pop();
    const width = Math.max(lane + 1, ...top.map((s) => Math.max(s.from, s.to) + 1), ...bottom.map((s) => Math.max(s.from, s.to) + 1));
    maxWidth = Math.max(maxWidth, width);
    rows.push({ oid: c.oid, lane, top, bottom, width, isMerge: c.parents.length > 1 });
  }
  return { rows, maxWidth };
}
