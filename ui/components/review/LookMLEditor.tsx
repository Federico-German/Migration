"use client";
import { useEffect, useRef } from "react";
import { EditorState } from "@codemirror/state";
import { EditorView, keymap, lineNumbers, highlightActiveLine } from "@codemirror/view";
import { defaultKeymap, history, historyKeymap } from "@codemirror/commands";
import { HighlightStyle, syntaxHighlighting } from "@codemirror/language";
import { tags } from "@lezer/highlight";
import { StreamLanguage } from "@codemirror/language";

const lookmlLanguage = StreamLanguage.define({
  name: "lookml",
  token(stream) {
    if (stream.match(/^\s*#.*/)) return "comment";
    if (
      stream.match(
        /\b(view|dimension|measure|dimension_group|filter|parameter|explore|join|set|access_filter)\b/
      )
    )
      return "keyword";
    if (
      stream.match(
        /\b(type|sql|label|description|primary_key|hidden|value_format_name|value_format|timeframes|datatype|tags|group_label|group_item_label|drill_fields|required_access_grants|sql_table_name|from|relationship|foreign_key)\b/
      )
    )
      return "keyword2";
    if (stream.match(/:\s*(yes|no|true|false)\b/)) return "atom";
    if (stream.match(/:\s*\w+/)) return "string";
    if (stream.match(/\$\{[^}]*\}/)) return "variableName";
    if (stream.match(/;;/)) return "punctuation";
    if (stream.match(/[{}]/)) return "bracket";
    stream.next();
    return null;
  },
});

const lookmlHighlight = HighlightStyle.define([
  { tag: tags.keyword, color: "#7c3aed", fontWeight: "bold" },
  { tag: tags.comment, color: "#6b7280", fontStyle: "italic" },
  { tag: tags.string, color: "#059669" },
  { tag: tags.atom, color: "#d97706" },
  { tag: tags.variableName, color: "#2563eb" },
  { tag: tags.punctuation, color: "#dc2626", fontWeight: "bold" },
  { tag: tags.bracket, color: "#374151" },
]);

const baseTheme = EditorView.theme({
  "&": {
    fontSize: "13px",
    fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace",
    border: "1px solid hsl(var(--border))",
    borderRadius: "6px",
    minHeight: "200px",
  },
  ".cm-scroller": { overflow: "auto" },
  ".cm-content": { padding: "12px 8px" },
  ".cm-line": { paddingLeft: "4px" },
});

interface LookMLEditorProps {
  value: string;
  onChange: (value: string) => void;
  minHeight?: string;
}

export function LookMLEditor({ value, onChange, minHeight = "240px" }: LookMLEditorProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const viewRef = useRef<EditorView | null>(null);
  const onChangeRef = useRef(onChange);
  onChangeRef.current = onChange;

  useEffect(() => {
    if (!containerRef.current) return;

    const updateListener = EditorView.updateListener.of((update) => {
      if (update.docChanged) {
        onChangeRef.current(update.state.doc.toString());
      }
    });

    const state = EditorState.create({
      doc: value,
      extensions: [
        history(),
        keymap.of([...defaultKeymap, ...historyKeymap]),
        lineNumbers(),
        highlightActiveLine(),
        lookmlLanguage,
        syntaxHighlighting(lookmlHighlight),
        baseTheme,
        EditorView.lineWrapping,
        updateListener,
      ],
    });

    const view = new EditorView({ state, parent: containerRef.current });
    viewRef.current = view;

    return () => {
      view.destroy();
      viewRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const view = viewRef.current;
    if (!view) return;
    const current = view.state.doc.toString();
    if (current !== value) {
      view.dispatch({
        changes: { from: 0, to: current.length, insert: value },
      });
    }
  }, [value]);

  return <div ref={containerRef} style={{ minHeight }} />;
}
