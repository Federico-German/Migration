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
import { Upload } from "lucide-react";

interface UploadDialogProps {
  onStarted: (id: string) => void;
}

const ACCEPTED = ".twb,.twbx";

export function UploadDialog({ onStarted }: UploadDialogProps) {
  const [open, setOpen] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [mode, setMode] = useState("auto");
  const [error, setError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0] ?? null;
    if (f && !f.name.match(/\.(twb|twbx)$/i)) {
      setError("Only .twb and .twbx files are accepted.");
      setFile(null);
      return;
    }
    setError(null);
    setFile(f);
  }

  async function handleSubmit() {
    if (!file) return;
    setUploading(true);
    setError(null);
    try {
      const result = await api.startMigration(file, {
        mode,
        target: "lookml",
      });
      setOpen(false);
      onStarted(result.id);
    } catch (e) {
      setError(String(e));
    } finally {
      setUploading(false);
    }
  }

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
          <div>
            <label className="text-sm font-medium">Workbook file</label>
            <input
              ref={inputRef}
              type="file"
              accept={ACCEPTED}
              onChange={handleFileChange}
              className="mt-1 block w-full text-sm"
            />
            {error && (
              <p className="mt-1 text-sm text-destructive">{error}</p>
            )}
          </div>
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
