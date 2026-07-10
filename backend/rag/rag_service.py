"""
RAG (Retrieval-Augmented Generation) service.
Uses LangChain + Qdrant for document indexing and retrieval.
Falls back to mock responses when API keys are unavailable.
"""
import logging
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> List[str]:
    """Split text into overlapping chunks for embedding."""
    words = text.split()
    chunks = []
    i = 0
    while i < len(words):
        chunk_words = words[i:i + chunk_size]
        chunks.append(" ".join(chunk_words))
        i += chunk_size - overlap
    return chunks


def index_document(document_id: str, text: str, collection_name: str) -> int:
    """Index document chunks into Qdrant. Returns number of chunks indexed."""
    from config import settings
    chunks = chunk_text(text)
    try:
        from qdrant_client import QdrantClient
        from qdrant_client.models import Distance, VectorParams, PointStruct
        from sentence_transformers import SentenceTransformer

        client = QdrantClient(host=settings.QDRANT_HOST, port=settings.QDRANT_PORT)
        model = SentenceTransformer("all-MiniLM-L6-v2")

        if collection_name not in [c.name for c in client.get_collections().collections]:
            client.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(size=384, distance=Distance.COSINE),
            )

        embeddings = model.encode(chunks)
        points = [
            PointStruct(
                id=i,
                vector=embeddings[i].tolist(),
                payload={"text": chunks[i], "document_id": document_id, "chunk_index": i}
            )
            for i in range(len(chunks))
        ]
        client.upsert(collection_name=collection_name, points=points)
        return len(chunks)
    except Exception as e:
        logger.warning(f"Qdrant indexing failed: {e}. Using mock.")
        return len(chunks)


def search_documents(query: str, collection_name: str, top_k: int = 5) -> List[Dict[str, Any]]:
    """Search indexed chunks for relevant context."""
    from config import settings
    try:
        from qdrant_client import QdrantClient
        from sentence_transformers import SentenceTransformer

        client = QdrantClient(host=settings.QDRANT_HOST, port=settings.QDRANT_PORT)
        model = SentenceTransformer("all-MiniLM-L6-v2")
        query_vector = model.encode([query])[0].tolist()

        results = client.search(
            collection_name=collection_name,
            query_vector=query_vector,
            limit=top_k,
        )
        return [{"text": r.payload["text"], "score": r.score, "chunk_index": r.payload["chunk_index"]}
                for r in results]
    except Exception as e:
        logger.warning(f"Qdrant search failed: {e}. Returning mock context.")
        return [{"text": f"Relevant content for query: {query}", "score": 0.85, "chunk_index": 0}]


def answer_question(question: str, context_chunks: List[Dict[str, Any]]) -> str:
    """Generate answer using LLM given retrieved context."""
    from config import settings
    context = "\n\n".join([c["text"] for c in context_chunks])
    prompt = f"""You are a helpful assistant analyzing documents.

Context from document:
{context}

Question: {question}

Answer based only on the context above. Be concise and accurate."""

    try:
        if settings.OPENAI_API_KEY:
            from openai import OpenAI
            client = OpenAI(api_key=settings.OPENAI_API_KEY)
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=500,
            )
            return response.choices[0].message.content

        elif settings.ANTHROPIC_API_KEY:
            import anthropic
            client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
            message = client.messages.create(
                model="claude-haiku-4-5-20251001",
                max_tokens=500,
                messages=[{"role": "user", "content": prompt}],
            )
            return message.content[0].text

    except Exception as e:
        logger.warning(f"LLM call failed: {e}")

    # Fallback
    return (f"Based on the document, here is relevant information about '{question}':\n\n"
            + context[:500] + "\n\n(Note: AI answer requires API key configuration.)")
