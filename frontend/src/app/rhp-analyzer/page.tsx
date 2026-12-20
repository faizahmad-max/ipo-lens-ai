"use client";

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, FileSearch, Send, Upload } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAppContext } from "@/components/providers/AppProviders";
import { GeminiResearchAssistant } from "@/components/ipo/GeminiResearchAssistant";

interface RHPDocument {
  id: string;
  title: string;
  doc_type: string;
  page_count: number;
  extraction_status: string;
  ocr_used: boolean;
  extracted_summary: {
    sections_indexed?: Record<string, number[]>;
    detected_red_flags?: Array<{
      code: string;
      severity: string;
      title: string;
      page_number: number;
      excerpt: string;
    }>;
  };
}

interface RHPAnswer {
  document_id: string;
  question: string;
  answer: string;
  answer_available: boolean;
  citations: Array<{
    page_number: number;
    section_category: string;
    excerpt: string;
    relevance_score: number;
  }>;
  disclaimer: string;
}

const SUGGESTED_QUESTIONS = [
  "Why is the company raising money?",
  "Is the company profitable?",
  "What are the major financial risks?",
  "How much debt does the company have?",
  "How much of the IPO is an offer for sale?",
];

export default function RHPAnalyzerPage() {
  const queryClient = useQueryClient();
  const { language } = useAppContext();

  const [selectedDocId, setSelectedDocId] = useState<string>("");
  const [title, setTitle] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<RHPAnswer | null>(null);
  const [uploadErr, setUploadErr] = useState<string | null>(null);

  const { data: docs = [] } = useQuery({
    queryKey: ["rhp-docs"],
    queryFn: () => apiFetch<RHPDocument[]>("/rhp/documents"),
  });

  const activeDoc = docs.find((d) => d.id === selectedDocId) ?? docs[0];

  const uploadMutation = useMutation({
    mutationFn: async () => {
      if (!file) throw new Error("Choose a PDF or TXT prospectus file.");
      const form = new FormData();
      form.append("file", file);
      form.append("title", title.trim() || file.name);
      form.append("doc_type", "RHP");
      return apiFetch<RHPDocument>("/rhp/upload", { method: "POST", body: form });
    },
    onSuccess: (doc) => {
      setUploadErr(null);
      setSelectedDocId(doc.id);
      setTitle("");
      setFile(null);
      queryClient.invalidateQueries({ queryKey: ["rhp-docs"] });
    },
    onError: (e: Error) => setUploadErr(e.message),
  });

  const askMutation = useMutation({
    mutationFn: (q: string) =>
      apiFetch<RHPAnswer>("/rhp/ask", {
        method: "POST",
        body: JSON.stringify({ document_id: activeDoc?.id, question: q, language }),
      }),
    onSuccess: (res) => setAnswer(res),
  });

  return (
    <div className="mx-auto max-w-[1440px] px-4 py-8 sm:px-6 space-y-6">
      <div>
        <h1 className="font-heading text-2xl font-bold flex items-center gap-2">
          <FileSearch className="h-6 w-6 text-[#4F8CFF]" />
          AI RHP Prospectus Document Analyser
        </h1>
        <p className="text-xs text-[var(--text-secondary)] mt-1">
          Upload RHP/DRHP PDFs for automated text & table extraction, OCR fallback, red-flag detection, and strictly source-grounded Q&A with page citations.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* UPLOAD + DOCUMENT LIST */}
        <div className="lg:col-span-4 space-y-4">
          <div className="surface-card rounded-xl p-5 space-y-3">
            <h2 className="font-heading text-sm font-bold flex items-center gap-2">
              <Upload className="h-4 w-4 text-[#00E5A0]" /> Upload Prospectus (PDF / TXT)
            </h2>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Document Title (e.g., Company RHP 2026)"
              className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-3 py-2 text-xs"
            />
            <input
              type="file"
              accept=".pdf,.txt"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              className="w-full text-xs text-[var(--text-secondary)]"
            />
            {uploadErr && <p className="text-xs text-[#FF5263]">{uploadErr}</p>}
            <button
              type="button"
              onClick={() => uploadMutation.mutate()}
              disabled={uploadMutation.isPending || !file}
              className="w-full rounded-lg bg-[#00E5A0] py-2 text-xs font-semibold text-[#080B12] disabled:opacity-50"
            >
              {uploadMutation.isPending ? "Extracting & Indexing Pages..." : "Upload & Index RHP"}
            </button>
          </div>

          <div className="surface-card rounded-xl p-5 space-y-2">
            <h3 className="font-heading text-sm font-bold">Indexed Documents ({docs.length})</h3>
            {docs.length === 0 ? (
              <p className="text-xs text-[var(--text-secondary)]">No prospectuses uploaded yet. Upload a PDF or TXT above to start.</p>
            ) : (
              docs.map((d) => (
                <button
                  key={d.id}
                  type="button"
                  onClick={() => setSelectedDocId(d.id)}
                  className={`w-full text-left rounded-lg p-3 text-xs border transition-colors ${
                    activeDoc?.id === d.id
                      ? "border-[#4F8CFF] bg-[#4F8CFF]/10"
                      : "border-[var(--border-subtle)] bg-[var(--bg-secondary)]"
                  }`}
                >
                  <div className="font-semibold">{d.title}</div>
                  <div className="text-[11px] text-[var(--text-secondary)] font-mono-num mt-0.5">
                    {d.doc_type} • {d.page_count} pages {d.ocr_used ? "• OCR Used" : ""}
                  </div>
                </button>
              ))
            )}
          </div>
        </div>

        {/* Q&A + DETECTED RED FLAGS */}
        <div className="lg:col-span-8 space-y-5">
          <div className="surface-card rounded-xl p-5 space-y-4">
            <h2 className="font-heading text-base font-bold">Source-Grounded Research Assistant</h2>
            {!activeDoc ? (
              <p className="text-xs text-[var(--text-secondary)]">Select or upload a prospectus document to ask questions.</p>
            ) : (
              <>
                <div className="flex flex-wrap gap-1.5">
                  {SUGGESTED_QUESTIONS.map((sq) => (
                    <button
                      key={sq}
                      type="button"
                      onClick={() => {
                        setQuestion(sq);
                        askMutation.mutate(sq);
                      }}
                      className="rounded-full border border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-3 py-1 text-[11px] text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:border-[#4F8CFF]"
                    >
                      {sq}
                    </button>
                  ))}
                </div>

                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    if (question.trim()) askMutation.mutate(question);
                  }}
                  className="flex gap-2"
                >
                  <input
                    type="text"
                    value={question}
                    onChange={(e) => setQuestion(e.target.value)}
                    placeholder="Ask a specific question grounded in the RHP..."
                    className="flex-1 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-3 py-2 text-xs"
                  />
                  <button
                    type="submit"
                    disabled={askMutation.isPending}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-[#4F8CFF] px-4 py-2 text-xs font-semibold text-white"
                  >
                    <Send className="h-3.5 w-3.5" /> Ask
                  </button>
                </form>

                {answer && (
                  <div className="surface-panel rounded-xl p-4 space-y-3">
                    <div className="text-xs whitespace-pre-line leading-relaxed text-[var(--text-primary)]">
                      {answer.answer}
                    </div>
                    {answer.citations.length > 0 && (
                      <div className="space-y-2 border-t border-[var(--border-subtle)] pt-3">
                        <div className="text-[11px] font-semibold uppercase text-[#00E5A0]">Page-Level Citations</div>
                        {answer.citations.map((cit, i) => (
                          <div key={i} className="rounded bg-[var(--bg-card)] p-2.5 text-[11px] text-[var(--text-secondary)]">
                            <span className="font-mono-num font-bold text-[#4F8CFF]">Page {cit.page_number}</span> ({cit.section_category}) — &ldquo;{cit.excerpt}&rdquo;
                          </div>
                        ))}
                      </div>
                    )}
                    <p className="text-[10px] text-[var(--text-secondary)] italic">{answer.disclaimer}</p>
                  </div>
                )}
              </>
            )}
          </div>

          {activeDoc?.extracted_summary?.detected_red_flags && (
            <div className="surface-card rounded-xl p-5 space-y-3">
              <h3 className="font-heading text-sm font-bold flex items-center gap-2">
                <AlertTriangle className="h-4 w-4 text-[#FF5263]" />
                Automated Prospectus Red Flags ({activeDoc.extracted_summary.detected_red_flags.length})
              </h3>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {activeDoc.extracted_summary.detected_red_flags.map((rf, idx) => (
                  <div key={idx} className="surface-panel rounded-lg p-3 text-xs border-l-2 border-l-[#FF5263]">
                    <div className="flex justify-between">
                      <span className="font-semibold">{rf.title}</span>
                      <span className="font-mono-num text-[10px] text-[#4F8CFF]">Page {rf.page_number}</span>
                    </div>
                    <p className="mt-1 text-[11px] text-[var(--text-secondary)]">&ldquo;{rf.excerpt}&rdquo;</p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      <GeminiResearchAssistant />
    </div>
  );
}
