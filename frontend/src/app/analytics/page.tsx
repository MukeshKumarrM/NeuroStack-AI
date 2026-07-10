"use client";
import { useState, useEffect } from "react";
import { Bar, Line, Doughnut } from "react-chartjs-2";
import {
  Chart as ChartJS, CategoryScale, LinearScale, PointElement,
  LineElement, BarElement, ArcElement, Title, Tooltip, Legend, Filler
} from "chart.js";
import { TrendingUp, Package, Rocket, Database, Zap, RefreshCw } from "lucide-react";
import api from "@/lib/api";
import toast from "react-hot-toast";

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, BarElement, ArcElement, Title, Tooltip, Legend, Filler);

const CHART_OPTS: any = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: { legend: { labels: { color: "#9ca3af", font: { size: 11 }, boxWidth: 12 } } },
  scales: {
    x: { grid: { color: "rgba(255,255,255,0.04)" }, ticks: { color: "#6b7280", maxTicksLimit: 10 } },
    y: { grid: { color: "rgba(255,255,255,0.04)" }, ticks: { color: "#6b7280" } },
  },
};

export default function AnalyticsPage() {
  const [overview, setOverview] = useState<any>(null);
  const [timeline, setTimeline] = useState<any[]>([]);
  const [algos, setAlgos] = useState<any[]>([]);
  const [accuracy, setAccuracy] = useState<any>(null);
  const [deployUsage, setDeployUsage] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  async function fetchAll() {
    setLoading(true);
    try {
      const [ovRes, tlRes, alRes, acRes, duRes] = await Promise.all([
        api.get("/api/analytics/overview"),
        api.get("/api/analytics/experiments/timeline?days=30"),
        api.get("/api/analytics/algorithms/usage"),
        api.get("/api/analytics/models/accuracy-distribution"),
        api.get("/api/analytics/deployments/usage"),
      ]);
      setOverview(ovRes.data);
      setTimeline(tlRes.data.timeline || []);
      setAlgos(alRes.data.algorithms || []);
      setAccuracy(acRes.data);
      setDeployUsage(duRes.data.deployments || []);
    } catch (e) {
      toast.error("Failed to load analytics");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { fetchAll(); }, []);

  const timelineData = {
    labels: timeline.map(t => t.date.slice(5)), // MM-DD
    datasets: [
      {
        label: "Total Experiments",
        data: timeline.map(t => t.total),
        borderColor: "#6366f1",
        backgroundColor: "rgba(99,102,241,0.1)",
        fill: true, tension: 0.4, pointRadius: 1, borderWidth: 2,
      },
      {
        label: "Completed",
        data: timeline.map(t => t.completed),
        borderColor: "#10b981",
        backgroundColor: "transparent",
        tension: 0.4, pointRadius: 1, borderWidth: 2,
      },
      {
        label: "Failed",
        data: timeline.map(t => t.failed),
        borderColor: "#f43f5e",
        backgroundColor: "transparent",
        tension: 0.4, pointRadius: 1, borderWidth: 2,
      },
    ],
  };

  const algoData = {
    labels: algos.map(a => a.algorithm),
    datasets: [{
      label: "Experiments",
      data: algos.map(a => a.count),
      backgroundColor: ["#6366f1","#8b5cf6","#06b6d4","#10b981","#f59e0b","#f43f5e","#64748b","#14b8a6"],
      borderRadius: 6,
    }],
  };

  const accDistData = {
    labels: (accuracy?.distribution || []).map((d: any) => d.range),
    datasets: [{
      label: "Models",
      data: (accuracy?.distribution || []).map((d: any) => d.count),
      backgroundColor: "rgba(99,102,241,0.7)",
      borderRadius: 4,
    }],
  };

  const deployData = {
    labels: deployUsage.map(d => d.name),
    datasets: [{
      label: "API Requests",
      data: deployUsage.map(d => d.request_count),
      backgroundColor: ["#6366f1","#8b5cf6","#06b6d4","#10b981","#f59e0b"],
      borderWidth: 0,
    }],
  };

  const STAT_CARDS = overview ? [
    { label: "Total Projects", value: overview.projects, icon: TrendingUp, color: "text-brand-500", bg: "bg-brand-500/10" },
    { label: "Trained Models", value: overview.models, icon: Package, color: "text-violet-500", bg: "bg-violet-500/10" },
    { label: "Running Deployments", value: overview.running_deployments, icon: Rocket, color: "text-emerald-500", bg: "bg-emerald-500/10" },
    { label: "Total API Requests", value: (overview.total_api_requests / 1000).toFixed(1) + "K", icon: Zap, color: "text-amber-500", bg: "bg-amber-500/10" },
    { label: "Datasets", value: overview.datasets, icon: Database, color: "text-cyan-500", bg: "bg-cyan-500/10" },
    { label: "Experiment Success Rate", value: `${overview.success_rate}%`, icon: TrendingUp, color: "text-green-500", bg: "bg-green-500/10" },
  ] : [];

  return (
    <div className="p-6 md:p-8 animate-fade-in">
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-2xl font-black">Analytics</h1>
          <p className="text-muted-foreground text-sm mt-1">Platform usage, model performance, and deployment metrics.</p>
        </div>
        <button onClick={fetchAll} className="btn-secondary text-sm flex items-center gap-2">
          <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      {/* Overview stats */}
      <div className="grid grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4 mb-6">
        {loading ? Array.from({length:6}).map((_,i) => (
          <div key={i} className="glass-card h-20 animate-pulse" />
        )) : STAT_CARDS.map((s, i) => (
          <div key={s.label} className="glass-card p-4">
            <div className={`w-7 h-7 rounded-lg ${s.bg} flex items-center justify-center mb-2`}>
              <s.icon className={`w-3.5 h-3.5 ${s.color}`} />
            </div>
            <p className="text-xl font-black">{s.value}</p>
            <p className="text-xs text-muted-foreground mt-0.5">{s.label}</p>
          </div>
        ))}
      </div>

      {/* Charts grid */}
      <div className="grid lg:grid-cols-2 gap-6">
        {/* Experiment timeline */}
        <div className="glass-card p-5">
          <h3 className="font-bold text-sm mb-4">Experiments — Last 30 Days</h3>
          <div className="h-56">
            {loading ? <div className="h-full bg-muted/30 rounded animate-pulse" /> :
             timeline.length === 0 ? <div className="h-full flex items-center justify-center text-muted-foreground text-sm">No experiments yet</div> :
             <Line data={timelineData} options={CHART_OPTS} />}
          </div>
        </div>

        {/* Algorithm usage */}
        <div className="glass-card p-5">
          <h3 className="font-bold text-sm mb-4">Most Used Algorithms</h3>
          <div className="h-56">
            {loading ? <div className="h-full bg-muted/30 rounded animate-pulse" /> :
             algos.length === 0 ? <div className="h-full flex items-center justify-center text-muted-foreground text-sm">No training runs yet</div> :
             <Bar data={algoData} options={{ ...CHART_OPTS, indexAxis: "y" as const }} />}
          </div>
        </div>

        {/* Accuracy distribution */}
        <div className="glass-card p-5">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-bold text-sm">Model Accuracy Distribution</h3>
            {accuracy?.avg_accuracy && (
              <span className="text-xs text-emerald-400 font-medium">
                avg: {(accuracy.avg_accuracy * 100).toFixed(1)}%
              </span>
            )}
          </div>
          <div className="h-56">
            {loading ? <div className="h-full bg-muted/30 rounded animate-pulse" /> :
             !accuracy || accuracy.total_models === 0 ? <div className="h-full flex items-center justify-center text-muted-foreground text-sm">No models trained yet</div> :
             <Bar data={accDistData} options={CHART_OPTS} />}
          </div>
        </div>

        {/* Deployment usage */}
        <div className="glass-card p-5">
          <h3 className="font-bold text-sm mb-4">API Requests by Deployment</h3>
          <div className="h-56">
            {loading ? <div className="h-full bg-muted/30 rounded animate-pulse" /> :
             deployUsage.length === 0 ? <div className="h-full flex items-center justify-center text-muted-foreground text-sm">No deployments yet</div> :
             <Doughnut data={deployData} options={{ ...CHART_OPTS, scales: undefined }} />}
          </div>
        </div>
      </div>

      {/* Dataset size */}
      {overview && (
        <div className="glass-card p-5 mt-6">
          <h3 className="font-bold text-sm mb-3">Storage Usage</h3>
          <div className="flex items-center gap-4">
            <div>
              <p className="text-2xl font-black">
                {overview.dataset_size_bytes > 1e9
                  ? `${(overview.dataset_size_bytes / 1e9).toFixed(2)} GB`
                  : `${(overview.dataset_size_bytes / 1e6).toFixed(1)} MB`}
              </p>
              <p className="text-xs text-muted-foreground">Total dataset storage</p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
