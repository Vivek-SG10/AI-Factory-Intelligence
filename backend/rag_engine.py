"""Stage 3: Local RAG Knowledge Store (ChromaDB + TF-IDF Hybrid with Live Self-Learning)."""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from sklearn.feature_extraction.text import HashingVectorizer, TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent
KB_DIR = BASE_DIR / "knowledge_base"
INDEX_DIR = BASE_DIR / "storage" / "rag_index"
DOCS_JSON = INDEX_DIR / "documents.json"


class _LocalHashingEmbeddingFunction:
    """Zero-network deterministic 384-d embedding function for local ChromaDB."""

    def __init__(self) -> None:
        self._hv = HashingVectorizer(n_features=384, alternate_sign=False, norm="l2")

    def name(self) -> str:
        return "local-hashing-384"

    def __call__(self, input: List[str]) -> List[List[float]]:
        mat = self._hv.transform(input).toarray()
        return mat.astype(float).tolist()


class LocalRagEngine:
    """
    Indexes OEM markdown manuals and verified shift repair logs into a local vector store.
    Supports live dynamic upserts from technician 'Verify Repair' feedback with boosted priority.
    """

    def __init__(self) -> None:
        INDEX_DIR.mkdir(parents=True, exist_ok=True)
        self.documents: List[Dict[str, Any]] = []
        self.vectorizer: Optional[TfidfVectorizer] = None
        self.matrix = None
        self._chroma_collection = None
        self._init_optional_chroma()
        self.load_or_build()

    def _init_optional_chroma(self) -> None:
        try:
            import chromadb  # type: ignore

            client = chromadb.PersistentClient(path=str(INDEX_DIR / "chroma_db"))
            self._chroma_collection = client.get_or_create_collection(
                name="factory_sop_manuals",
                embedding_function=_LocalHashingEmbeddingFunction(),
            )
            logger.info("ChromaDB persistent vector store active (local offline embeddings).")
        except Exception as exc:
            logger.info("Using lightweight persistent TF-IDF vector index (%s).", exc)
            self._chroma_collection = None

    @staticmethod
    def _chunk_markdown(path: Path) -> List[Dict[str, Any]]:
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        doc_title = lines[0].lstrip("# ").strip() if lines else path.stem

        chunks: List[Dict[str, Any]] = []
        current_heading = doc_title
        buffer: List[str] = []

        def flush():
            body = "\n".join(buffer).strip()
            if len(body) < 35:
                return
            sec_match = re.search(
                r"(Section\s+[\d.]+|§\s*[\d.]+|Shift-\d+\s+Fix\s+Log\s+#\d+)",
                current_heading,
                re.IGNORECASE,
            )
            if not sec_match and len(body) < 280:
                return  # Skip document preamble header before first section
            if sec_match:
                prefix = doc_title.split("—")[0].strip().split("3-Axis")[0].strip()
                section_code = f"{prefix} {sec_match.group(1)}" if "Section" in sec_match.group(1) else sec_match.group(1)
            else:
                section_code = current_heading[:64].strip()
            chunk_id = f"{path.stem}__{len(chunks) + 1}"
            is_verified = "fix log" in current_heading.lower() or "verified_fix" in body.lower()
            chunks.append(
                {
                    "id": chunk_id,
                    "source_file": path.name,
                    "doc_title": doc_title,
                    "section": section_code,
                    "heading": current_heading,
                    "content": body,
                    "is_verified_fix": is_verified,
                    "is_new_verified_fix": False,
                    "priority_weight": 1.25 if is_verified else 1.0,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                }
            )

        for ln in lines:
            if ln.startswith("## "):
                flush()
                current_heading = ln.lstrip("# ").strip()
                buffer = [ln]
            else:
                buffer.append(ln)
        flush()
        return chunks

    def _rebuild_vectors(self) -> None:
        if not self.documents:
            self.vectorizer = None
            self.matrix = None
            return
        corpus = [
            f"{d['doc_title']} {d['heading']} {d['section']} {d['content']}"
            for d in self.documents
        ]
        self.vectorizer = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
        self.matrix = self.vectorizer.fit_transform(corpus)
        DOCS_JSON.write_text(json.dumps(self.documents, indent=2), encoding="utf-8")

        if self._chroma_collection is not None:
            try:
                self._chroma_collection.upsert(
                    ids=[d["id"] for d in self.documents],
                    documents=corpus,
                    metadatas=[
                        {
                            "source_file": str(d["source_file"]),
                            "section": str(d["section"]),
                            "is_verified_fix": bool(d.get("is_verified_fix", False)),
                            "is_new_verified_fix": bool(d.get("is_new_verified_fix", False)),
                            "priority_weight": float(d.get("priority_weight", 1.0)),
                            "machine_line": str(d.get("machine_line", "")),
                            "defect_type": str(d.get("defect_type", "")),
                        }
                        for d in self.documents
                    ],
                )
            except Exception as exc:
                logger.warning("Chroma upsert warning (TF-IDF index remains intact): %s", exc)

    def load_or_build(self) -> None:
        if DOCS_JSON.exists():
            try:
                docs_mtime = DOCS_JSON.stat().st_mtime
                md_files = list(KB_DIR.glob("*.md")) if KB_DIR.exists() else []
                max_md_mtime = max((p.stat().st_mtime for p in md_files), default=0.0)
                cached = json.loads(DOCS_JSON.read_text(encoding="utf-8"))
                has_live_fixes = any(d.get("source_file") == "Live_Self_Learning_Memory.md" for d in cached)
                if cached and (docs_mtime >= max_md_mtime or has_live_fixes):
                    self.documents = cached
                    for d in self.documents:
                        d.setdefault("is_new_verified_fix", d.get("source_file") == "Live_Self_Learning_Memory.md")
                    self._rebuild_vectors()
                    return
            except Exception:
                pass
        self.rebuild_from_markdown()

    def rebuild_from_markdown(self) -> None:
        docs: List[Dict[str, Any]] = []
        if KB_DIR.exists():
            for md_file in sorted(KB_DIR.glob("*.md")):
                docs.extend(self._chunk_markdown(md_file))
        self.documents = docs
        self._rebuild_vectors()

    def reset_to_baseline(self) -> Dict[str, Any]:
        """Clear any live verified fixes from ChromaDB + JSON index and restore base OEM manuals."""
        if self._chroma_collection is not None:
            try:
                existing = self._chroma_collection.get()
                ids = existing.get("ids") or []
                if ids:
                    self._chroma_collection.delete(ids=ids)
            except Exception as exc:
                logger.warning("Chroma collection clear warning: %s", exc)
        self.rebuild_from_markdown()
        return self.list_documents()

    def retrieve(
        self,
        query: str,
        top_k: int = 4,
        machine_line: Optional[str] = None,
        sku: Optional[str] = None,
        defect_type: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        if not self.documents or self.vectorizer is None or self.matrix is None:
            return []

        enriched_query = " ".join(
            part for part in [query, machine_line or "", sku or "", defect_type or ""] if part
        )
        q_vec = self.vectorizer.transform([enriched_query])
        sims = cosine_similarity(q_vec, self.matrix).flatten()

        scored: List[Dict[str, Any]] = []
        for idx, doc in enumerate(self.documents):
            base_sim = float(sims[idx])
            text_blob = f"{doc['heading']} {doc['content']}".lower()
            domain_boost = 0.0
            if sku and sku.lower() in text_blob:
                domain_boost += 0.14
            if machine_line and machine_line.lower() in text_blob:
                domain_boost += 0.12
            if defect_type and defect_type.lower() in text_blob:
                domain_boost += 0.22
                if defect_type.lower() in doc["heading"].lower():
                    domain_boost += 0.30  # Exact section heading match (e.g., Short -> Section 3.1)
            if doc.get("is_new_verified_fix") and (
                (defect_type and defect_type.lower() in text_blob) or base_sim >= 0.12
            ):
                domain_boost += 0.28  # Boost live technician fixes when defect or query content matches

            weighted_score = (base_sim + domain_boost) * float(doc.get("priority_weight", 1.0))
            scored.append({**doc, "score": round(weighted_score, 4)})

        # Break ties in favor of newest live-verified fixes
        scored.sort(key=lambda d: (d["score"], 1 if d.get("is_new_verified_fix") else 0, d.get("created_at", "")), reverse=True)
        return scored[:top_k]

    def upsert_verified_fix(
        self,
        defect_type: str,
        machine_line: str,
        sku: str,
        batch_id: str,
        root_cause: str,
        repair_steps: List[str],
        technician_notes: str,
        work_order_code: str,
    ) -> Dict[str, Any]:
        """Dynamically insert a verified operator fix into the vector store with boosted weight."""
        existing_verified = [d for d in self.documents if d.get("is_verified_fix")]
        fix_num = 90 + len(existing_verified) + 1
        doc_id = f"verified_fix__{work_order_code.strip('#')}_{fix_num}"
        clean_notes = (technician_notes or "").strip() or "Confirmed resolution and verified 5 clean test units."
        steps_md = "\n".join(f"{i + 1}. {s}" for i, s in enumerate(repair_steps))
        content = (
            f"## Operator Verified Fix #{fix_num} — {work_order_code} ({machine_line})\n"
            f"- **Machine Line:** {machine_line}\n"
            f"- **SKU / Batch:** {sku} | Batch {batch_id}\n"
            f"- **Defect Type:** {defect_type}\n"
            f"- **Verified Root Cause:** {root_cause}\n"
            f"- **Technician Repair Action:** {clean_notes}\n"
            f"**Verified Steps:**\n{steps_md}"
        )
        new_doc = {
            "id": doc_id,
            "source_file": "Live_Self_Learning_Memory.md",
            "doc_title": "Verified Technician Self-Learning Memory",
            "section": f"Verified Fix #{fix_num} ({work_order_code})",
            "heading": f"Operator Verified Fix #{fix_num} — {machine_line} / {defect_type}",
            "content": content,
            "is_verified_fix": True,
            "is_new_verified_fix": True,
            "priority_weight": 2.2,
            "machine_line": machine_line,
            "sku": sku,
            "defect_type": defect_type,
            "batch_id": batch_id,
            "work_order_code": work_order_code,
            "technician_notes": clean_notes,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        self.documents = [d for d in self.documents if d["id"] != doc_id]
        self.documents.append(new_doc)
        self._rebuild_vectors()
        return new_doc

    def list_documents(self) -> Dict[str, Any]:
        verified_fixes = [d for d in self.documents if d.get("is_verified_fix")]
        new_verified_fixes = [d for d in self.documents if d.get("is_new_verified_fix")]
        manual_chunks = [d for d in self.documents if not d.get("is_verified_fix")]

        manual_counts: Dict[str, int] = {}
        for d in self.documents:
            src = d.get("source_file", "Unknown")
            manual_counts[src] = manual_counts.get(src, 0) + 1
        manual_summary = [
            {"source_file": k, "chunk_count": v, "is_live_memory": k == "Live_Self_Learning_Memory.md"}
            for k, v in manual_counts.items()
        ]

        # Sort so newly verified live fixes appear at the very top of the Knowledge Base tab
        ordered = sorted(
            self.documents,
            key=lambda d: (1 if d.get("is_new_verified_fix") else 0, 1 if d.get("is_verified_fix") else 0, d.get("created_at", "")),
            reverse=True,
        )
        return {
            "total_chunks": len(self.documents),
            "manual_chunks_count": len(manual_chunks),
            "verified_fixes_count": len(verified_fixes),
            "new_verified_fixes_count": len(new_verified_fixes),
            "manual_summary": manual_summary,
            "vector_backend": "ChromaDB + TF-IDF Hybrid" if self._chroma_collection is not None else "Persistent TF-IDF Vector Index",
            "documents": ordered,
        }


rag_engine = LocalRagEngine()
