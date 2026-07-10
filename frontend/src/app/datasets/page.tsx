"use client";
import { useState, useCallback } from "react";
import { useDropzone } from "react-dropzone";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { datasetsApi, projectsApi } from "@/lib/api";
import { motion } from "framer-motion";
import {
  Upload, Database, FileText, Trash2, Eye, BarChart3,
  AlertTriangle, CheckCircle2, TrendingUp, Table
} from "lucide-react";
import { formatBytes, timeAgo } from "@/lib/utils";
import toast from "react-hot-toast";

function QualityBadge({ score }: { score: number | null }) {
  if (!score) return null;
  const cls = score >= 80 ? "badge-success" : score >= 50 ? "badge-warning" : "badge-error";
  const label = score >= 80 ? "High" : score >= 50 ? "Medium" : "Low";
  return <span className={`badge ${cls}`}>{label} Quality ({score}%)</span>;
}

function DatasetDetail({ dataset }: { dataset: any }) {
  const analysis = dataset.analysis_result || {};
  const columns = analysis.columns || {};

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {[
          { label: "Rows", value: analysis.row_count?.toLocaleString() || "—" },
          { label: "Columns", value: analysis.column_count || "—" },
          { label: "Missing Values", value: analysis.missing_values_total || 0 },
          { label: "Quality Score", value: `${analysis.quality_score || 0}%` },
        ].map((s) => (
          <div key={s.label} className="bg-muted/40 rounded-xl px-4 py-3 text-center">
            <div className="text-xl font-black">{s.value}</div>
            <div className="text-xs text-muted-foreground mt-1">{s.label}</div>
          </div>
        ))}
      </div>

      {analysis.recommended_algorithms?.length > 0 && (
        <div className="bg-brand-500/5 border border-brand-500/20 rounded-xl p-4">
          <div className="text-xs font-semibold text-brand-600 dark:text-brand-400 mb-2 flex items-center gap-1">
            <TrendingUp className="w-3.5 h-3.5" /> AI Recommendations
          </div>
          <div className="flex flex-wrap gap-2">
            {analysis.recommended_algorithms.map((a: string) => (
              <span key={a} className="badge-info badge text-xs">{a}</span>
            ))}
          </div>
        </div>
      )}

      {Object.keys(columns).length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-border">
                {["Column", "Type", "Missing %", "Unique", "Min", "Max"].map((h) => (
                  <th key={h} className="text-left px-3 py-2 text-muted-foreground font-medium">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {Object.entries(columns).slice(0, 15).map(([col, info]: any) => (
                <tr key={col} className="table-row">
                  <td className="px-3 py-2 font-mono font-medium">{col}</td>
                  <td className="px-3 py-2">
                    <span className={info.type === "numeric" ? "badge-info badge" : "badge-neutral badge"}>{info.type}</span>
                  </td>
                  <td className="px-3 py-2">
                    <span className={info.missing_pct > 10 ? "text-amber-500" : "text-emerald-500"}>{info.missing_pct}%</span>
                  </td>
                  <td className="px-3 py-2 text-muted-foreground">{info.unique_count}</td>
                  <td className="px-3 py-2 font-mono text-muted-foreground">{info.min ?? "—"}</td>
                  <td className="px-3 py-2 font-mono text-muted-foreground">{info.max ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export default function DatasetsPage() {
  const qc = useQueryClient();
  const [projectId, setProjectId] = useState("");
  const [uploading, setUploading] = useState(false);
  const [selectedDataset, setSelectedDataset] = useState<any>(null);
  const [uploadForm, setUploadForm] = useState({ name: "", project_id: "" });

  const { data: projects = [] } = useQuery({
    queryKey: ["projects"],
    queryFn: () => projectsApi.list().then((r) => r.data),
  });
  const { data: datasets = [], isLoading } = useQuery({
    queryKey: ["datasets", projectId],
    queryFn: () => datasetsApi.list(projectId || undefined).then((r) => r.data),
  });

  const onDrop = useCallback(async (files: File[]) => {
    if (!files[0]) return;
    if (!uploadForm.project_id) { toast.error("Select a project first"); return; }
    setUploading(true);
    const fd = new FormData();
    fd.append("file", files[0]);
    fd.append("project_id", uploadForm.project_id);
    fd.append("name", uploadForm.name || files[0].name.replace(/\.[^.]+$/, ""));
    try {
      await datasetsApi.upload(fd);
      toast.success("Dataset uploaded and analyzed");
      qc.invalidateQueries({ queryKey: ["datasets"] });
    } catch (e: any) {
      toast.error(e?.response?.data?.detail || "Upload failed");
    } finally {
      setUploading(false);
    }
  }, [uploadForm, qc]);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { "text/csv": [".csv"], "application/vnd.ms-excel": [".xls", ".xlsx"], "application/json": [".json"], "application/zip": [".zip"] },
    multiple: false,
  });

  const handleDelete = async (id: string) => {
    if (!confirm("Delete this dataset?")) return;
    await datasetsApi.delete(id);
    qc.invalidateQueries({ queryKey: ["datasets"] });
    toast.success("Dataset deleted");
    if (selectedDataset?.id === id) setSelectedDataset(null);
  };

  return (
    <div className="p-6 md:p-8 animate-fade-in">
      <div className="mb-8">
        <h1 className="text-2xl font-black">Dataset Studio</h1>
        <p className="text-muted-foreground text-sm mt-1">Upload, analyze, and manage your training data.</p>
      </div>

      <div className="grid lg:grid-cols-5 gap-6">
        {/* Upload + list */}
        <div className="lg:col-span-2 space-y-4">
          {/* Upload card */}
          <div className="glass-card p-5">
            <h2 className="font-bold text-sm mb-4 flex items-center gap-2">
              <Upload className="w-4 h-4 text-brand-500" /> Upload Dataset
            </h2>
            <div className="space-y-3 mb-4">
              <select className="input-field text-sm" value={uploadForm.project_id}
                onChange={(e) => setUploadForm({ ...uploadForm, project_id: e.target.value })}>
                <option value="">Select project...</option>
                {projects.map((p: any) => <option key={p.id} value={p.id}>{p.name}</option>)}
              </select>
              <input className="input-field text-sm" placeholder="Dataset name (optional)"
                value={uploadForm.name} onChange={(e) => setUploadForm({ ...uploadForm, name: e.target.value })} />
            </div>
            <div {...getRootProps()} className={`border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-colors ${isDragActive ? "border-brand-500 bg-brand-500/5" : "border-border hover:border-brand-500/50"}`}>
              <input {...getInputProps()} />
              <Database className="w-8 h-8 text-muted-foreground/40 mx-auto mb-3" />
              {uploading ? (
                <div className="text-sm text-brand-500 font-medium animate-pulse">Uploading & analyzing...</div>
              ) : isDragActive ? (
                <div className="text-sm text-brand-500 font-medium">Drop file here</div>
              ) : (
                <>
                  <p className="text-sm font-medium mb-1">Drop file or click to browse</p>
                  <p className="text-xs text-muted-foreground">CSV, Excel, JSON, ZIP supported</p>
                </>
              )}
            </div>
          </div>

          {/* Filter */}
          <div className="flex gap-2">
            <select className="input-field text-sm flex-1" value={projectId} onChange={(e) => setProjectId(e.target.value)}>
              <option value="">All projects</option>
              {projects.map((p: any) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
          </div>

          {/* Dataset list */}
          <div className="space-y-2">
            {isLoading ? (
              [...Array(4)].map((_, i) => <div key={i} className="glass-card h-16 animate-pulse bg-muted/40" />)
            ) : datasets.length === 0 ? (
              <div className="text-center py-12 text-muted-foreground text-sm">No datasets yet</div>
            ) : datasets.map((d: any) => (
              <div key={d.id}
                onClick={() => setSelectedDataset(d)}
                className={`glass-card p-4 cursor-pointer transition-all duration-200 hover:shadow-glow-sm ${selectedDataset?.id === d.id ? "border-brand-500/40" : ""}`}>
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3 min-w-0">
                    <FileText className="w-4 h-4 text-brand-500 shrink-0" />
                    <div className="min-w-0">
                      <p className="text-sm font-medium truncate">{d.name}</p>
                      <p className="text-xs text-muted-foreground">{formatBytes(d.file_size)} · {timeAgo(d.created_at)}</p>
                    </div>
                  </div>
                  <button onClick={(e) => { e.stopPropagation(); handleDelete(d.id); }}
                    className="w-6 h-6 rounded-lg hover:bg-rose-500/10 flex items-center justify-center text-muted-foreground hover:text-rose-500 shrink-0">
                    <Trash2 className="w-3 h-3" />
                  </button>
                </div>
                {d.quality_score && (
                  <div className="mt-2">
                    <div className="flex justify-between text-xs text-muted-foreground mb-1">
                      <span>Quality</span><span>{d.quality_score}%</span>
                    </div>
                    <div className="h-1 bg-muted rounded-full overflow-hidden">
                      <div className={`h-full rounded-full ${d.quality_score >= 80 ? "bg-emerald-500" : d.quality_score >= 50 ? "bg-amber-500" : "bg-rose-500"}`}
                        style={{ width: `${d.quality_score}%` }} />
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>

        {/* Analysis panel */}
        <div className="lg:col-span-3">
          {selectedDataset ? (
            <motion.div initial={{ opacity: 0, x: 10 }} animate={{ opacity: 1, x: 0 }} className="glass-card p-6">
              <div className="flex items-start justify-between mb-4">
                <div>
                  <h2 className="font-bold text-base">{selectedDataset.name}</h2>
                  <p className="text-xs text-muted-foreground mt-0.5">{formatBytes(selectedDataset.file_size)} · {selectedDataset.file_type?.toUpperCase()}</p>
                </div>
                <QualityBadge score={selectedDataset.quality_score} />
              </div>
              <DatasetDetail dataset={selectedDataset} />
            </motion.div>
          ) : (
            <div className="glass-card p-12 flex flex-col items-center justify-center h-full text-center">
              <BarChart3 className="w-12 h-12 text-muted-foreground/20 mb-4" />
              <p className="text-muted-foreground text-sm">Select a dataset to view analysis</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
