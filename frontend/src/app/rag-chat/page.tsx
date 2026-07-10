"use client";
import { useState, useRef, useEffect, useCallback } from "react";
import { useDropzone } from "react-dropzone";
import { motion, AnimatePresence } from "framer-motion";
import {
  MessageSquare, Upload, FileText, Send, Bot, User,
  Loader2, Trash2, BookOpen, RefreshCw
} from "lucide-react";
import api from "@/lib/api";
import toast from "react-hot-toast";
import ReactMarkdown from "react-markdown";

interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources?: string[];
  timestamp: Date;
}

const SESSION_ID = `session_${Date.now()}_${Math.random().toString(36).slice(2)}`;

const STARTER_QUESTIONS = [
  "Summarize this document",
  "What are the key findings?",
  "List all action items",
  "What are the main risks mentioned?",
];

export default function RAGChatPage() {
  const [documents, setDocuments] = useState<any[]>([]);
  const [activeDoc, setActiveDoc] = useState<any>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [loadingDocs, setLoadingDocs] = useState(true);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function fetchDocuments() {
    setLoadingDocs(true);
    try {
      const res = await api.get("/api/rag/documents");
      setDocuments(res.data || []);
    } catch {
      setDocuments([]);
    } finally {
      setLoadingDocs(false);
    }
  }

  async function loadHistory(docId: string) {
    try {
      const res = await api.get(`/api/rag/chat/${SESSION_ID}/history`);
      const msgs: Message[] = res.data
        .filter((m: any) => m.content)
        .map((m: any) => ({
          id: m.id,
          role: m.role,
          content: m.content,
          sources: m.sources || [],
          timestamp: new Date(m.created_at),
        }));
      setMessages(msgs);
    } catch {
      setMessages([]);
    }
  }

  useEffect(() => { fetchDocuments(); }, []);

  const onDrop = useCallback(async (files: File[]) => {
    if (!files[0]) return;
    setUploading(true);
    const formData = new FormData();
    formData.append("file", files[0]);
    try {
      const res = await api.post("/api/rag/documents/upload", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      const doc = res.data;
      setDocuments((prev) => [doc, ...prev]);
      setActiveDoc(doc);
      setMessages([{
        id: "sys_" + doc.id,
        role: "assistant",
        content: `Document **${doc.name}** has been indexed into ${doc.chunk_count} chunks. You can now ask me anything about it!`,
        timestamp: new Date(),
      }]);
      toast.success(`Document indexed: ${doc.chunk_count} chunks`);
    } catch (e: any) {
      toast.error(e?.response?.data?.detail || "Upload failed");
    } finally {
      setUploading(false);
    }
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      "application/pdf": [".pdf"],
      "application/vnd.openxmlformats-officedocument.wordprocessingml.document": [".docx"],
      "text/plain": [".txt", ".md"],
      "text/csv": [".csv"],
    },
    multiple: false,
  });

  async function sendMessage(text?: string) {
    const question = text || input;
    if (!question.trim() || !activeDoc) return;

    const userMsg: Message = {
      id: Date.now().toString(),
      role: "user",
      content: question,
      timestamp: new Date(),
    };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setLoading(true);

    try {
      const res = await api.post("/api/rag/chat", {
        session_id: SESSION_ID,
        document_id: activeDoc.id,
        question,
      });
      const aiMsg: Message = {
        id: (Date.now() + 1).toString(),
        role: "assistant",
        content: res.data.answer,
        sources: res.data.sources || [],
        timestamp: new Date(),
      };
      setMessages((prev) => [...prev, aiMsg]);
    } catch (e: any) {
      const errorMsg: Message = {
        id: (Date.now() + 1).toString(),
        role: "assistant",
        content: "I encountered an error answering your question. Please try again.",
        timestamp: new Date(),
      };
      setMessages((prev) => [...prev, errorMsg]);
      toast.error(e?.response?.data?.detail || "Chat failed");
    } finally {
      setLoading(false);
    }
  }

  async function deleteDocument(docId: string) {
    try {
      await api.delete(`/api/rag/documents/${docId}`);
      setDocuments((prev) => prev.filter((d) => d.id !== docId));
      if (activeDoc?.id === docId) {
        setActiveDoc(null);
        setMessages([]);
      }
      toast.success("Document deleted");
    } catch {
      toast.error("Delete failed");
    }
  }

  function selectDoc(doc: any) {
    setActiveDoc(doc);
    setMessages([{
      id: "sel_" + doc.id,
      role: "assistant",
      content: `Switched to **${doc.name}** (${doc.chunk_count} chunks, ${doc.is_indexed ? "indexed" : "not indexed"}). Ask me anything!`,
      timestamp: new Date(),
    }]);
  }

  return (
    <div className="p-6 h-[calc(100vh-4rem)] flex flex-col">
      <div className="mb-4 shrink-0">
        <h1 className="text-2xl font-bold text-white">Document Chat</h1>
        <p className="text-sm text-gray-400 mt-0.5">Upload documents and chat with them using RAG-powered AI.</p>
      </div>

      <div className="flex flex-1 gap-4 min-h-0">
        {/* Sidebar */}
        <div className="w-64 shrink-0 flex flex-col gap-3">
          {/* Upload zone */}
          <div
            {...getRootProps()}
            className={`p-4 border-2 border-dashed rounded-xl cursor-pointer text-center transition-colors bg-surface-2 ${
              isDragActive ? "border-brand-500 bg-brand-500/5" : "border-white/15 hover:border-brand-500/40"
            }`}
          >
            <input {...getInputProps()} />
            {uploading ? (
              <>
                <Loader2 className="w-6 h-6 text-brand-500 animate-spin mx-auto mb-2" />
                <p className="text-xs text-brand-400 animate-pulse">Indexing document...</p>
              </>
            ) : (
              <>
                <Upload className="w-6 h-6 text-gray-500 mx-auto mb-2" />
                <p className="text-xs text-gray-400">Drop PDF, DOCX, TXT</p>
                <p className="text-xs text-gray-600 mt-1">or click to browse</p>
              </>
            )}
          </div>

          {/* Document list */}
          <div className="flex-1 bg-surface-2 border border-white/8 rounded-xl p-3 overflow-y-auto">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-semibold text-gray-400">Documents ({documents.length})</span>
              <button onClick={fetchDocuments} className="text-gray-500 hover:text-gray-300">
                <RefreshCw className="w-3 h-3" />
              </button>
            </div>

            {loadingDocs ? (
              <div className="space-y-2">
                {[1,2,3].map(i => <div key={i} className="h-10 bg-surface-3 rounded animate-pulse" />)}
              </div>
            ) : documents.length === 0 ? (
              <p className="text-xs text-gray-600 text-center py-4">No documents yet</p>
            ) : (
              <div className="space-y-1">
                {documents.map((doc) => (
                  <div
                    key={doc.id}
                    className={`group flex items-center gap-2 p-2 rounded-lg cursor-pointer transition-colors ${
                      activeDoc?.id === doc.id ? "bg-brand-500/15 border border-brand-500/30" : "hover:bg-surface-3"
                    }`}
                    onClick={() => selectDoc(doc)}
                  >
                    <FileText className="w-3.5 h-3.5 text-gray-400 flex-shrink-0" />
                    <div className="flex-1 min-w-0">
                      <p className="text-xs text-gray-300 truncate">{doc.name}</p>
                      <p className="text-xs text-gray-600">{doc.chunk_count} chunks</p>
                    </div>
                    <button
                      onClick={(e) => { e.stopPropagation(); deleteDocument(doc.id); }}
                      className="opacity-0 group-hover:opacity-100 text-gray-600 hover:text-red-400 transition-all"
                    >
                      <Trash2 className="w-3 h-3" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Chat area */}
        <div className="flex-1 flex flex-col min-w-0 bg-surface-2 border border-white/8 rounded-xl">
          {/* Messages */}
          <div className="flex-1 overflow-y-auto p-4 space-y-4">
            {!activeDoc ? (
              <div className="h-full flex flex-col items-center justify-center text-center">
                <BookOpen className="w-12 h-12 text-gray-600 mb-4" />
                <h3 className="text-lg font-semibold text-gray-400">Upload a document to start</h3>
                <p className="text-sm text-gray-600 mt-2">Supports PDF, DOCX, TXT files</p>
              </div>
            ) : messages.length === 0 ? (
              <div className="h-full flex flex-col items-center justify-center">
                <p className="text-sm text-gray-500 mb-4">Try asking:</p>
                <div className="flex flex-wrap gap-2 justify-center">
                  {STARTER_QUESTIONS.map((q) => (
                    <button
                      key={q}
                      onClick={() => sendMessage(q)}
                      className="px-3 py-2 bg-surface-3 border border-white/10 rounded-lg text-sm text-gray-300 hover:bg-surface-3/80 hover:border-brand-500/30 transition-all"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((msg) => (
                <div
                  key={msg.id}
                  className={`flex gap-3 ${msg.role === "user" ? "flex-row-reverse" : ""}`}
                >
                  <div className={`w-7 h-7 rounded-full flex items-center justify-center flex-shrink-0 ${
                    msg.role === "assistant" ? "bg-brand-500/20" : "bg-surface-3"
                  }`}>
                    {msg.role === "assistant" ? (
                      <Bot className="w-4 h-4 text-brand-400" />
                    ) : (
                      <User className="w-4 h-4 text-gray-400" />
                    )}
                  </div>
                  <div className={`max-w-[80%] ${msg.role === "user" ? "items-end" : "items-start"} flex flex-col gap-1`}>
                    <div className={`px-4 py-3 rounded-xl text-sm leading-relaxed ${
                      msg.role === "assistant"
                        ? "bg-surface-3 text-gray-200"
                        : "bg-brand-600 text-white"
                    }`}>
                      <div className="prose prose-sm prose-invert max-w-none">
                        <ReactMarkdown>{msg.content}</ReactMarkdown>
                      </div>
                    </div>
                    {msg.sources && msg.sources.length > 0 && (
                      <div className="flex flex-wrap gap-1 px-1">
                        {msg.sources.map((src, i) => (
                          <span key={i} className="text-xs bg-surface-3 text-gray-500 px-2 py-0.5 rounded-full border border-white/5">
                            📄 {src}
                          </span>
                        ))}
                      </div>
                    )}
                    <span className="text-xs text-gray-600 px-1">
                      {msg.timestamp.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                    </span>
                  </div>
                </div>
              ))
            )}
            {loading && (
              <div className="flex gap-3">
                <div className="w-7 h-7 rounded-full bg-brand-500/20 flex items-center justify-center">
                  <Bot className="w-4 h-4 text-brand-400" />
                </div>
                <div className="bg-surface-3 px-4 py-3 rounded-xl">
                  <div className="flex gap-1">
                    {[0,1,2].map(i => (
                      <div
                        key={i}
                        className="w-2 h-2 bg-gray-500 rounded-full animate-bounce"
                        style={{ animationDelay: `${i * 0.15}s` }}
                      />
                    ))}
                  </div>
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          {/* Input */}
          <div className="p-4 border-t border-white/8">
            <div className="flex gap-2">
              <input
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendMessage(); } }}
                placeholder={activeDoc ? `Ask about ${activeDoc.name}...` : "Upload a document first"}
                disabled={!activeDoc || loading}
                className="flex-1 bg-surface-3 border border-white/10 rounded-lg px-4 py-2.5 text-sm text-white placeholder-gray-500 focus:outline-none focus:border-brand-500/50 disabled:opacity-50"
              />
              <button
                onClick={() => sendMessage()}
                disabled={!input.trim() || !activeDoc || loading}
                className="px-4 py-2.5 bg-brand-600 hover:bg-brand-700 rounded-lg text-white disabled:opacity-40 transition-colors"
              >
                <Send className="w-4 h-4" />
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
