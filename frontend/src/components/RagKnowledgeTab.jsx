import React, { useState } from 'react';
import { BookOpen, Loader2, Search, Sparkles, Verified } from 'lucide-react';
import { api } from '../api';

export default function RagKnowledgeTab({ ragData }) {
  const [query, setQuery] = useState('Hairline scratch on AL-PLATE-44 Press Line-02');
  const [line, setLine] = useState('Press Line-02');
  const [queryResult, setQueryResult] = useState(null);
  const [searching, setSearching] = useState(false);

  const docs = ragData?.documents || [];

  const handleTestQuery = async (e) => {
    e.preventDefault();
    if (!query.trim()) return;
    setSearching(true);
    try {
      const res = await api.queryRag({ query, machine_line: line });
      setQueryResult(res);
    } finally {
      setSearching(false);
    }
  };

  return (
    <div className="space-y-5">
      {/* Vector DB Summary & Live Test Query */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-bold text-slate-900">
              RAG Knowledge Base &amp; Self-Learning Memory
            </h2>
            <p className="text-xs text-slate-500">
              Backend: <span className="font-semibold text-slate-700">{ragData?.vector_backend || 'Local Vector Index'}</span>{' '}
              • {ragData?.manual_chunks_count ?? 0} OEM Manual Chunks •{' '}
              <span className="text-emerald-700 font-bold">
                {ragData?.verified_fixes_count ?? 0} Verified Technician Fixes (Boosted 1.65x)
              </span>
            </p>
          </div>
        </div>

        <form onSubmit={handleTestQuery} className="flex flex-wrap gap-2">
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Ask AI Technician (e.g., How to fix micro-crack chatter on CNC Cell-4?)"
            className="flex-1 min-w-[260px] rounded-lg border border-slate-300 px-3 py-2 text-xs sm:text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <select
            value={line}
            onChange={(e) => setLine(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold bg-white"
          >
            <option value="Press Line-02">Press Line-02</option>
            <option value="Line-01">Line-01</option>
            <option value="Line-03">Line-03</option>
          </select>
          <button
            type="submit"
            disabled={searching}
            className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs sm:text-sm font-semibold flex items-center gap-1.5"
          >
            {searching ? <Loader2 className="w-4 h-4 animate-spin" /> : <Search className="w-4 h-4" />}
            Test RAG Query
          </button>
        </form>

        {queryResult && (
          <div className="bg-amber-50 border border-amber-300 rounded-xl p-4 space-y-2">
            <div className="flex items-center gap-1.5 text-xs font-bold text-amber-900">
              <Sparkles className="w-4 h-4" />
              <span>AI Technician Retrieval Answer ({queryResult.ai_answer?.reasoning_engine})</span>
            </div>
            <p className="text-sm text-slate-900">{queryResult.ai_answer?.plain_language_root_cause}</p>
            <p className="text-xs font-semibold text-emerald-800">
              Citations: {queryResult.ai_answer?.retrieved_source_citation}
            </p>
            <div className="pt-1 flex flex-wrap gap-2">
              {(queryResult.retrieved_chunks || []).map((c) => (
                <span
                  key={c.id}
                  className="px-2.5 py-1 rounded-md bg-white border border-amber-200 text-[11px] font-mono text-slate-700"
                >
                  {c.section} (score {c.score})
                </span>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Indexed Manual Chunks & Live Verified Fixes */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {docs.map((doc) => (
          <div
            key={doc.id}
            className={`rounded-xl border p-4 shadow-sm space-y-2 ${
              doc.is_verified_fix
                ? 'bg-emerald-50/70 border-emerald-300'
                : 'bg-white border-slate-200'
            }`}
          >
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-bold text-slate-900 flex items-center gap-1.5">
                {doc.is_verified_fix ? (
                  <Verified className="w-4 h-4 text-emerald-600" />
                ) : (
                  <BookOpen className="w-4 h-4 text-blue-600" />
                )}
                {doc.section}
              </span>
              <span
                className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                  doc.is_verified_fix
                    ? 'bg-emerald-600 text-white'
                    : 'bg-slate-100 text-slate-700'
                }`}
              >
                {doc.is_verified_fix ? `VERIFIED FIX (${doc.priority_weight}x)` : doc.source_file}
              </span>
            </div>
            <p className="text-xs text-slate-700 whitespace-pre-line line-clamp-6 leading-relaxed">
              {doc.content}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}
