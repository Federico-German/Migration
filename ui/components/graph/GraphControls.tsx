"use client";
import { Search } from "lucide-react";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

const NODE_TYPES = [
  "workbook",
  "datasource",
  "field",
  "worksheet",
  "dashboard",
  "hierarchy",
];

export type LayoutMode = "elk" | "force";

interface GraphControlsProps {
  hiddenTypes: Set<string>;
  onToggleType: (type: string) => void;
  edgeFilter: string;
  onEdgeFilter: (v: string) => void;
  layout: LayoutMode;
  onLayout: (l: LayoutMode) => void;
  search: string;
  onSearch: (v: string) => void;
}

export function GraphControls({
  hiddenTypes,
  onToggleType,
  edgeFilter,
  onEdgeFilter,
  layout,
  onLayout,
  search,
  onSearch,
}: GraphControlsProps) {
  return (
    <div className="flex flex-wrap items-center gap-3 p-2 bg-background border-b text-xs">
      <div className="flex items-center gap-1 flex-wrap">
        {NODE_TYPES.map((t) => (
          <button
            key={t}
            onClick={() => onToggleType(t)}
            className={`px-2 py-0.5 rounded border capitalize transition-colors ${hiddenTypes.has(t)
                ? "bg-muted text-muted-foreground border-border"
                : "bg-primary text-primary-foreground border-primary"
              }`}
          >
            {t}
          </button>
        ))}
      </div>

      <Select value={edgeFilter} onValueChange={(v) => v && onEdgeFilter(v)}>
        <SelectTrigger className="h-7 w-40 text-xs">
          <SelectValue placeholder="All edges" />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value="all">All edges</SelectItem>
          <SelectItem value="containment">Containment</SelectItem>
          <SelectItem value="dependencies">Dependencies</SelectItem>
          <SelectItem value="usage">Usage</SelectItem>
        </SelectContent>
      </Select>

      <Select value={layout} onValueChange={(v) => v && onLayout(v as LayoutMode)}>
        <SelectTrigger className="h-7 w-36 text-xs">
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value="elk">Hierarchical</SelectItem>
          <SelectItem value="force">Force-directed</SelectItem>
        </SelectContent>
      </Select>

      <div className="flex items-center gap-1 border rounded px-2 h-7 bg-background">
        <Search className="h-3 w-3 text-muted-foreground" />
        <input
          value={search}
          onChange={(e) => onSearch(e.target.value)}
          placeholder="Search nodes…"
          className="outline-none bg-transparent text-xs w-32"
        />
      </div>
    </div>
  );
}
