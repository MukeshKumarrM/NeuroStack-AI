"use client";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { projectsApi } from "@/lib/api";
import api from "@/lib/api";
import { motion } from "framer-motion";
import { FlaskConical, BarChart3, GitCompare, CheckCircle2, Clock, XCircle } from "lucide-react";
import { timeAgo } from "@/lib/utils";
import { Bar } from "react-chartjs-2";
import { Chart as ChartJS, CategoryScale, LinearScale, BarElement, Title, Tooltip, Legend } from "chart.js";
ChartJS.register(CategoryScale, LinearScale, BarElement, Title, Tooltip, Legend);

const STATUS_ICON: Record<string, any> = {
  completed: CheckCircle2,
  running: Clock,
  failed: XCircle,
  pending: Clock,
};
const STATUS_COLOR: Record<string, string> = {
  completed: "text-emerald-500",
  running: "text-brand-500",
  failed: "text-rose-500",
  pending: "text-muted-foreground",
};

export default function ExperimentsPage() {
  const [projectId, setProjectId] = useState("");
  const [selected, setSelected] = useState<string[]>([]);

  const { data: projects = [] } = useQuery({
    queryKey: ["projects"],
    queryFn: () => projectsApi.list().then((r) => r.data),
  });

  const { data: experiments = [], isLoading } = useQuery({
    queryKey: ["experiments", projectId],
    queryFn: () => api.get(`/api/training/${projectId ? `?project_id=${projectId}` : ""}`).then((r) => r.data).catch(() => []),
  });

  const toggleSelect = (id: string) => {
    setSelected((prev) => prev.includes(id) ? prev.filter((x) => x !== id) : prev.length < 4 ? [...prev, id] : prev);
  };

  const selectedExps = (experiments as any[]).filter((e) => selected.includes(e.id));

  const compareData = selectedExps.length > 1 ? {
    labels: ["Accuracy", "F1 Score", "Precision", "Recall"],
    datasets: selectedExps.map((e, i) => ({
      label: e.name,
      data: [
        (e.metrics?.accuracy || 0) * 100,
        (e.metrics?.f1_score || 0) * 100,
        (e.metrics?.precision || 0) * 100,
        (e.metrics?.recall || 0) * 100,
      ],
      backgroundColor: ["#6366f1", "#10b981", "#f59e0b", "#f43f5e"][i],
      borderRadius: 6,
    })),
  } : null;

  return (
    <div className="p-6 md:p-8 animate-fade-in">
      <div className="mb-8">
        <h1 className="text-2xl font-black">Experiment Tracker</h1>
        <p className="text-muted-foreground text-sm mt-1">Compare runs, track metrics, find your best model.</p>
      </div>

      <div className="flex gap-3 mb-6">
        <select className="input-field text-sm w-56" value={projectId} onChange={(e) => setProjectId(e.target.value)}>
          <option value="">All projects</option>
          {projects.map((p: any) => <option key={p.id} value={p.id}>{p.name}</option>)}
        </select>
        {selected.length > 0 && (
          <div className="flex items-center gap-2 bg-brand-500/10 border border-brand-500/20 rounded-xl px-4 py-2 text-sm text-brand-600 dark:text-brand-400">
            <GitCompare className="w-4 h-4" />
            {selected.length} runs selected for comparison
          </div>
        )}
      </div>

      <div className="grid lg:grid-cols-5 gap-6">
        {/* Table */}
        <div className="lg:col-span-3">
          {isLoading ? (
            <div className="space-y-2">{[...Array(5)].map((_, i) => <div key={i} className="glass-card h-14 animate-pulse bg-muted/40" />)}</div>
          ) : (experiments as any[]).length === 0 ? (
            <div className="glass-card p-12 text-center">
              <FlaskConical className="w-10 h-10 text-muted-foreground/20 mx-auto mb-3" />
              <p className="text-sm text-muted-foreground">No experiments yet. Start training to see runs here.</p>
            </div>
          ) : (
            <div className="glass-card overflow-hidden">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-border">
                    <th className="w-8 px-4 py-3"></th>
                    {["Run", "Algorithm", "Accuracy", "F1", "Status", "Created"].map((h) => (
                      <th key={h} className="text-left px-4 py-3 text-xs font-semibold text-muted-foreground">{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {(experiments as any[]).map((e: any) => {
                    const Icon = STATUS_ICON[e.status] || Clock;
                    return (
                      <tr key={e.id} className="table-row cursor-pointer" onClick={() => toggleSelect(e.id)}>
                        <td className="px-4 py-3">
                          <div className={`w-4 h-4 rounded border-2 flex items-center justify-center ${selected.includes(e.id) ? "bg-brand-500 border-brand-500" : "border-border"}`}>
                            {selected.includes(e.id) && <div className="w-2 h-2 bg-white rounded-sm" />}
                          </div>
                        </td>
                        <td className="px-4 py-3 font-medium max-w-[140px] truncate">{e.name}</td>
                        <td className="px-4 py-3 text-xs text-muted-foreground">{e.algorithm}</td>
                        <td className="px-4 py-3 font-mono font-bold text-emerald-500">
                          {e.metrics?.accuracy ? (e.metrics.accuracy * 100).toFixed(2) + "%" : "—"}
                        </td>
                        <td className="px-4 py-3 font-mono text-xs">
                          {e.metrics?.f1_score ? (e.metrics.f1_score * 100).toFixed(2) + "%" : "—"}
                        </td>
                        <td className="px-4 py-3">
                          <span className={`flex items-center gap-1.5 text-xs ${STATUS_COLOR[e.status]}`}>
                            <Icon className="w-3.5 h-3.5" />
                            {e.status}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-xs text-muted-foreground">{timeAgo(e.created_at)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Compare panel */}
        <div className="lg:col-span-2">
          {compareData ? (
            <motion.div initial={{ opacity: 0, x: 10 }} animate={{ opacity: 1, x: 0 }} className="glass-card p-6">
              <h2 className="font-bold text-sm mb-4 flex items-center gap-2">
                <GitCompare className="w-4 h-4 text-brand-500" /> Run Comparison
              </h2>
              <div style={{ height: 280 }}>
                <Bar data={compareData} options={{
                  responsive: true, maintainAspectRatio: false,
                  plugins: { legend: { display: true, labels: { font: { size: 11 }, boxWidth: 10 } } },
                  scales: {
                    x: { grid: { display: false }, border: { display: false } },
                    y: { min: 0, max: 100, grid: { color: "rgba(148,163,184,0.1)" }, border: { display: false }, ticks: { callback: (v) => v + "%" } },
                  },
                }} />
              </div>
              <div className="mt-4 space-y-2">
                {selectedExps.map((e) => (
                  <div key={e.id} className="flex items-center justify-between text-xs bg-muted/40 rounded-lg px-3 py-2">
                    <span className="font-medium truncate max-w-[160px]">{e.name}</span>
                    <span className="font-mono text-emerald-500">{e.metrics?.accuracy ? (e.metrics.accuracy * 100).toFixed(2) + "%" : "—"}</span>
                  </div>
                ))}
              </div>
            </motion.div>
          ) : (
            <div className="glass-card p-10 text-center h-full flex flex-col items-center justify-center">
              <GitCompare className="w-10 h-10 text-muted-foreground/20 mb-3" />
              <p className="text-sm text-muted-foreground">Select 2–4 completed runs to compare metrics side by side.</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
