"use client";
import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import {
  FolderOpen, Database, Package, Rocket, Activity,
  TrendingUp, TrendingDown, Clock, CheckCircle2, AlertCircle,
  BarChart3, Zap, ArrowRight, Plus, RefreshCw
} from "lucide-react";
import Link from "next/link";
import { Line, Bar, Doughnut } from "react-chartjs-2";
import {
  Chart as ChartJS, CategoryScale, LinearScale, PointElement,
  LineElement, BarElement, ArcElement, Title, Tooltip, Legend, Filler
} from "chart.js";
import api from "@/lib/api";

ChartJS.register(
  CategoryScale, LinearScale, PointElement, LineElement,
  BarElement, ArcElement, Title, Tooltip, Legend, Filler
);

interface DashboardStats {
  projects: number;
  models: number;
  activeDeployments: number;
  totalRequests: number;
  runningDeployments: number;
  stoppedDeployments: number;
  failedDeployments: number;
  modelsByType: Record<string, number>;
  recentExperiments: any[];
}

const quickActions = [
  { label: "New Project", href: "/projects", icon: FolderOpen, color: "bg-brand-500/10 text-brand-600" },
  { label: "Upload Dataset", href: "/datasets", icon: Database, color: "bg-violet-500/10 text-violet-600" },
  { label: "Train Model", href: "/training", icon: Zap, color: "bg-emerald-500/10 text-emerald-600" },
  { label: "Deploy Model", href: "/deploy", icon: Rocket, color: "bg-amber-500/10 text-amber-600" },
];

const chartOpts: any = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: { legend: { display: false } },
  scales: {
    x: { grid: { color: "rgba(255,255,255,0.05)" }, ticks: { color: "#6b7280" } },
    y: { grid: { color: "rgba(255,255,255,0.05)" }, ticks: { color: "#6b7280" } },
  },
};

export default function DashboardPage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);

  async function fetchDashboard() {
    setLoading(true);
    setError(null);
    try {
      const [projectsRes, modelsRes, deploymentsRes, experimentsRes] = await Promise.all([
        api.get("/api/projects/"),
        api.get("/api/models/"),
        api.get("/api/deploy/"),
        api.get("/api/experiments/"),
      ]);

      const projects = projectsRes.data || [];
      const models = modelsRes.data || [];
      const deployments = deploymentsRes.data || [];
      const experiments = experimentsRes.data || [];

      const running = deployments.filter((d: any) => d.status === "running");
      const stopped = deployments.filter((d: any) => d.status === "stopped");
      const failed = deployments.filter((d: any) => d.status === "failed");

      const totalRequests = deployments.reduce((s: number, d: any) => s + (d.request_count || 0), 0);

      // Group models by algorithm/type
      const modelsByType: Record<string, number> = {};
      for (const m of models) {
        const algo = m.algorithm || "other";
        modelsByType[algo] = (modelsByType[algo] || 0) + 1;
      }

      setStats({
        projects: projects.length,
        models: models.length,
        activeDeployments: running.length,
        totalRequests,
        runningDeployments: running.length,
        stoppedDeployments: stopped.length,
        failedDeployments: failed.length,
        modelsByType,
        recentExperiments: experiments.slice(0, 5),
      });
      setLastUpdated(new Date());
    } catch (e: any) {
      setError(e?.response?.data?.detail || "Failed to load dashboard data");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { fetchDashboard(); }, []);

  const metrics = stats
    ? [
        { label: "Projects", value: String(stats.projects), trend: "up", icon: FolderOpen, color: "text-brand-500", bg: "bg-brand-500/10" },
        { label: "Trained Models", value: String(stats.models), trend: "up", icon: Package, color: "text-violet-500", bg: "bg-violet-500/10" },
        { label: "Active Deployments", value: String(stats.activeDeployments), trend: "up", icon: Rocket, color: "text-emerald-500", bg: "bg-emerald-500/10" },
        { label: "Total API Requests", value: stats.totalRequests > 1000 ? `${(stats.totalRequests / 1000).toFixed(1)}K` : String(stats.totalRequests), trend: "up", icon: Activity, color: "text-amber-500", bg: "bg-amber-500/10" },
      ]
    : [];

  const modelTypeLabels = stats ? Object.keys(stats.modelsByType) : [];
  const modelTypeValues = stats ? Object.values(stats.modelsByType) : [];

  const barData = {
    labels: modelTypeLabels.length ? modelTypeLabels : ["No models yet"],
    datasets: [{
      label: "Models",
      data: modelTypeValues.length ? modelTypeValues : [0],
      backgroundColor: ["#6366f1", "#8b5cf6", "#06b6d4", "#10b981", "#f59e0b", "#f43f5e"],
      borderRadius: 8,
    }],
  };

  const doughnutData = {
    labels: ["Running", "Stopped", "Failed"],
    datasets: [{
      data: stats ? [stats.runningDeployments, stats.stoppedDeployments, stats.failedDeployments] : [0, 0, 0],
      backgroundColor: ["#10b981", "#6b7280", "#f43f5e"],
      borderWidth: 0,
      hoverOffset: 4,
    }],
  };

  const statusColor: Record<string, string> = {
    completed: "text-emerald-400",
    running: "text-blue-400",
    failed: "text-red-400",
    pending: "text-amber-400",
    cancelled: "text-gray-400",
  };

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Dashboard</h1>
          <p className="text-sm text-gray-400 mt-1">
            {lastUpdated ? `Last updated ${lastUpdated.toLocaleTimeString()}` : "Loading live data..."}
          </p>
        </div>
        <button
          onClick={fetchDashboard}
          disabled={loading}
          className="flex items-center gap-2 px-4 py-2 bg-surface-2 border border-white/10 rounded-lg text-sm text-gray-300 hover:bg-surface-3 transition-colors disabled:opacity-50"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      {error && (
        <div className="bg-red-500/10 border border-red-500/30 rounded-lg p-4 text-red-400 text-sm">
          {error}
        </div>
      )}

      {/* Metrics */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {loading
          ? Array.from({ length: 4 }).map((_, i) => (
              <div key={i} className="bg-surface-2 border border-white/8 rounded-xl p-5 animate-pulse h-28" />
            ))
          : metrics.map((m, i) => (
              <motion.div
                key={m.label}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: i * 0.08 }}
                className="bg-surface-2 border border-white/8 rounded-xl p-5 hover:border-white/20 transition-all"
              >
                <div className="flex items-center justify-between mb-3">
                  <span className="text-xs text-gray-400 font-medium">{m.label}</span>
                  <div className={`p-2 rounded-lg ${m.bg}`}>
                    <m.icon className={`w-4 h-4 ${m.color}`} />
                  </div>
                </div>
                <div className="text-2xl font-bold text-white">{m.value}</div>
              </motion.div>
            ))}
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Models by Type */}
        <div className="lg:col-span-2 bg-surface-2 border border-white/8 rounded-xl p-5">
          <h3 className="text-sm font-semibold text-gray-300 mb-4">Models by Algorithm</h3>
          <div className="h-48">
            {loading ? (
              <div className="h-full bg-surface-3 rounded animate-pulse" />
            ) : (
              <Bar data={barData} options={chartOpts} />
            )}
          </div>
        </div>

        {/* Deployment Status */}
        <div className="bg-surface-2 border border-white/8 rounded-xl p-5">
          <h3 className="text-sm font-semibold text-gray-300 mb-4">Deployment Status</h3>
          <div className="h-48 flex items-center justify-center">
            {loading ? (
              <div className="h-full w-full bg-surface-3 rounded animate-pulse" />
            ) : (
              <Doughnut
                data={doughnutData}
                options={{
                  responsive: true,
                  maintainAspectRatio: false,
                  plugins: {
                    legend: { position: "bottom", labels: { color: "#9ca3af", font: { size: 11 } } },
                  },
                }}
              />
            )}
          </div>
        </div>
      </div>

      {/* Recent Experiments + Quick Actions */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Recent Experiments */}
        <div className="lg:col-span-2 bg-surface-2 border border-white/8 rounded-xl p-5">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-semibold text-gray-300">Recent Experiments</h3>
            <Link href="/experiments" className="text-xs text-brand-400 hover:text-brand-300 flex items-center gap-1">
              View all <ArrowRight className="w-3 h-3" />
            </Link>
          </div>
          {loading ? (
            <div className="space-y-3">
              {Array.from({ length: 4 }).map((_, i) => (
                <div key={i} className="h-10 bg-surface-3 rounded animate-pulse" />
              ))}
            </div>
          ) : stats?.recentExperiments.length === 0 ? (
            <div className="text-center py-8 text-gray-500 text-sm">
              No experiments yet. <Link href="/training" className="text-brand-400 hover:underline">Start training</Link>
            </div>
          ) : (
            <div className="space-y-2">
              {stats?.recentExperiments.map((exp: any) => (
                <div key={exp.id} className="flex items-center justify-between py-2 px-3 rounded-lg hover:bg-surface-3 transition-colors">
                  <div className="flex items-center gap-3 min-w-0">
                    <div className={`w-2 h-2 rounded-full flex-shrink-0 ${
                      exp.status === "completed" ? "bg-emerald-500" :
                      exp.status === "running" ? "bg-blue-500 animate-pulse" :
                      exp.status === "failed" ? "bg-red-500" : "bg-amber-500"
                    }`} />
                    <span className="text-sm text-gray-300 truncate">{exp.name}</span>
                    <span className="text-xs text-gray-500 flex-shrink-0">{exp.algorithm}</span>
                  </div>
                  <div className="flex items-center gap-3 flex-shrink-0">
                    {exp.metrics?.accuracy && (
                      <span className="text-xs text-emerald-400">{(exp.metrics.accuracy * 100).toFixed(1)}%</span>
                    )}
                    <span className={`text-xs font-medium ${statusColor[exp.status] || "text-gray-400"}`}>
                      {exp.status}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Quick Actions */}
        <div className="bg-surface-2 border border-white/8 rounded-xl p-5">
          <h3 className="text-sm font-semibold text-gray-300 mb-4">Quick Actions</h3>
          <div className="space-y-2">
            {quickActions.map((action) => (
              <Link
                key={action.label}
                href={action.href}
                className="flex items-center gap-3 p-3 rounded-lg hover:bg-surface-3 transition-colors group"
              >
                <div className={`p-2 rounded-lg ${action.color}`}>
                  <action.icon className="w-4 h-4" />
                </div>
                <span className="text-sm text-gray-300 group-hover:text-white transition-colors">{action.label}</span>
                <ArrowRight className="w-3 h-3 text-gray-500 ml-auto group-hover:text-gray-300 transition-colors" />
              </Link>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
