"use client";

import * as React from "react";

export function CopyCommand({ command }: { command: string }) {
  const [copied, setCopied] = React.useState(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(command);
      setCopied(true);
      setTimeout(() => setCopied(false), 1600);
    } catch {
      // clipboard unavailable (insecure context): the command stays selectable
    }
  }

  return (
    <div className="flex max-w-full items-center gap-3.5 rounded-[10px] border border-[#23272d] bg-[#0e1013] py-1.5 pr-1.5 pl-[18px] font-lp-mono text-sm text-lp-fg">
      <span className="text-lp-ghost" aria-hidden>
        $
      </span>
      <code className="overflow-x-auto whitespace-nowrap">{command}</code>
      <button
        type="button"
        onClick={copy}
        aria-label={copied ? "Copied" : "Copy install command"}
        className="min-h-10 cursor-pointer rounded-md border border-lp-line-strong bg-lp-chip px-3 text-xs text-lp-muted transition-colors hover:border-lp-faint hover:text-lp-fg"
      >
        {copied ? "copied" : "copy"}
      </button>
    </div>
  );
}
