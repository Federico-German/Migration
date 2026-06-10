"use client";
import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { api } from "@/lib/api";
import { Upload, FolderOpen, FileUp } from "lucide-react";

interface UploadDialogProps {
  onStarted: (id: string) => void;
}

const ACCEPTED_WORKBOOK = ".twb,.twbx";
const ACCEPTED_DATASOURCE = ".tds,.tdsx";
const _TWB_RE = /\.(twb|twbx)$/i;
const _TDS_RE = /\.(tds|tdsx)$/i;

type InputMode = "files" | "folder";

export function UploadDialog({ onStarted }: UploadDialogProps) {
  const [open, setOpen] = useState(false);
  const [inputMode, setInputMode] = useState<InputMode>("files");
  const [file, setFile] = useState<File | null>(null);
  const [datasourceFile, setDatasourceFile] = useState<File | null>(null);
  const [mode, setMode] = useState("auto");
  const [error, setError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const datasourceInputRef = useRef<HTMLInputElement>(null);
  const folderInputRef = useRef<HTMLInputElement>(null);

  function resetFiles() {
    setFile(null);
    setDatasourceFile(null);
    setError(null);
  }

  function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0] ?? null;
    if (f && !_TWB_RE.test(f.name)) {
      setError("Only .twb and .twbx files are accepted.");
      setFile(null);
      return;
    }
    setError(null);
    setFile(f);
  }

  function handleDatasourceFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0] ?? null;
    if (f && !_TDS_RE.test(f.name)) {
      setError("Only .tds and .tdsx files are accepted for data source.");
      setDatasourceFile(null);
      return;
    }
    setError(null);
    setDatasourceFile(f);
  }

  function handleFolderChange(e: React.ChangeEvent<HTMLInputElement>) {
    const files = Array.from(e.target.files ?? []);
    const twb = files.find((f) => _TWB_RE.test(f.name)) ?? null;
    const tds = files.find((f) => _TDS_RE.test(f.name)) ?? null;

    if (!twb && !tds) {
      setError("No Tableau files (.twb, .twbx, .tds, .tdsx) found in folder.");
      setFile(null);
      setDatasourceFile(null);
      return;
    }

    if (!twb) {
      setFile(tds);
      setDatasourceFile(null);
    } else {
      setFile(twb);
      setDatasourceFile(tds);
    }
    setError(null);
  }

  async function handleSubmit() {
    if (!file) return;
    setUploading(true);
    setError(null);
    try {
      const result = await api.startMigration(
        file,
        { mode, target: "lookml" },
        datasourceFile,
      );
      setOpen(false);
      onStarted(result.id);
    } catch (e) {
      setError(String(e));
    } finally {
      setUploading(false);
    }
  }

  const folderSummary =
    inputMode === "folder" && file
      ? `Found: ${[file.name, datasourceFile?.name].filter(Boolean).join(", ")}`
      : null;

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger
        render={
          <Button>
            <Upload className="mr-2 h-4 w-4" />
            New Migration
          </Button>
        }
      />
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Start a New Migration</DialogTitle>
        </DialogHeader>
        <div className="space-y-4 pt-2">
          <div className="flex gap-2">
            <Button
              variant={inputMode === "files" ? "default" : "outline"}
              size="sm"
              type="button"
              onClick={() => { setInputMode("files"); resetFiles(); }}
            >
              <FileUp className="mr-1.5 h-3.5 w-3.5" />
              Files
            </Button>
            <Button
              variant={inputMode === "folder" ? "default" : "outline"}
              size="sm"
              type="button"
              onClick={() => { setInputMode("folder"); resetFiles(); }}
            >
              <FolderOpen className="mr-1.5 h-3.5 w-3.5" />
              Folder
            </Button>
          </div>

          {inputMode === "files" ? (
            <>
              <div>
                <label className="text-sm font-medium">Workbook file</label>
                <input
                  ref={inputRef}
                  type="file"
                  accept={ACCEPTED_WORKBOOK}
                  onChange={handleFileChange}
                  className="mt-1 block w-full text-sm"
                />
              </div>
              <div>
                <label className="text-sm font-medium">
                  Data source file{" "}
                  <span className="text-muted-foreground font-normal">(optional — .tds / .tdsx)</span>
                </label>
                <input
                  ref={datasourceInputRef}
                  type="file"
                  accept={ACCEPTED_DATASOURCE}
                  onChange={handleDatasourceFileChange}
                  className="mt-1 block w-full text-sm"
                />
              </div>
            </>
          ) : (
            <div>
              <label className="text-sm font-medium">
                Select folder containing Tableau files
              </label>
              <input
                ref={folderInputRef}
                type="file"
                /* @ts-expect-error webkitdirectory is non-standard but widely supported */
                webkitdirectory=""
                onChange={handleFolderChange}
                className="mt-1 block w-full text-sm"
              />
              {folderSummary && (
                <p className="mt-1 text-xs text-muted-foreground">{folderSummary}</p>
              )}
            </div>
          )}

          {error && (
            <p className="text-sm text-destructive">{error}</p>
          )}

          <div>
            <label className="text-sm font-medium">Mode</label>
            <Select value={mode} onValueChange={(v) => v && setMode(v)}>
              <SelectTrigger className="mt-1">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="auto">Auto</SelectItem>
                <SelectItem value="assisted">Assisted</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <Button
            className="w-full"
            disabled={!file || uploading}
            onClick={handleSubmit}
          >
            {uploading ? "Uploading…" : "Start Migration"}
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
