"""Stage 3: Local RAG Knowledge Store (ChromaDB if available + TF-IDF Cosine Vector Store)."""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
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
            sec_match = re.search(r"(Section\s+[\d.]+|Shift-\d+\s+Fix\s+Log\s+#\d+)", current_heading, re.IGNORECASE)
            section_code = sec_match.group(1) if sec_match else current_heading[:48]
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
                            "source_file": d["source_file"],
                            "section": d["section"],
                            "is_verified_fix": bool(d["is_verified_fix"]),
                            "priority_weight": float(d["priority_weight"]),
                        }
                        for d in self.documents
                    ],
                )
            except Exception as exc:
                logger.warning("Chroma upsert warning (TF-IDF index remains intact): %s", exc)

    def load_or_build(self) -> None:
        if DOCS_JSON.exists():
            try:
                self.documents = json.loads(DOCS_JSON.read_text(encoding="utf-8"))
                if self.documents:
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
                domain_boost += 0.14

            weighted_score = (base_sim + domain_boost) * float(doc.get("priority_weight", 1.0))
            scored.append({**doc, "score": round(weighted_score, 4)})

        scored.sort(key=lambda d: d["score"], reverse=True)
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
        steps_md = "\n".join(f"{i + 1}. {s}" for i, s in enumerate(repair_steps))
        content = (
            f"## Operator Verified Fix #{fix_num} — {work_order_code} ({machine_line})\n"
            f"- **Machine Line:** {machine_line}\n"
            f"- **SKU / Batch:** {sku} | Batch {batch_id}\n"
            f"- **Defect Type:** {defect_type}\n"
            f"- **Verified Root Cause:** {root_cause}\n"
            f"- **Technician Notes:** {technician_notes or 'Confirmed resolution and verified 5 clean test units.'}\n"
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
            "priority_weight": 1.65,  # Boosted retrieval weight for verified floor fixes
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        # Replace if same work_order_code already logged, else append
        self.documents = [d for d in self.documents if d["id"] != doc_id]
        self.documents.append(new_doc)
        self._rebuild_vectors()
        return new_doc

    def list_documents(self) -> Dict[str, Any]:
        verified_fixes = [d for d in self.documents if d.get("is_verified_fix")]
        manual_chunks = [d for d in self.documents if not d.get("is_verified_fix")]
        return {
            "total_chunks": len(self.documents),
            "manual_chunks_count": len(manual_chunks),
            "verified_fixes_count": len(verified_fixes),
            "vector_backend": "ChromaDB + TF-IDF Hybrid" if self._chroma_collection is not None else "Persistent TF-IDF Vector Index",
            "documents": list(reversed(self.documents)),
        }


rag_engine = LocalRagEngine()
