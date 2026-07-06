"use client";

import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowUpRight, FileUp, Loader2, Sparkles, Wand2 } from "lucide-react";

import {
  getBackendStatus,
  processPdf,
  queryMemory,
  uploadRecord,
  type QueryResponse,
} from "@/lib/api";
import { useAppStore } from "@/lib/store";

export function ApiPlayground() {
  const [file, setFile] = useState<File | null>(null);
  const [question, setQuestion] = useState("What decisions were made about next steps?");
  const [answer, setAnswer] = useState<QueryResponse | null>(null);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const { mode, setMode } = useAppStore();

  const statusQuery = useQuery({ queryKey: ["backend-status"], queryFn: getBackendStatus, refetchInterval: 8000 });

  const statusLabel = useMemo(() => {
    if (statusQuery.isLoading) return "Checking backend...";
    if (statusQuery.isError) return "Backend unavailable";
    return `Backend ${statusQuery.data?.status ?? "unknown"}`;
  }, [statusQuery.data?.status, statusQuery.isError, statusQuery.isLoading]);

  const displayAnswer = useMemo(() => {
    const text = answer?.answer?.trim();
    if (!text) {
      return "Upload and process a PDF to see extracted text and query answers here.";
    }

    // Improve readability by removing repeated adjacent OCR lines.
    const lines = text
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter(Boolean);

    const deduped = lines.filter((line, idx) => line !== lines[idx - 1]);
    return deduped.join("\n\n");
  }, [answer?.answer]);

  async function handleUpload() {
    if (!file) return;
    setBusyAction("upload");
    try {
      await uploadRecord(file);
      setMode("upload-ready");
    } finally {
      setBusyAction(null);
    }
  }

  async function handleProcess() {
    if (!file) return;
    setBusyAction("process");
    try {
      const result = await processPdf(file);
      setAnswer({
        answer: `Processed document ${result.id}.`,
        sources: [],
        confidence: 0.55,
      });
      setMode("processing");
    } finally {
      setBusyAction(null);
    }
  }

  async function handleQuery() {
    setBusyAction("query");
    try {
      setAnswer(await queryMemory(question));
      setMode("querying");
    } finally {
      setBusyAction(null);
    }
  }

  return (
    <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)]">
      <div className="min-w-0 rounded-[1.75rem] border border-stone-200 bg-white p-5 shadow-[0_20px_60px_rgba(16,24,40,0.08)]">
        <div className="flex flex-col items-start justify-between gap-3 sm:flex-row sm:items-center">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.22em] text-stone-500">Working area</p>
            <h2 className="mt-1 text-2xl font-semibold leading-tight text-stone-950">Upload and process a record</h2>
          </div>
          <div className="rounded-full bg-emerald-50 px-3 py-2 text-xs font-medium text-emerald-700">
            {statusLabel}
          </div>
        </div>

        <div className="mt-5 space-y-4">
          <label className="flex cursor-pointer flex-col items-center justify-center gap-3 rounded-[1.4rem] border-2 border-dashed border-stone-200 bg-stone-50 px-5 py-8 text-center transition hover:border-emerald-300 hover:bg-emerald-50/40">
            <FileUp className="h-6 w-6 text-emerald-700" />
            <span className="break-all text-sm font-medium text-stone-800">
              {file ? file.name : "Drop or choose a PDF to start local ingestion"}
            </span>
            <input
              type="file"
              accept="application/pdf"
              className="hidden"
              onChange={(event) => setFile(event.target.files?.[0] ?? null)}
            />
          </label>

          <div className="flex flex-wrap gap-3">
            <ActionButton onClick={handleUpload} busy={busyAction === "upload"} icon={ArrowUpRight}>
              Upload record
            </ActionButton>
            <ActionButton onClick={handleProcess} busy={busyAction === "process"} icon={Sparkles} variant="dark">
              Extract text
            </ActionButton>
          </div>

          <div className="rounded-[1.4rem] border border-stone-200 bg-stone-50 p-4">
            <div className="flex flex-col items-start justify-between gap-2 sm:flex-row sm:items-center">
              <p className="text-sm font-semibold text-stone-900">Query console</p>
              <button
                type="button"
                onClick={() => setMode(mode === "idle" ? "ready" : "idle")}
                className="text-xs font-semibold uppercase tracking-[0.2em] text-stone-500"
              >
                Mode: {mode}
              </button>
            </div>
            <textarea
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              className="mt-3 min-h-28 w-full rounded-2xl border border-stone-200 bg-white px-4 py-3 text-sm text-stone-900 outline-none ring-0 placeholder:text-stone-400 focus:border-emerald-400"
              placeholder="Ask a question about the processed record"
            />
            <div className="mt-3 flex flex-wrap gap-3">
              <ActionButton onClick={handleQuery} busy={busyAction === "query"} icon={Wand2} variant="dark">
                Ask memory
              </ActionButton>
            </div>
          </div>
        </div>
      </div>

      <div className="min-w-0 rounded-[1.75rem] border border-stone-200 bg-stone-950 p-5 text-stone-100 shadow-[0_20px_60px_rgba(16,24,40,0.14)]">
        <div className="flex flex-col items-start justify-between gap-3 sm:flex-row sm:items-center">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.22em] text-stone-400">Response panel</p>
            <h2 className="mt-1 text-2xl font-semibold text-white">Results and sources</h2>
          </div>
          <div className="rounded-full border border-white/10 bg-white/5 px-3 py-2 text-xs text-stone-300">
            React Query ready
          </div>
        </div>

        <div className="mt-5 grid gap-4 md:grid-cols-3">
          <InfoTile label="Status" value={statusQuery.data?.status ?? "idle"} />
          <InfoTile label="Confidence" value={answer ? `${Math.round(answer.confidence * 100)}%` : "--"} />
          <InfoTile label="Sources" value={String(answer?.sources.length ?? 0)} />
        </div>

        <div className="mt-5 rounded-[1.4rem] border border-white/10 bg-white/5 p-4">
          <p className="text-sm font-semibold text-white">Answer</p>
          <div className="mt-3 max-h-[360px] overflow-y-auto rounded-2xl border border-white/10 bg-black/20 p-4">
            <p className="whitespace-pre-wrap break-words text-sm leading-7 text-stone-200">{displayAnswer}</p>
          </div>
        </div>

        <div className="mt-4 rounded-[1.4rem] border border-white/10 bg-white/5 p-4">
          <p className="text-sm font-semibold text-white">Sources</p>
          <div className="mt-3 max-h-[280px] space-y-3 overflow-y-auto pr-1">
            {(answer?.sources.length ? answer.sources : [{ id: 0, title: "No sources yet", summary: "Processed records will show up here." }]).map((source) => (
              <div key={source.id} className="rounded-2xl border border-white/10 bg-stone-900/80 px-4 py-3">
                <p className="text-sm font-medium text-white">{source.title}</p>
                <p className="mt-1 break-words text-sm leading-6 text-stone-400">{source.summary ?? "No summary available."}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

function ActionButton({
  children,
  onClick,
  busy,
  icon: Icon,
  variant = "light",
}: {
  children: React.ReactNode;
  onClick: () => void;
  busy: boolean;
  icon: React.ComponentType<{ className?: string }>;
  variant?: "light" | "dark";
}) {
  const dark = variant === "dark";
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={busy}
      className={`inline-flex items-center gap-2 rounded-full px-4 py-2.5 text-sm font-semibold transition disabled:cursor-not-allowed disabled:opacity-70 ${
        dark
          ? "bg-stone-950 text-white hover:bg-stone-800"
          : "border border-stone-200 bg-white text-stone-900 hover:border-stone-300 hover:bg-stone-50"
      }`}
    >
      {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Icon className="h-4 w-4" />}
      {children}
    </button>
  );
}

function InfoTile({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-white/10 bg-white/5 p-4">
      <p className="text-xs font-semibold uppercase tracking-[0.2em] text-stone-400">{label}</p>
      <p className="mt-2 text-sm font-medium text-white">{value}</p>
    </div>
  );
}
