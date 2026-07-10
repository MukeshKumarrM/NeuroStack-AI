"use client";
import { useState, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Rocket, Globe, Copy, CheckCircle2, XCircle, Clock,
  Code2, Activity, Key, ExternalLink, Plus, Zap,
  Trash2, RefreshCw, Square, Play, Package, AlertCircle
} from "lucide-react";
import toast from "react-hot-toast";
import api from "@/lib/api";

const STATUS_STYLE: Record<string, { cls: string; icon: any; dot: string }> = {
  running:  { cls: "badge-success", icon: CheckCircle2, dot: "bg-emerald-500 animate-pulse" },
  stopped:  { cls: "badge-neutral", icon: XCircle,      dot: "bg-gray-500" },
  failed:   { cls: "badge-error",   icon: AlertCircle,  dot: "bg-rose-500" },
  pending:  { cls: "badge-info",    icon: Clock,        dot: "bg-blue-500 animate-pulse" },
};

interface DeployForm {
  name: string;
  project_id: string;
  model_id: string;
  replicas: number;
}

export default function DeployPage() {
  const [deployments, setDeployments] = useState<any[]>([]);
  const [selected, setSelected] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [copied, setCopied] = useState(false);
  const [showCreate, setShowCreate] = useState(false);
  const [projects, setProjects] = useState<any[]>([]);
  const [models, setModels] = useState<any[]>([]);
  const [creating, setCreating] = useState(false);
  const [testInput, setTestInput] = useState('{"features": [1.0, 2.0, 3.0]}');
  const [testResult, setTestResult] = useState<any>(null);
  const [testing, setTesting] = useState(false);
  const [form, setForm] = useState<DeployForm>({
    name: "", project_id: "", model_id: "", replicas: 1,
  });

  async function fetchAll() {
    setLoading(true);
    try {
      const [dRes, pRes, mRes] = await Promise.all([
        api.get("/api/deploy/"),
        api.get("/api/projects/"),
        api.get("/api/models/"),
      ]);
      const deps = dRes.data || [];
      setDeployments(deps);
      setProjects(pRes.data || []);
      setModels(mRes.data || []);
      if (deps.length > 0 && !selected) setSelected(deps[0]);
    } catch { toast.error("Failed to load deployments"); }
    finally { setLoading(false); }
  }

  useEffect(() => { fetchAll(); }, []);

  // Auto-refresh running deployments
  useEffect(() => {
    const iv = setInterval(() => {
      if (deployments.some(d => d.status === "pending")) fetchAll();
    }, 5000);
    return () => clearInterval(iv);
  }, [deployments]);

  async function createDeployment() {
    if (!form.name || !form.project_id || !form.model_id) {
      return toast.error("Name, project, and model are required");
    }
    setCreating(true);
    try {
      const res = await api.post("/api/deploy/", {
        name: form.name,
        project_id: form.project_id,
        model_id: form.model_id,
        config: { replicas: form.replicas },
      });
      setDeployments(prev => [res.data, ...prev]);
      setSelected(res.data);
      setShowCreate(false);
      setForm({ name: "", project_id: "", model_id: "", replicas: 1 });
      toast.success("Deployment created!");
    } catch (e: any) {
      toast.error(e?.response?.data?.detail || "Deploy failed");
    } finally { setCreating(false); }
  }

  async function startDeployment(id: string) {
    try {
      const res = await api.post(`/api/deploy/${id}/start`);
      setDeployments(prev => prev.map(d => d.id === id ? res.data : d));
      setSelected((s: any) => s?.id === id ? res.data : s);
      toast.success("Deployment started");
    } catch (e: any) { toast.error(e?.response?.data?.detail || "Failed"); }
  }

  async function stopDeployment(id: string) {
    try {
      const res = await api.post(`/api/deploy/${id}/stop`);
      setDeployments(prev => prev.map(d => d.id === id ? res.data : d));
      setSelected((s: any) => s?.id === id ? res.data : s);
      toast.success("Deployment stopped");
    } catch (e: any) { toast.error(e?.response?.data?.detail || "Failed"); }
  }

  async function deleteDeployment(id: string) {
    try {
      await api.delete(`/api/deploy/${id}`);
      const remaining = deployments.filter(d => d.id !== id);
      setDeployments(remaining);
      setSelected(remaining[0] || null);
      toast.success("Deleted");
    } catch { toast.error("Delete failed"); }
  }

  async function runTest() {
    if (!selected) return;
    setTesting(true);
    setTestResult(null);
    try {
      const body = JSON.parse(testInput);
      const res = await api.post(`/api/deploy/${selected.id}/predict`, body);
      setTestResult({ success: true, data: res.data });
    } catch (e: any) {
      setTestResult({ success: false, error: e?.response?.data || e.message });
    } finally { setTesting(false); }
  }

  function copyText(text: string, label = "Copied!") {
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
    toast.success(label);
  }

  const modelsByProject = models.filter(m => !form.project_id || m.project_id === form.project_id);

  return (
    <div className="p-6 md:p-8 animate-fade-in">
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-2xl font-black">Deployment Center</h1>
          <p className="text-muted-foreground text-sm mt-1">Deploy trained models as production REST APIs.</p>
        </div>
        <div className="flex gap-2">
          <button onClick={fetchAll} className="btn-secondary text-sm flex items-center gap-2">
            <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
          </button>
          <button onClick={() => setShowCreate(true)} className="btn-primary flex items-center gap-2 text-sm">
            <Plus className="w-4 h-4" /> Deploy Model
          </button>
        </div>
      </div>

      {/* Create form */}
      <AnimatePresence>
        {showCreate && (
          <motion.div initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -10 }}
            className="glass-card p-5 mb-6 space-y-4">
            <h2 className="font-bold text-sm flex items-center gap-2">
              <Rocket className="w-4 h-4 text-brand-500" /> New Deployment
            </h2>
            <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-3">
              <div>
                <label className="text-xs text-muted-foreground mb-1 block">Deployment Name</label>
                <input className="input-field text-sm" placeholder="my-model-api"
                  value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))} />
              </div>
              <div>
                <label className="text-xs text-muted-foreground mb-1 block">Project</label>
                <select className="input-field text-sm" value={form.project_id}
                  onChange={e => setForm(f => ({ ...f, project_id: e.target.value, model_id: "" }))}>
                  <option value="">Select project</option>
                  {projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
                </select>
              </div>
              <div>
                <label className="text-xs text-muted-foreground mb-1 block">Model</label>
                <select className="input-field text-sm" value={form.model_id}
                  onChange={e => setForm(f => ({ ...f, model_id: e.target.value }))}>
                  <option value="">Select model</option>
                  {modelsByProject.map(m => (
                    <option key={m.id} value={m.id}>
                      {m.name} {m.accuracy ? `(${(m.accuracy*100).toFixed(1)}%)` : ""}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-xs text-muted-foreground mb-1 block">Replicas</label>
                <input type="number" min={1} max={10} className="input-field text-sm"
                  value={form.replicas} onChange={e => setForm(f => ({ ...f, replicas: Number(e.target.value) }))} />
              </div>
            </div>
            <div className="flex gap-2">
              <button onClick={createDeployment} disabled={creating}
                className="btn-primary text-sm flex items-center gap-2 disabled:opacity-60">
                {creating ? <><RefreshCw className="w-3.5 h-3.5 animate-spin" /> Deploying...</> : <><Rocket className="w-3.5 h-3.5" /> Deploy</>}
              </button>
              <button onClick={() => setShowCreate(false)} className="btn-secondary text-sm">Cancel</button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {loading && deployments.length === 0 ? (
        <div className="grid lg:grid-cols-5 gap-6">
          <div className="lg:col-span-2 space-y-3">
            {[1,2,3].map(i => <div key={i} className="glass-card h-24 animate-pulse" />)}
          </div>
        </div>
      ) : deployments.length === 0 ? (
        <div className="glass-card p-12 text-center">
          <Rocket className="w-10 h-10 text-muted-foreground mx-auto mb-3 opacity-30" />
          <p className="text-muted-foreground text-sm">No deployments yet.</p>
          <p className="text-xs text-muted-foreground mt-1">Train a model first, then deploy it here.</p>
        </div>
      ) : (
        <div className="grid lg:grid-cols-5 gap-6">
          {/* List */}
          <div className="lg:col-span-2 space-y-3">
            {deployments.map((d, i) => {
              const { cls, icon: Icon, dot } = STATUS_STYLE[d.status] || STATUS_STYLE.stopped;
              return (
                <motion.div key={d.id} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: i * 0.05 }}
                  onClick={() => setSelected(d)}
                  className={`glass-card p-4 cursor-pointer transition-all hover:shadow-glow-sm ${
                    selected?.id === d.id ? "border-brand-500/40 bg-brand-500/5" : ""
                  }`}>
                  <div className="flex items-start gap-3">
                    <div className="w-9 h-9 rounded-xl bg-brand-500/10 flex items-center justify-center shrink-0">
                      <Rocket className="w-4 h-4 text-brand-500" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-sm truncate">{d.name}</span>
                        <span className="flex items-center gap-1">
                          <span className={`w-1.5 h-1.5 rounded-full ${dot}`} />
                          <span className={`badge ${cls} text-xs`}>{d.status}</span>
                        </span>
                      </div>
                      <div className="flex items-center gap-3 mt-1.5 text-xs text-muted-foreground">
                        <span className="flex items-center gap-1">
                          <Activity className="w-3 h-3" />
                          {d.avg_latency_ms ? `${Math.round(d.avg_latency_ms)}ms` : "—"}
                        </span>
                        <span>{((d.request_count || 0) / 1000).toFixed(1)}K req</span>
                        <span className={d.error_rate > 0.05 ? "text-rose-400" : "text-emerald-400"}>
                          {((d.error_rate || 0) * 100).toFixed(1)}% err
                        </span>
                      </div>
                    </div>
                  </div>
                </motion.div>
              );
            })}
          </div>

          {/* Detail */}
          {selected && (
            <motion.div key={selected.id} initial={{ opacity: 0, x: 10 }} animate={{ opacity: 1, x: 0 }}
              className="lg:col-span-3 space-y-4">

              {/* Endpoint + controls */}
              <div className="glass-card p-5">
                <div className="flex items-center justify-between mb-4">
                  <h2 className="font-bold text-sm flex items-center gap-2">
                    <Globe className="w-4 h-4 text-brand-500" /> {selected.name}
                  </h2>
                  <div className="flex gap-2">
                    {selected.status !== "running" ? (
                      <button onClick={() => startDeployment(selected.id)}
                        className="btn-secondary text-xs px-2.5 py-1.5 flex items-center gap-1.5 text-emerald-500 border-emerald-500/30">
                        <Play className="w-3 h-3" /> Start
                      </button>
                    ) : (
                      <button onClick={() => stopDeployment(selected.id)}
                        className="btn-secondary text-xs px-2.5 py-1.5 flex items-center gap-1.5 text-amber-500 border-amber-500/30">
                        <Square className="w-3 h-3" /> Stop
                      </button>
                    )}
                    <button onClick={() => deleteDeployment(selected.id)}
                      className="btn-secondary text-xs px-2.5 py-1.5 text-rose-400 border-rose-500/30">
                      <Trash2 className="w-3 h-3" />
                    </button>
                  </div>
                </div>

                {/* Endpoint URL */}
                <div className="flex items-center gap-2 bg-muted/40 rounded-xl px-4 py-2.5 mb-4">
                  <span className="text-xs font-mono flex-1 truncate text-muted-foreground">
                    {selected.endpoint_url || `http://localhost:8000/api/deploy/${selected.id}/predict`}
                  </span>
                  <button onClick={() => copyText(
                    selected.endpoint_url || `http://localhost:8000/api/deploy/${selected.id}/predict`,
                    "Endpoint copied"
                  )} className="text-muted-foreground hover:text-foreground">
                    {copied ? <CheckCircle2 className="w-4 h-4 text-emerald-500" /> : <Copy className="w-4 h-4" />}
                  </button>
                </div>

                {/* Stats */}
                <div className="grid grid-cols-3 gap-3">
                  {[
                    { label: "Total Requests", value: (selected.request_count || 0).toLocaleString() },
                    { label: "Avg Latency", value: selected.avg_latency_ms ? `${Math.round(selected.avg_latency_ms)}ms` : "—" },
                    { label: "Error Rate", value: `${((selected.error_rate || 0) * 100).toFixed(2)}%` },
                  ].map(s => (
                    <div key={s.label} className="bg-muted/40 rounded-xl px-3 py-2.5 text-center">
                      <div className="text-base font-black">{s.value}</div>
                      <div className="text-xs text-muted-foreground mt-0.5">{s.label}</div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Live test */}
              <div className="glass-card p-5">
                <h2 className="font-bold text-sm mb-3 flex items-center gap-2">
                  <Zap className="w-4 h-4 text-brand-500" /> Live Inference Test
                </h2>
                <label className="text-xs text-muted-foreground mb-1.5 block">Request body (JSON)</label>
                <textarea
                  value={testInput}
                  onChange={e => setTestInput(e.target.value)}
                  rows={4}
                  className="input-field font-mono text-xs mb-3 resize-none"
                  placeholder='{"features": [1.0, 2.0, 3.0]}'
                />
                <button onClick={runTest} disabled={testing || selected.status !== "running"}
                  className="btn-primary text-sm flex items-center gap-2 disabled:opacity-50">
                  {testing ? <><RefreshCw className="w-3.5 h-3.5 animate-spin" /> Running...</> : <><Zap className="w-3.5 h-3.5" /> Run Prediction</>}
                </button>
                {selected.status !== "running" && (
                  <p className="text-xs text-amber-500 mt-2">Start the deployment to enable inference</p>
                )}
                {testResult && (
                  <div className={`mt-3 rounded-xl p-4 font-mono text-xs ${
                    testResult.success ? "bg-emerald-500/10 border border-emerald-500/20" : "bg-rose-500/10 border border-rose-500/20"
                  }`}>
                    <p className={`text-xs font-semibold mb-2 ${testResult.success ? "text-emerald-400" : "text-rose-400"}`}>
                      {testResult.success ? "✓ Prediction successful" : "✗ Inference failed"}
                    </p>
                    <pre className="overflow-x-auto whitespace-pre-wrap text-muted-foreground">
                      {JSON.stringify(testResult.success ? testResult.data : testResult.error, null, 2)}
                    </pre>
                  </div>
                )}
              </div>

              {/* API reference */}
              <div className="glass-card p-5">
                <h2 className="font-bold text-sm mb-3 flex items-center gap-2">
                  <Code2 className="w-4 h-4 text-brand-500" /> API Reference
                </h2>
                <pre className="bg-black/60 rounded-xl p-4 font-mono text-xs text-green-400 overflow-x-auto whitespace-pre-wrap leading-relaxed">
{`# POST /api/deploy/${selected.id}/predict
Content-Type: application/json

{
  "features": [[val1, val2, ...]]   # or
  "data": [[val1, val2, ...]]       # array of feature arrays
}

# Response
{
  "prediction": 0,
  "probability": 0.93,
  "latency_ms": 12.4,
  "model": "${selected.name}"
}

# Health check
GET /api/deploy/${selected.id}

# Status
GET /api/deploy/${selected.id}  →  { "status": "running", ... }`}
                </pre>
              </div>
            </motion.div>
          )}
        </div>
      )}
    </div>
  );
}
