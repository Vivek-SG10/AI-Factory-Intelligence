import React, { useState } from 'react';
import {
  BookOpen,
  FileText,
  Loader2,
  MessageSquare,
  Send,
  ShieldCheck,
  Sparkles,
  Verified,
} from 'lucide-react';
import { api } from '../api';

const SAMPLE_JUDGE_QUESTIONS = [
  'What is the shim clearance for Press Line-02?',
  'How do I troubleshoot a Short / Solder Bridge on SMT Line-04?',
  'What causes Missing Hole or Open Circuit on CTRL-BRD-V3?',
  'What is the LOTO protocol before opening CNC Cell-4?',
];

export default function RagKnowledgeTab({ ragData }) {
  const [query, setQuery] = useState('What is the shim clearance for Press Line-02?');
  const [line, setLine] = useState('Press Line-02');
  const [sourceFilter, setSourceFilter] = useState('ALL');
  const [chatHistory, setChatHistory] = useState([]);
  const [searching, setSearching] = useState(false);
  const [queryError, setQueryError] = useState('');

  const docs = ragData?.documents || [];
  const manualSummary = ragData?.manual_summary || [];

  const filteredDocs =
    sourceFilter === 'ALL'
      ? docs
      : docs.filter((d) => d.source_file === sourceFilter);

  const runRagQuery = async (questionText, lineOverride = null) => {
    const q = questionText.trim();
    if (!q) return;
    setSearching(true);
    setQueryError('');
    try {
      const res = await api.queryRag({ query: q, machine_line: lineOverride || line });
      setChatHistory((prev) => [
        {
          id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
          question: q,
          qa: res.qa_answer,
          chunks: res.retrieved_chunks || [],
        },
        ...prev,
      ]);
    } catch (err) {
      setQueryError(`RAG query failed: ${err.message}`);
    } finally {
      setSearching(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    await runRagQuery(query);
  };

  return (
    <div className="space-y-5">
      {/* Interactive Direct RAG Chat Box */}
      <div className="bg-white rounded-xl border-2 border-blue-200 shadow-sm p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-bold text-slate-900 flex items-center gap-2">
              <MessageSquare className="w-5 h-5 text-blue-600" />
              Ask AI Technician (Direct RAG Query)
            </h2>
            <p className="text-xs text-slate-500">
              Vector Store:{' '}
              <span className="font-semibold text-slate-700">
                {ragData?.vector_backend || 'ChromaDB + TF-IDF Hybrid'}
              </span>{' '}
              • {ragData?.total_chunks ?? 0} Total Indexed Chunks ({ragData?.manual_chunks_count ?? 0}{' '}
              OEM Sections +{' '}
              <span className="text-emerald-700 font-bold">
                {ragData?.verified_fixes_count ?? 0} Verified Fixes
              </span>
              )
            </p>
          </div>
        </div>

        {/* Sample Judge Question Chips */}
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-[11px] font-semibold text-slate-500 mr-1">Try asking:</span>
          {SAMPLE_JUDGE_QUESTIONS.map((qTxt) => (
            <button
              key={qTxt}
              type="button"
              onClick={() => {
                setQuery(qTxt);
                runRagQuery(qTxt);
              }}
              className="px-2.5 py-1 rounded-full bg-slate-100 hover:bg-blue-50 border border-slate-200 hover:border-blue-300 text-[11px] font-medium text-slate-700 hover:text-blue-800 transition"
            >
              {qTxt}
            </button>
          ))}
        </div>

        <form onSubmit={handleSubmit} className="flex flex-wrap gap-2">
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Ask any maintenance or SOP question (e.g., What is the shim clearance for Press Line-02?)"
            className="flex-1 min-w-[260px] rounded-lg border border-slate-300 px-3.5 py-2.5 text-xs sm:text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <select
            value={line}
            onChange={(e) => setLine(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold bg-white"
          >
            <option value="Press Line-02">Context: Press Line-02</option>
            <option value="SMT Line-04">Context: SMT Line-04 (PCB)</option>
            <option value="Line-01">Context: Line-01</option>
            <option value="Line-03">Context: Line-03</option>
          </select>
          <button
            type="submit"
            disabled={searching}
            className="px-4 py-2.5 rounded-lg bg-blue-600 hover:bg-blue-700 disabled:opacity-60 text-white text-xs sm:text-sm font-bold flex items-center gap-1.5 shadow-sm"
          >
            {searching ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
            Ask AI Technician
          </button>
        </form>

        {queryError && (
          <div className="bg-red-50 border border-red-300 text-red-800 rounded-lg px-3 py-2 text-xs font-semibold">
            {queryError}
          </div>
        )}

        {/* Grounded Q&A Responses */}
        {chatHistory.length > 0 && (
          <div className="space-y-3 pt-1">
            {chatHistory.map((item) => (
              <div
                key={item.id}
                className="bg-amber-50/90 border border-amber-300 rounded-xl p-4 space-y-2.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-xs font-bold text-slate-900">
                    Q: &ldquo;{item.question}&rdquo;
                  </p>
                  <span className="px-2 py-0.5 rounded bg-amber-600 text-white text-[10px] font-bold flex items-center gap-1">
                    <Sparkles className="w-3 h-3" />
                    {item.qa?.reasoning_engine || 'rag-grounded'}
                  </span>
                </div>

                <p className="text-sm font-medium text-slate-900 leading-relaxed">
                  {item.qa?.direct_answer}
                </p>

                {item.qa?.key_points?.length > 0 && (
                  <ul className="text-xs text-slate-700 space-y-1 bg-white/80 rounded-lg p-2.5 border border-amber-200">
                    {item.qa.key_points.map((pt, i) => (
                      <li key={`${item.id}-pt-${i}`}>• {pt}</li>
                    ))}
                  </ul>
                )}

                <div className="flex flex-wrap items-center gap-2 pt-0.5">
                  <span className="text-xs font-bold text-emerald-800 flex items-center gap-1">
                    <ShieldCheck className="w-3.5 h-3.5" />
                    Citations: {(item.qa?.citations || []).join(' + ')}
                  </span>
                </div>

                <div className="flex flex-wrap gap-1.5">
                  {item.chunks.map((c) => (
                    <span
                      key={c.id}
                      className="px-2 py-0.5 rounded bg-white border border-amber-200 text-[11px] font-mono text-slate-700"
                    >
                      {c.section} (score {c.score})
                    </span>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Indexed OEM Manuals + Chunk Counts Filter Strip */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <FileText className="w-4 h-4 text-blue-600" />
            Indexed OEM Manuals &amp; Live Verified Technician Memory
          </h3>
          <span className="text-xs text-slate-500">Click a manual to filter chunks</span>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setSourceFilter('ALL')}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition ${
              sourceFilter === 'ALL'
                ? 'bg-slate-900 text-white border-slate-900'
                : 'bg-slate-50 text-slate-700 border-slate-200 hover:bg-slate-100'
            }`}
          >
            All Sources ({docs.length} chunks)
          </button>

          {manualSummary.map((m) => (
            <button
              key={m.source_file}
              type="button"
              onClick={() => setSourceFilter(m.source_file)}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition flex items-center gap-1.5 ${
                sourceFilter === m.source_file
                  ? 'bg-blue-600 text-white border-blue-600'
                  : m.is_live_memory
                  ? 'bg-emerald-50 text-emerald-800 border-emerald-300 hover:bg-emerald-100'
                  : 'bg-slate-50 text-slate-700 border-slate-200 hover:bg-slate-100'
              }`}
            >
              <span>{m.source_file}</span>
              <span className="px-1.5 py-0.5 rounded-full bg-white/80 text-slate-800 text-[10px] font-bold">
                {m.chunk_count}
              </span>
            </button>
          ))}
        </div>
      </div>

      {/* Chunk Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {filteredDocs.map((doc) => {
          const isNewLive = Boolean(doc.is_new_verified_fix);
          return (
            <div
              key={doc.id}
              className={`rounded-xl border p-4 shadow-sm space-y-2 ${
                isNewLive
                  ? 'bg-emerald-50 border-2 border-emerald-500 ring-2 ring-emerald-200/70'
                  : doc.is_verified_fix
                  ? 'bg-emerald-50/50 border-emerald-300'
                  : 'bg-white border-slate-200'
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-bold text-slate-900 flex items-center gap-1.5">
                  {doc.is_verified_fix ? (
                    <Verified className="w-4 h-4 text-emerald-600 shrink-0" />
                  ) : (
                    <BookOpen className="w-4 h-4 text-blue-600 shrink-0" />
                  )}
                  {doc.section}
                </span>
                <div className="flex items-center gap-1.5">
                  {isNewLive && (
                    <span className="px-2 py-0.5 rounded bg-emerald-600 text-white text-[10px] font-extrabold tracking-wide">
                      NEW VERIFIED FIX
                    </span>
                  )}
                  <span
                    className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                      doc.is_verified_fix
                        ? 'bg-emerald-700 text-white'
                        : 'bg-slate-100 text-slate-700'
                    }`}
                  >
                    {doc.is_verified_fix ? `BOOST ${doc.priority_weight}x` : doc.source_file}
                  </span>
                </div>
              </div>

              {doc.technician_notes && (
                <div className="bg-white/90 border border-emerald-200 rounded-lg px-2.5 py-1.5 text-xs text-emerald-950 font-semibold">
                  Technician Fix: &ldquo;{doc.technician_notes}&rdquo;
                </div>
              )}

              <p className="text-xs text-slate-700 whitespace-pre-line line-clamp-6 leading-relaxed">
                {doc.content}
              </p>
            </div>
          );
        })}
      </div>
    </div>
  );
}
