"use client";

import { DiffEditor, loader } from "@monaco-editor/react";
import { useTheme } from "@/lib/theme";

// Self-hosted Monaco (copied to public/monaco by scripts/copy-monaco.mjs): no CDN at runtime.
loader.config({ paths: { vs: "/monaco/vs" } });

/** Read-only side-by-side diff of raw source. Imported lazily via next/dynamic. */
export default function MonacoDiff({ original, modified, path }: { original: string; modified: string; path: string }) {
  const { resolved } = useTheme();
  const language = /\.(tex|sty|cls)$/.test(path) ? "latex" : /\.bib$/.test(path) ? "bibtex" : /\.md$/.test(path) ? "markdown" : /\.json$/.test(path) ? "json" : "plaintext";
  return (
    <div className="h-[32rem]" data-testid="monaco-diff">
      <DiffEditor
        original={original}
        modified={modified}
        language={language}
        theme={resolved === "dark" ? "vs-dark" : "light"}
        options={{
          readOnly: true,
          originalEditable: false,
          renderSideBySide: true,
          minimap: { enabled: false },
          wordWrap: "on",
          diffWordWrap: "on",
          fontSize: 12,
          scrollBeyondLastLine: false,
          renderOverviewRuler: false,
        }}
      />
    </div>
  );
}
