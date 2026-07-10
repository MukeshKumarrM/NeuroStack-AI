"use client";
import { useState, useEffect, useRef } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { projectsApi, datasetsApi, trainingApi } from "@/lib/api";
import { Line } from "react-chartjs-2";
import {
  Chart as ChartJS, CategoryScale, LinearScale, PointElement,
  LineElement, Title, Tooltip, Legend, Filler
} from "chart.js";
import {
  Play, Square, Cpu, Zap, Clock, CheckCircle2,
  AlertCircle, ChevronDown, BarChart3, Terminal
} from "lucide-react";
import toast from "react-hot-toast";

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Title, Tooltip, Legend, Filler);

const ALGORITHMS = [
  { group: "Classification", items: ["random_forest", "xgboost", "svm", "logistic_regression", "mlp"] },
  { group: "Regression", items: ["linear_regression", "random_forest_regressor", "xgboost_regressor"] },
  { group: "Deep Learning", items: ["mlp", "lstm", "resnet", "efficientnet"] },
  { group: "NLP", items: ["tfidf_logreg", "bert"] },
  { group: "Computer Vision", items: ["yolov8", "resnet50", "efficientnet_b0"] },
];

const STATUS_COLORS: Record<string, string> = {
  pending: "badge-neutral",
  running: "badge-info",
  completed: "badge-success",
  failed: "badge-error",
  cancelled: "badge-neutral",
};

export default function TrainingPage() {
  const qc = useQueryClient();
  const pollRef = useRef<NodeJS.Timeout | null>(null);

  const [form, setForm] = useState({
    project_id: "",
    dataset_id: "",
    name: "",
    algorithm: "random_forest",
    target_column: "",
    test_size: 0.2,
  });
  const [activeExp, setActiveExp] = useState<any>(null);
  const [logs, setLogs] = useState<any[]>([]);

  const { data: projects = [] } = useQuery({
    queryKey: ["projects"],
    queryFn: () => projectsApi.list().then((r) => r.data),
  });

  const { data: datasets = [] } = useQuery({
    queryKey: ["datasets", form.project_id],
    queryFn: () => datasetsApi.list(form.project_id).then((r) => r.data),
    enabled: !!form.project_id,
  });

  const wsRef = useRef<WebSocket | null>(null);

  const poll = (expId: string) => {
    // Try WebSocket first, fall back to polling
    const wsUrl = (process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000") + "/ws/training/" + expId;
    try {
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;
      ws.onmessage = (e) => {
        const data = JSON.parse(e.data);
        if (data.error) return;
        setActiveExp(data);
        setLogs(data.training_logs || []);
        if (["completed", "failed", "cancelled"].includes(data.status)) {
          if (data.status === "completed") toast.success("Training completed!");
          if (data.status === "failed") toast.error("Training failed");
          ws.close();
        }
      };
      ws.onerror = () => startPolling(expId);
      ws.onclose = () => { wsRef.current = null; };
    } catch {
      startPolling(expId);
    }
  };

  const startPolling = (expId: string) => {
    if (pollRef.current) clearInterval(pollRef.current);
    pollRef.current = setInterval(async () => {
      try {
        const res = await trainingApi.status(expId);
        const exp = res.data;
        setActiveExp(exp);
        setLogs(exp.training_logs || []);
        if (exp.status === "completed" || exp.status === "failed" || exp.status === "cancelled") {
          clearInterval(pollRef.current!);
          if (exp.status === "completed") toast.success("Training completed!");
          if (exp.status === "failed") toast.error("Training failed");
        }
      } catch { clearInterval(pollRef.current!); }
    }, 2000);
  };

  useEffect(() => () => { if (pollRef.current) clearInterval(pollRef.current); if (wsRef.current) wsRef.current.close(); }, []);

  const handleStart = async () => {
    if (!form.project_id || !form.dataset_id || !form.name) {
      toast.error("Fill in project, dataset, and experiment name");
      return;
    }
    try {
      const res = await trainingApi.start({ ...form });
      setActiveExp(res.data);
      setLogs([]);
      toast.success("Training started!");
      poll(res.data.id);
    } catch (e: any) {
      toast.error(e?.response?.data?.detail || "Failed to start training");
    }
  };

  const handleCancel = async () => {
    if (!activeExp) return;
    await trainingApi.cancel(activeExp.id);
    if (pollRef.current) clearInterval(pollRef.current);
    setActiveExp((p: any) => ({ ...p, status: "cancelled" }));
    toast("Training cancelled");
  };

  const isRunning = activeExp?.status === "running" || activeExp?.status === "pending";

  const accData = {
    labels: logs.map((l) => `E${l.epoch}`),
    datasets: [
      {
        label: "Train Acc",
        data: logs.map((l) => l.accuracy),
        borderColor: "#6366f1",
        backgroundColor: "rgba(99,102,241,0.08)",
        fill: true,
        tension: 0.4,
        pointRadius: 2,
        borderWidth: 2,
      },
      {
        label: "Val Acc",
        data: logs.map((l) => l.val_accuracy),
        borderColor: "#10b981",
        backgroundColor: "transparent",
        tension: 0.4,
        pointRadius: 2,
        borderWidth: 2,
      },
    ],
  };

  const lossData = {
    labels: logs.map((l) => `E${l.epoch}`),
    datasets: [
      {
        label: "Train Loss",
        data: logs.map((l) => l.loss),
        borderColor: "#f43f5e",
        backgroundColor: "rgba(244,63,94,0.08)",
        fill: true,
        tension: 0.4,
        pointRadius: 2,
        borderWidth: 2,
      },
      {
        label: "Val Loss",
        data: logs.map((l) => l.val_loss),
        borderColor: "#f59e0b",
        backgroundColor: "transparent",
        tension: 0.4,
        pointRadius: 2,
        borderWidth: 2,
      },
    ],
  };

  const chartOpts = {
    responsive: true, maintainAspectRatio: false,
    plugins: { legend: { display: true, labels: { font: { size: 11 }, boxWidth: 10, padding: 12 } } },
    scales: {
      x: { grid: { display: false }, border: { display: false }, ticks: { font: { size: 10 } } },
      y: { grid: { color: "rgba(148,163,184,0.1)" }, border: { display: false }, ticks: { font: { size: 10 } } },
    },
    animation: { duration: 300 },
  };

  const latestLog = logs[logs.length - 1];
  const metrics = activeExp?.metrics || {};

  return (
    <div className="p-6 md:p-8 animate-fade-in">
      <div className="mb-8">
        <h1 className="text-2xl font-black">Training Studio</h1>
        <p className="text-muted-foreground text-sm mt-1">Configure and launch ML training runs with real-time monitoring.</p>
      </div>

      <div className="grid lg:grid-cols-5 gap-6">
        {/* Config panel */}
        <div className="lg:col-span-2 space-y-4">
          <div className="glass-card p-5">
            <h2 className="font-bold text-sm mb-4 flex items-center gap-2">
              <Cpu className="w-4 h-4 text-brand-500" /> Training Configuration
            </h2>
            <div className="space-y-3">
              <div>
                <label className="text-xs font-medium text-muted-foreground mb-1 block">Experiment Name</label>
                <input className="input-field text-sm" placeholder="xgb_churn_v1" value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })} />
              </div>
              <div>
                <label className="text-xs font-medium text-muted-foreground mb-1 block">Project</label>
                <select className="input-field text-sm" value={form.project_id}
                  onChange={(e) => setForm({ ...form, project_id: e.target.value, dataset_id: "" })}>
                  <option value="">Select project...</option>
                  {projects.map((p: any) => <option key={p.id} value={p.id}>{p.name}</option>)}
                </select>
              </div>
              <div>
                <label className="text-xs font-medium text-muted-foreground mb-1 block">Dataset</label>
                <select className="input-field text-sm" value={form.dataset_id}
                  onChange={(e) => setForm({ ...form, dataset_id: e.target.value })}>
                  <option value="">Select dataset...</option>
                  {datasets.map((d: any) => <option key={d.id} value={d.id}>{d.name}</option>)}
                </select>
              </div>
              <div>
                <label className="text-xs font-medium text-muted-foreground mb-1 block">Algorithm</label>
                <select className="input-field text-sm" value={form.algorithm}
                  onChange={(e) => setForm({ ...form, algorithm: e.target.value })}>
                  {ALGORITHMS.map((g) => (
                    <optgroup key={g.group} label={g.group}>
                      {g.items.map((a) => <option key={a} value={a}>{a.replace(/_/g, " ")}</option>)}
                    </optgroup>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-xs font-medium text-muted-foreground mb-1 block">Target Column</label>
                <input className="input-field text-sm" placeholder="label / target / y"
                  value={form.target_column} onChange={(e) => setForm({ ...form, target_column: e.target.value })} />
              </div>
              <div>
                <label className="text-xs font-medium text-muted-foreground mb-1 block">Test Split: {Math.round(form.test_size * 100)}%</label>
                <input type="range" min="10" max="40" step="5" value={form.test_size * 100}
                  onChange={(e) => setForm({ ...form, test_size: Number(e.target.value) / 100 })}
                  className="w-full accent-brand-500" />
              </div>
            </div>

            <div className="flex gap-3 mt-5">
              <button onClick={handleStart} disabled={isRunning}
                className="btn-primary flex-1 flex items-center justify-center gap-2 text-sm py-2.5 disabled:opacity-50">
                <Play className="w-4 h-4" />
                {isRunning ? "Training..." : "Start Training"}
              </button>
              {isRunning && (
                <button onClick={handleCancel} className="btn-secondary flex items-center gap-2 text-sm px-3">
                  <Square className="w-3.5 h-3.5" /> Stop
                </button>
              )}
            </div>
          </div>

          {/* Status card */}
          {activeExp && (
            <div className="glass-card p-5">
              <h2 className="font-bold text-sm mb-3 flex items-center gap-2">
                <BarChart3 className="w-4 h-4 text-brand-500" /> Run Status
              </h2>
              <div className="flex items-center gap-2 mb-3">
                <span className={`badge ${STATUS_COLORS[activeExp.status]}`}>{activeExp.status}</span>
                {isRunning && <span className="w-2 h-2 rounded-full bg-brand-500 animate-pulse" />}
              </div>
              <div className="text-xs font-mono text-muted-foreground mb-3 truncate">{activeExp.name}</div>
              {latestLog && (
                <div className="grid grid-cols-2 gap-2">
                  {[
                    ["Epoch", `${latestLog.epoch}`],
                    ["Accuracy", `${(latestLog.accuracy * 100).toFixed(2)}%`],
                    ["Loss", latestLog.loss?.toFixed(4)],
                    ["LR", latestLog.lr?.toFixed(6)],
                  ].map(([k, v]) => (
                    <div key={k} className="bg-muted/40 rounded-lg px-3 py-2">
                      <div className="text-[10px] text-muted-foreground">{k}</div>
                      <div className="text-sm font-bold font-mono">{v}</div>
                    </div>
                  ))}
                </div>
              )}
              {activeExp.status === "completed" && (
                <div className="mt-3 grid grid-cols-2 gap-2">
                  {Object.entries(metrics).filter(([k]) => ["accuracy", "f1_score", "precision", "recall"].includes(k)).map(([k, v]: any) => (
                    <div key={k} className="bg-emerald-500/5 border border-emerald-500/20 rounded-lg px-3 py-2">
                      <div className="text-[10px] text-emerald-600 dark:text-emerald-400 capitalize">{k.replace("_", " ")}</div>
                      <div className="text-sm font-bold text-emerald-700 dark:text-emerald-300">{(v * 100).toFixed(2)}%</div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        {/* Live charts */}
        <div className="lg:col-span-3 space-y-4">
          <div className="glass-card p-5">
            <h2 className="font-bold text-sm mb-4">Accuracy — Train vs Validation</h2>
            {logs.length === 0 ? (
              <div className="h-52 flex items-center justify-center text-muted-foreground text-sm">
                Start training to see live metrics
              </div>
            ) : (
              <div style={{ height: 200 }}><Line data={accData} options={chartOpts} /></div>
            )}
          </div>

          <div className="glass-card p-5">
            <h2 className="font-bold text-sm mb-4">Loss — Train vs Validation</h2>
            {logs.length === 0 ? (
              <div className="h-52 flex items-center justify-center text-muted-foreground text-sm">
                Start training to see live metrics
              </div>
            ) : (
              <div style={{ height: 200 }}><Line data={lossData} options={chartOpts} /></div>
            )}
          </div>

          {/* Training log terminal */}
          <div className="glass-card p-5">
            <h2 className="font-bold text-sm mb-3 flex items-center gap-2">
              <Terminal className="w-4 h-4 text-brand-500" /> Training Log
            </h2>
            <div className="bg-black/60 rounded-xl p-4 font-mono text-xs h-40 overflow-y-auto space-y-1 scrollbar-hide">
              {logs.length === 0 ? (
                <span className="text-muted-foreground">Waiting for training to start...</span>
              ) : (
                logs.slice(-20).map((l, i) => (
                  <div key={i} className="text-green-400">
                    {l.epoch !== undefined ? (
                      <><span className="text-gray-500">[Epoch {l.epoch}]</span>{" "}
                      acc={l.accuracy?.toFixed(4)} val_acc={l.val_accuracy?.toFixed(4)}{" "}
                      loss={l.loss?.toFixed(4)}</>
                    ) : l.metric !== undefined ? (
                      <><span className="text-gray-500">[Step {l.step}]</span>{" "}
                      {l.metric}={typeof l.value === "number" ? l.value.toFixed(4) : l.value}</>
                    ) : (
                      <span className="text-gray-400">{JSON.stringify(l)}</span>
                    )}
                  </div>
                ))
              )}
              {isRunning && <div className="text-brand-400 animate-pulse">▋</div>}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
