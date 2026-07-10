"use client";
import { useState, useEffect } from "react";
import { motion } from "framer-motion";
import {
  Boxes, GitBranch, Container, RotateCcw, Play,
  CheckCircle2, Clock, XCircle, Plus, Trash2,
  Database, Package, Rocket, Zap, RefreshCw
} from "lucide-react";
import api from "@/lib/api";
import toast from "react-hot-toast";

const STATUS_STYLE: Record<string, { icon: any; color: string; bg: string }> = {
  completed: { icon: CheckCircle2, color: "text-emerald-500", bg: "bg-emerald-500/10" },
  running: { icon: Clock, color: "text-brand-500", bg: "bg-brand-500/10" },
  idle: { icon: Clock, color: "text-muted-foreground", bg: "bg-muted/40" },
  pending: { icon: Clock, color: "text-amber-500", bg: "bg-amber-500/10" },
  failed: { icon: XCircle, color: "text-rose-500", bg: "bg-rose-500/10" },
};

const STAGE_ICONS: Record<string, any> = {
  dataset: Database,
  preprocessing: Zap,
  training: Package,
  evaluation: CheckCircle2,
  deployment: Rocket,
};

export default function MLOpsPage() {
  const [pipelines, setPipelines] = useState<any[]>([]);
  const [selected, setSelected] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState<string | null>(null);
  const [projects, setProjects] = useState<any[]>([]);
  const [showCreate, setShowCreate] = useState(false);
  const [newPipeline, setNewPipeline] = useState({ name: "", project_id: "" });

  async function fetchPipelines() {
    setLoading(true);
    try {
      const [pipRes, projRes] = await Promise.all([
        api.get("/api/pipelines/"),
        api.get("/api/projects/"),
      ]);
      setPipelines(pipRes.data || []);
      setProjects(projRes.data || []);
      if (pipRes.data?.length > 0 && !selected) setSelected(pipRes.data[0]);
    } catch { }
    finally { setLoading(false); }
  }

  useEffect(() => { fetchPipelines(); }, []);

  // Poll running pipelines
  useEffect(() => {
    const interval = setInterval(async () => {
      const hasRunning = pipelines.some(p => p.status === "running");
      if (hasRunning) fetchPipelines();
    }, 5000);
    return () => clearInterval(interval);
  }, [pipelines]);

  async function runPipeline(id: string) {
    setRunning(id);
    try {
      await api.post(`/api/pipelines/${id}/run`);
      toast.success("Pipeline started");
      setTimeout(fetchPipelines, 1000);
    } catch (e: any) {
      toast.error(e?.response?.data?.detail || "Failed to start");
    } finally {
      setRunning(null);
    }
  }

  async function deletePipeline(id: string) {
    try {
      await api.delete(`/api/pipelines/${id}`);
      setPipelines(prev => prev.filter(p => p.id !== id));
      if (selected?.id === id) setSelected(null);
      toast.success("Pipeline deleted");
    } catch { toast.error("Delete failed"); }
  }

  async function createPipeline() {
    if (!newPipeline.name || !newPipeline.project_id) {
      return toast.error("Name and project required");
    }
    try {
      const res = await api.post("/api/pipelines/", {
        ...newPipeline,
        stages: [
          { id: "stage_1", name: "Data Ingestion", type: "dataset", config: {}, depends_on: [] },
          { id: "stage_2", name: "Preprocessing", type: "preprocessing", config: {}, depends_on: ["stage_1"] },
          { id: "stage_3", name: "Model Training", type: "training", config: { algorithm: "random_forest" }, depends_on: ["stage_2"] },
          { id: "stage_4", name: "Evaluation", type: "evaluation", config: {}, depends_on: ["stage_3"] },
        ],
      });
      setPipelines(prev => [res.data, ...prev]);
      setSelected(res.data);
      setShowCreate(false);
      setNewPipeline({ name: "", project_id: "" });
      toast.success("Pipeline created");
    } catch (e: any) {
      toast.error(e?.response?.data?.detail || "Creation failed");
    }
  }

  const statusInfo = (status: string) => STATUS_STYLE[status] || STATUS_STYLE.idle;

  return (
    <div className="p-6 md:p-8 animate-fade-in">
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-2xl font-black">MLOps Center</h1>
          <p className="text-muted-foreground text-sm mt-1">Build, run, and monitor ML pipelines.</p>
        </div>
        <div className="flex gap-2">
          <button onClick={fetchPipelines} className="btn-secondary text-sm flex items-center gap-2">
            <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
          </button>
          <button onClick={() => setShowCreate(true)} className="btn-primary text-sm flex items-center gap-2">
            <Plus className="w-4 h-4" /> New Pipeline
          </button>
        </div>
      </div>

      {showCreate && (
        <div className="glass-card p-5 mb-6 space-y-4">
          <h2 className="font-bold text-sm">Create Pipeline</h2>
          <div className="grid md:grid-cols-2 gap-4">
            <div>
              <label className="text-xs font-medium text-muted-foreground mb-1 block">Name</label>
              <input className="input-field" placeholder="my_ml_pipeline"
                value={newPipeline.name} onChange={e => setNewPipeline(p => ({ ...p, name: e.target.value }))} />
            </div>
            <div>
              <label className="text-xs font-medium text-muted-foreground mb-1 block">Project</label>
              <select className="input-field" value={newPipeline.project_id}
                onChange={e => setNewPipeline(p => ({ ...p, project_id: e.target.value }))}>
                <option value="">Select project</option>
                {projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
              </select>
            </div>
          </div>
          <div className="flex gap-2">
            <button onClick={createPipeline} className="btn-primary text-sm">Create</button>
            <button onClick={() => setShowCreate(false)} className="btn-secondary text-sm">Cancel</button>
          </div>
        </div>
      )}

      <div className="grid lg:grid-cols-3 gap-6">
        {/* Pipeline List */}
        <div className="lg:col-span-1 space-y-2">
          <h3 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider mb-3">
            Pipelines ({pipelines.length})
          </h3>
          {loading ? (
            [1,2,3].map(i => <div key={i} className="h-16 glass-card animate-pulse" />)
          ) : pipelines.length === 0 ? (
            <div className="glass-card p-6 text-center text-muted-foreground text-sm">
              No pipelines yet. Create one to get started.
            </div>
          ) : (
            pipelines.map(p => {
              const { icon: StatusIcon, color, bg } = statusInfo(p.status);
              return (
                <button key={p.id} onClick={() => setSelected(p)}
                  className={`w-full text-left glass-card p-4 transition-all hover:shadow-glow ${
                    selected?.id === p.id ? "border-brand-500/40 bg-brand-500/5" : ""
                  }`}>
                  <div className="flex items-center justify-between mb-1">
                    <span className="text-sm font-medium truncate">{p.name}</span>
                    <div className={`flex items-center gap-1 text-xs ${color}`}>
                      <StatusIcon className="w-3 h-3" />
                      {p.status}
                    </div>
                  </div>
                  <div className="text-xs text-muted-foreground">
                    {p.stages?.length || 0} stages · {p.run_count} runs
                  </div>
                </button>
              );
            })
          )}
        </div>

        {/* Pipeline Detail */}
        <div className="lg:col-span-2 space-y-4">
          {selected ? (
            <>
              <div className="glass-card p-5">
                <div className="flex items-center justify-between mb-5">
                  <div>
                    <h2 className="font-bold flex items-center gap-2">
                      <Boxes className="w-4 h-4 text-brand-500" />
                      {selected.name}
                    </h2>
                    <p className="text-xs text-muted-foreground mt-1">
                      {selected.run_count} total runs
                      {selected.last_run_at && ` · Last run: ${new Date(selected.last_run_at).toLocaleString()}`}
                    </p>
                  </div>
                  <div className="flex gap-2">
                    <button
                      onClick={() => runPipeline(selected.id)}
                      disabled={running === selected.id || selected.status === "running"}
                      className="btn-primary text-xs px-3 py-1.5 flex items-center gap-1.5 disabled:opacity-50"
                    >
                      {running === selected.id || selected.status === "running" ? (
                        <><RefreshCw className="w-3 h-3 animate-spin" /> Running...</>
                      ) : (
                        <><Play className="w-3 h-3" /> Run</>
                      )}
                    </button>
                    <button onClick={() => deletePipeline(selected.id)}
                      className="btn-secondary text-xs px-3 py-1.5 text-rose-400 hover:text-rose-300">
                      <Trash2 className="w-3 h-3" />
                    </button>
                  </div>
                </div>

                {/* Stages */}
                <div className="relative">
                  {(selected.stages || []).map((stage: any, idx: number) => {
                    const stageResult = selected.last_run_metrics?.stages?.[stage.id];
                    const StageIcon = STAGE_ICONS[stage.type] || Boxes;
                    const stagePassed = stageResult?.status === "completed";
                    const stageFailed = stageResult?.status === "failed";

                    return (
                      <div key={stage.id} className="flex items-start gap-4 pb-4 last:pb-0">
                        <div className="flex flex-col items-center">
                          <div className={`w-8 h-8 rounded-full flex items-center justify-center ${
                            stagePassed ? "bg-emerald-500/20" :
                            stageFailed ? "bg-rose-500/20" :
                            selected.status === "running" && idx === 2 ? "bg-brand-500/20 animate-pulse" :
                            "bg-muted/30"
                          }`}>
                            <StageIcon className={`w-4 h-4 ${
                              stagePassed ? "text-emerald-500" :
                              stageFailed ? "text-rose-500" :
                              selected.status === "running" && idx === 2 ? "text-brand-500" :
                              "text-muted-foreground"
                            }`} />
                          </div>
                          {idx < (selected.stages?.length || 0) - 1 && (
                            <div className={`w-px h-6 mt-1 ${stagePassed ? "bg-emerald-500/40" : "bg-border/40"}`} />
                          )}
                        </div>
                        <div className="flex-1 pt-1">
                          <div className="flex items-center justify-between">
                            <span className="text-sm font-medium">{stage.name}</span>
                            {stageResult && (
                              <span className={`text-xs ${stagePassed ? "text-emerald-400" : stageFailed ? "text-rose-400" : "text-muted-foreground"}`}>
                                {stageResult.status}
                              </span>
                            )}
                          </div>
                          <p className="text-xs text-muted-foreground capitalize">{stage.type}</p>
                          {stageResult?.metrics && Object.keys(stageResult.metrics).length > 0 && (
                            <div className="mt-1 flex gap-3">
                              {Object.entries(stageResult.metrics).slice(0, 3).map(([k, v]) => (
                                <span key={k} className="text-xs text-brand-400">
                                  {k}: {typeof v === "number" ? v.toFixed(3) : String(v)}
                                </span>
                              ))}
                            </div>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* Last run metrics */}
              {selected.last_run_metrics?.error && (
                <div className="glass-card p-4 border-rose-500/30 bg-rose-500/5">
                  <p className="text-sm text-rose-400 font-medium">Pipeline Error</p>
                  <p className="text-xs text-rose-300 mt-1">{selected.last_run_metrics.error}</p>
                </div>
              )}
            </>
          ) : (
            <div className="glass-card p-12 text-center text-muted-foreground">
              <Boxes className="w-10 h-10 mx-auto mb-3 opacity-30" />
              <p className="text-sm">Select a pipeline to view details</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
