"use client";
import { useState } from "react";

interface CodePreviewProps {
  files: Record<string, string>;
}

export function CodePreview({ files }: CodePreviewProps) {
  const fileNames = Object.keys(files);
  const [selected, setSelected] = useState(fileNames[0] ?? "");

  if (fileNames.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">No LookML files found.</p>
    );
  }

  return (
    <div className="flex h-[520px] rounded border overflow-hidden">
      <aside className="w-52 shrink-0 border-r bg-muted/30 overflow-y-auto">
        <ul className="py-1">
          {fileNames.map((name) => {
            const short = name.split("/").pop() ?? name;
            return (
              <li key={name}>
                <button
                  onClick={() => setSelected(name)}
                  className={`w-full text-left px-3 py-1.5 text-xs truncate hover:bg-accent ${
                    selected === name
                      ? "bg-accent font-medium"
                      : "text-muted-foreground"
                  }`}
                  title={name}
                >
                  {short}
                </button>
              </li>
            );
          })}
        </ul>
      </aside>
      <main className="flex-1 overflow-auto bg-zinc-950 p-4">
        <pre className="text-xs text-green-300 font-mono whitespace-pre-wrap break-all">
          {files[selected] ?? ""}
        </pre>
      </main>
    </div>
  );
}
