"""
RAG (Retrieval-Augmented Generation) route.
Uses real document ingestion, chunking, sentence-transformers embeddings,
Qdrant vector search, and LLM-powered answers (Anthropic or OpenAI).
Falls back to simple in-memory search when external services are unavailable.
"""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List
from database import get_db
from models.models import Document, ChatMessage, User
from services.auth import get_current_user
import uuid
import io
import logging

router = APIRouter()
logger = logging.getLogger(__name__)


class ChatRequest(BaseModel):
    session_id: str
    document_id: str
    question: str


def _doc_dict(d: Document) -> dict:
    return {
        "id": d.id,
        "name": d.name,
        "project_id": d.project_id,
        "file_type": d.file_type,
        "file_size": d.file_size,
        "chunk_count": d.chunk_count,
        "is_indexed": d.is_indexed,
        "created_at": str(d.created_at),
    }


def _extract_text(content: bytes, filename: str) -> str:
    """Extract text from PDF, DOCX, or plain text files."""
    ext = filename.rsplit(".", 1)[-1].lower() if filename else "txt"
    text = ""
    try:
        if ext == "pdf":
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(content))
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        elif ext in ("docx", "doc"):
            from docx import Document as DocxDoc
            doc = DocxDoc(io.BytesIO(content))
            text = "\n".join(p.text for p in doc.paragraphs)
        elif ext in ("txt", "md"):
            text = content.decode("utf-8", errors="replace")
        else:
            text = content.decode("utf-8", errors="replace")
    except Exception as e:
        logger.warning(f"Text extraction failed for {filename}: {e}")
        text = content.decode("utf-8", errors="replace")[:50000]
    return text.strip()


@router.get("/documents")
def list_documents(
    project_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Document)
    if project_id:
        q = q.filter(Document.project_id == project_id)
    return [_doc_dict(d) for d in q.order_by(Document.created_at.desc()).all()]


@router.post("/documents/upload", status_code=201)
async def upload_document(
    project_id: Optional[str] = Form(None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    content = await file.read()
    ext = file.filename.rsplit(".", 1)[-1].lower() if file.filename else "txt"

    text = _extract_text(content, file.filename)
    collection_name = f"doc_{str(uuid.uuid4()).replace('-', '')[:16]}"

    # Index into Qdrant via rag_service
    chunk_count = 0
    is_indexed = False
    try:
        from rag.rag_service import index_document
        doc_id_tmp = str(uuid.uuid4())
        chunk_count = index_document(doc_id_tmp, text, collection_name)
        is_indexed = chunk_count > 0
    except Exception as e:
        logger.warning(f"Qdrant indexing failed: {e}. Storing text for fallback search.")
        from rag.rag_service import chunk_text
        chunk_count = len(chunk_text(text))
        is_indexed = False

    # Store file in MinIO
    storage_path = f"rag/{str(uuid.uuid4())}/{file.filename}"
    try:
        from storage.minio_client import get_minio_client
        from config import settings
        minio = get_minio_client()
        minio.put_object(settings.MINIO_BUCKET, storage_path,
                         io.BytesIO(content), len(content))
    except Exception:
        pass  # MinIO optional

    doc = Document(
        id=str(uuid.uuid4()),
        name=file.filename,
        project_id=project_id,
        file_path=storage_path,
        file_type=ext,
        file_size=len(content),
        chunk_count=chunk_count,
        collection_name=collection_name,
        is_indexed=is_indexed,
    )
    # Store full text for fallback search
    doc.collection_name = collection_name
    db.add(doc)
    db.commit()
    db.refresh(doc)

    # Store raw text for fallback retrieval (in analysis_result-like field)
    # We store the chunked text in a separate in-memory cache keyed by doc id
    _DOC_TEXT_CACHE[doc.id] = text

    return _doc_dict(doc)


# In-process text cache for fallback RAG (when Qdrant unavailable)
_DOC_TEXT_CACHE: dict = {}


def _fallback_search(query: str, text: str, top_k: int = 5) -> List[dict]:
    """Simple keyword overlap search when vector DB unavailable."""
    from rag.rag_service import chunk_text
    chunks = chunk_text(text, chunk_size=200, overlap=20)
    query_words = set(query.lower().split())
    scored = []
    for i, chunk in enumerate(chunks):
        chunk_words = set(chunk.lower().split())
        overlap = len(query_words & chunk_words)
        if overlap > 0:
            scored.append({"text": chunk, "score": overlap / len(query_words), "chunk_index": i})
    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:top_k]


@router.post("/chat")
def chat(
    req: ChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    doc = db.query(Document).filter(Document.id == req.document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    # Retrieve relevant chunks
    context_chunks = []
    collection = doc.collection_name or f"doc_{doc.id[:16]}"
    try:
        from rag.rag_service import search_documents
        context_chunks = search_documents(req.question, collection, top_k=5)
    except Exception as e:
        logger.warning(f"Vector search failed: {e}")

    if not context_chunks:
        # Fallback: use cached text
        cached_text = _DOC_TEXT_CACHE.get(doc.id, "")
        if cached_text:
            context_chunks = _fallback_search(req.question, cached_text)
        if not context_chunks:
            context_chunks = [{"text": f"Document: {doc.name}", "score": 0.5, "chunk_index": 0}]

    # Generate answer
    from rag.rag_service import answer_question
    answer = answer_question(req.question, context_chunks)

    sources = [
        f"{doc.name}, chunk {c.get('chunk_index', i)}"
        for i, c in enumerate(context_chunks[:3])
    ]

    user_msg = ChatMessage(
        id=str(uuid.uuid4()),
        document_id=req.document_id,
        session_id=req.session_id,
        role="user",
        content=req.question,
    )
    ai_msg = ChatMessage(
        id=str(uuid.uuid4()),
        document_id=req.document_id,
        session_id=req.session_id,
        role="assistant",
        content=answer,
        sources=sources,
    )
    db.add(user_msg)
    db.add(ai_msg)
    db.commit()

    return {"answer": answer, "sources": sources, "context_chunks": len(context_chunks)}


@router.get("/chat/{session_id}/history")
def chat_history(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    msgs = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at.asc())
        .all()
    )
    return [
        {
            "id": m.id,
            "role": m.role,
            "content": m.content,
            "sources": m.sources or [],
            "created_at": str(m.created_at),
        }
        for m in msgs
    ]


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    # Remove from Qdrant
    if doc.collection_name:
        try:
            from qdrant_client import QdrantClient
            from config import settings
            client = QdrantClient(host=settings.QDRANT_HOST, port=settings.QDRANT_PORT)
            client.delete_collection(doc.collection_name)
        except Exception:
            pass

    _DOC_TEXT_CACHE.pop(document_id, None)
    db.delete(doc)
    db.commit()
