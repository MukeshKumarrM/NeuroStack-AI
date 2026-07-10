"use client";
import { useState, useEffect } from "react";
import { motion } from "framer-motion";
import { Line, Bar } from "react-chartjs-2";
import {
  Chart as ChartJS, CategoryScale, LinearScale, PointElement,
  LineElement, BarElement, Title, Tooltip, Legend, Filler
} from "chart.js";
import {
  Activity, AlertTriangle, CheckCircle2, TrendingDown, Bell,
  Zap, RefreshCw, Plus, Eye
} from "lucide-react";
import api from "@/lib/api";
import toast from "react-hot-toast";

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, BarElement, Title, Tooltip, Legend, Filler);

const chartOpts: any = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: { legend: { labels: { color: "#9ca3af", font: { size: 11 } } } },
  scales: {
    x: { grid: { color: "rgba(255,255,255,0.04)" }, ticks: { color: "#6b7280", maxTicksLimit: 8 } },
    y: { grid: { color: "rgba(255,255,255,0.04)" }, ticks: { color: "#6b7280" } },
  },
};

export default function MonitoringPage() {
  const [deployments, setDeployments] = useState<any[]>([]);
  const [selected, setSelected] = useState<any>(null);
  const [metrics, setMetrics] = useState<any>(null);
  const [alerts, setAlerts] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [snapshotting, setSnapshotting] = useState(false);
  const [overview, setOverview] = useState<any>(null);

  async function loadDeployments() {
    setLoading(true);
    try {
      const [depRes, ovRes] = await Promise.all([
        api.get("/api/deploy/"),
        api.get("/api/monitoring/overview"),
      ]);
      setDeployments(depRes.data || []);
      setOverview(ovRes.data || {});
      if (depRes.data?.length > 0 && !selected) {
        setSelected(depRes.data[0]);
      }
    } catch (e) {
      toast.error("Failed to load deployments");
    } finally {
      setLoading(false);
    }
  }

  async function loadMetrics(deploymentId: string) {
    try {
      const [mRes, aRes] = await Promise.all([
        api.get(`/api/monitoring/deployments/${deploymentId}/metrics?hours=24`),
        api.get(`/api/monitoring/deployments/${deploymentId}/alerts`),
      ]);
      setMetrics(mRes.data);
      setAlerts(aRes.data || []);
    } catch (e) {
      setMetrics(null);
      setAlerts([]);
    }
  }

  async function createSnapshot() {
    if (!selected) return;
    setSnapshotting(true);
    try {
      const res = await api.post(`/api/monitoring/deployments/${selected.id}/snapshot`, {});
      toast.success(`Snapshot created. Drift: ${res.data.data_drift_score?.toFixed(3)}`);
      await loadMetrics(selected.id);
    } catch (e) {
      toast.error("Snapshot failed");
    } finally {
      setSnapshotting(false);
    }
  }

  useEffect(() => { loadDeployments(); }, []);
  useEffect(() => { if (selected?.id) loadMetrics(selected.id); }, [selected]);

  const metricsArr: any[] = metrics?.metrics || [];
  const timestamps = metricsArr.map((m: any) => new Date(m.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }));

  const driftData = {
    labels: timestamps,
    datasets: [
      {
        label: "Data Drift",
        data: metricsArr.map((m: any) => m.data_drift),
        borderColor: "#f59e0b",
        backgroundColor: "rgba(245,158,11,0.08)",
        fill: true,
        tension: 0.4,
        pointRadius: timestamps.length > 10 ? 0 : 3,
        borderWidth: 2,
      },
      {
        label: "Prediction Drift",
        data: metricsArr.map((m: any) => m.prediction_drift),
        borderColor: "#06b6d4",
        backgroundColor: "transparent",
        tension: 0.4,
        pointRadius: timestamps.length > 10 ? 0 : 3,
        borderWidth: 2,
      },
    ],
  };

  const accDriftData = {
    labels: timestamps,
    datasets: [
      {
        label: "Accuracy Drift",
        data: metricsArr.map((m: any) => m.accuracy_drift),
        borderColor: "#6366f1",
        backgroundColor: "rgba(99,102,241,0.08)",
        fill: true,
        tension: 0.4,
        pointRadius: timestamps.length > 10 ? 0 : 3,
        borderWidth: 2,
      },
      {
        label: "Threshold (0.05)",
        data: metricsArr.map(() => 0.05),
        borderColor: "#f43f5e",
        borderDash: [5, 5],
        pointRadius: 0,
        borderWidth: 1.5,
        backgroundColor: "transparent",
      },
    ],
  };

  const runningCount = overview?.running_deployments ?? 0;
  const totalReqs = overview?.total_requests ?? 0;
  const avgErr = overview?.avg_error_rate ?? 0;
  const criticalAlerts = alerts.filter((a) => a.severity === "critical").length;

  return (
    <div className="p-6 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Model Monitoring</h1>
          <p className="text-sm text-gray-400 mt-0.5">Real-time drift detection and performance tracking</p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={loadDeployments}
            disabled={loading}
            className="flex items-center gap-2 px-3 py-2 bg-surface-2 border border-white/10 rounded-lg text-sm text-gray-300 hover:bg-surface-3"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
          </button>
          {selected && (
            <button
              onClick={createSnapshot}
              disabled={snapshotting}
              className="flex items-center gap-2 px-4 py-2 bg-brand-600 hover:bg-brand-700 rounded-lg text-sm text-white disabled:opacity-50"
            >
              <Plus className="w-4 h-4" />
              {snapshotting ? "Taking Snapshot..." : "Take Snapshot"}
            </button>
          )}
        </div>
      </div>

      {/* Overview stats */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          { label: "Running Deployments", value: String(runningCount), icon: Zap, color: "text-emerald-400" },
          { label: "Total Requests", value: totalReqs > 999 ? `${(totalReqs/1000).toFixed(1)}K` : String(totalReqs), icon: Activity, color: "text-blue-400" },
          { label: "Avg Error Rate", value: `${(avgErr*100).toFixed(2)}%`, icon: TrendingDown, color: "text-amber-400" },
          { label: "Critical Alerts", value: String(criticalAlerts), icon: AlertTriangle, color: "text-red-400" },
        ].map((s) => (
          <div key={s.label} className="bg-surface-2 border border-white/8 rounded-xl p-4">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs text-gray-400">{s.label}</span>
              <s.icon className={`w-4 h-4 ${s.color}`} />
            </div>
            <div className="text-2xl font-bold text-white">{loading ? "—" : s.value}</div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-4">
        {/* Deployment list */}
        <div className="bg-surface-2 border border-white/8 rounded-xl p-4">
          <h3 className="text-sm font-semibold text-gray-300 mb-3">Deployments</h3>
          {loading ? (
            <div className="space-y-2">
              {[1,2,3].map(i => <div key={i} className="h-12 bg-surface-3 rounded animate-pulse" />)}
            </div>
          ) : deployments.length === 0 ? (
            <p className="text-sm text-gray-500 text-center py-6">No deployments yet</p>
          ) : (
            <div className="space-y-2">
              {deployments.map((d) => {
                const hasAlert = alerts.some((a) => a.severity === "critical");
                return (
                  <button
                    key={d.id}
                    onClick={() => setSelected(d)}
                    className={`w-full text-left p-3 rounded-lg border transition-all ${
                      selected?.id === d.id
                        ? "bg-brand-500/10 border-brand-500/40"
                        : "border-white/5 hover:bg-surface-3"
                    }`}
                  >
                    <div className="flex items-center gap-2 mb-1">
                      <div className={`w-2 h-2 rounded-full flex-shrink-0 ${
                        d.status === "running" ? "bg-emerald-500" : "bg-gray-500"
                      }`} />
                      <span className="text-xs font-medium text-gray-200 truncate">{d.name}</span>
                    </div>
                    <div className="text-xs text-gray-500">
                      {(d.request_count || 0).toLocaleString()} reqs
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </div>

        {/* Charts */}
        <div className="lg:col-span-3 space-y-4">
          {selected ? (
            <>
              <div className="bg-surface-2 border border-white/8 rounded-xl p-4">
                <div className="flex items-center justify-between mb-3">
                  <h3 className="text-sm font-semibold text-gray-300">Drift Score — {selected.name}</h3>
                  <span className="text-xs text-gray-500">{metricsArr.length} snapshots</span>
                </div>
                <div className="h-48">
                  {metricsArr.length === 0 ? (
                    <div className="h-full flex items-center justify-center text-gray-500 text-sm">
                      No snapshots yet. Click "Take Snapshot" to start monitoring.
                    </div>
                  ) : (
                    <Line data={driftData} options={chartOpts} />
                  )}
                </div>
              </div>

              <div className="bg-surface-2 border border-white/8 rounded-xl p-4">
                <h3 className="text-sm font-semibold text-gray-300 mb-3">Accuracy Drift</h3>
                <div className="h-44">
                  {metricsArr.length === 0 ? (
                    <div className="h-full flex items-center justify-center text-gray-500 text-sm">
                      No snapshots yet
                    </div>
                  ) : (
                    <Line data={accDriftData} options={chartOpts} />
                  )}
                </div>
              </div>

              {/* Alerts */}
              {alerts.length > 0 && (
                <div className="bg-surface-2 border border-white/8 rounded-xl p-4">
                  <h3 className="text-sm font-semibold text-gray-300 mb-3">Alerts</h3>
                  <div className="space-y-2">
                    {alerts.slice(0, 10).map((alert: any, i: number) => (
                      <div key={i} className={`flex items-start gap-3 p-3 rounded-lg border ${
                        alert.severity === "critical"
                          ? "bg-red-500/10 border-red-500/30"
                          : "bg-amber-500/10 border-amber-500/30"
                      }`}>
                        <AlertTriangle className={`w-4 h-4 flex-shrink-0 mt-0.5 ${
                          alert.severity === "critical" ? "text-red-400" : "text-amber-400"
                        }`} />
                        <div>
                          <p className="text-sm text-gray-200">{alert.message}</p>
                          <p className="text-xs text-gray-500 mt-1">{new Date(alert.ts).toLocaleString()}</p>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </>
          ) : (
            <div className="bg-surface-2 border border-white/8 rounded-xl p-8 text-center text-gray-500">
              Select a deployment to view monitoring data
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
