"use client";
import { useState, useEffect } from "react";
import { motion } from "framer-motion";
import { FileText, Download, BarChart3, Database, Rocket, Package, Plus, RefreshCw, ExternalLink } from "lucide-react";
import toast from "react-hot-toast";
import api from "@/lib/api";

const REPORT_TYPES = [
  { id: "model", label: "Model Report", icon: Package, desc: "Accuracy, metrics, confusion matrix, feature importance", color: "text-violet-500", bg: "bg-violet-500/10" },
  { id: "dataset", label: "Dataset Report", icon: Database, desc: "Distribution, missing values, correlations, quality score", color: "text-blue-500", bg: "bg-blue-500/10" },
  { id: "deployment", label: "Deployment Report", icon: Rocket, desc: "API usage, latency, error rates, uptime", color: "text-emerald-500", bg: "bg-emerald-500/10" },
  { id: "experiment", label: "Experiment Report", icon: BarChart3, desc: "Run comparison, hyperparameter analysis, best model", color: "text-amber-500", bg: "bg-amber-500/10" },
];

export default function ReportsPage() {
  const [generating, setGenerating] = useState<string | null>(null);
  const [reports, setReports] = useState<any[]>([]);
  const [resources, setResources] = useState<Record<string, any[]>>({});
  const [selectedResource, setSelectedResource] = useState<Record<string, string>>({});
  const [loadingResources, setLoadingResources] = useState(false);

  async function fetchResources() {
    setLoadingResources(true);
    try {
      const [modelsRes, datasetsRes, deploymentsRes, experimentsRes] = await Promise.all([
        api.get("/api/models/"),
        api.get("/api/datasets/"),
        api.get("/api/deploy/"),
        api.get("/api/experiments/"),
      ]);
      setResources({
        model: modelsRes.data || [],
        dataset: datasetsRes.data || [],
        deployment: deploymentsRes.data || [],
        experiment: experimentsRes.data || [],
      });
    } catch { }
    finally { setLoadingResources(false); }
  }

  useEffect(() => { fetchResources(); }, []);

  async function generate(type: string) {
    const resource_id = selectedResource[type];
    if (!resource_id) {
      toast.error(`Select a ${type} first`);
      return;
    }
    setGenerating(type);
    try {
      const res = await api.post("/api/reports/generate", {
        type,
        resource_id,
        title: `${type.charAt(0).toUpperCase() + type.slice(1)} Report — ${new Date().toLocaleDateString()}`,
      });
      setReports(prev => [res.data, ...prev]);
      toast.success("Report generated! Click download to save.");
    } catch (e: any) {
      toast.error(e?.response?.data?.detail || "Generation failed");
    } finally {
      setGenerating(null);
    }
  }

  function downloadReport(report: any) {
    const url = `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}${report.download_url}`;
    const link = document.createElement("a");
    link.href = url;
    link.setAttribute("download", `report_${report.id.slice(0,8)}.pdf`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  }

  const resourceLabels: Record<string, string> = {
    model: "Select Model",
    dataset: "Select Dataset",
    deployment: "Select Deployment",
    experiment: "Select Experiment",
  };

  return (
    <div className="p-6 md:p-8 animate-fade-in">
      <div className="mb-8">
        <h1 className="text-2xl font-black">Report Generator</h1>
        <p className="text-muted-foreground text-sm mt-1">Generate downloadable PDF reports for models, datasets, deployments, and experiments.</p>
      </div>

      <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
        {REPORT_TYPES.map((r, i) => {
          const items = resources[r.id] || [];
          const selected = selectedResource[r.id];
          return (
            <motion.div key={r.id} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.07 }}
              className="glass-card p-5 hover:shadow-glow transition-all duration-300">
              <div className={`w-10 h-10 rounded-xl ${r.bg} flex items-center justify-center mb-4`}>
                <r.icon className={`w-5 h-5 ${r.color}`} />
              </div>
              <h3 className="font-bold text-sm mb-1">{r.label}</h3>
              <p className="text-xs text-muted-foreground mb-3 leading-relaxed">{r.desc}</p>

              {items.length === 0 ? (
                <p className="text-xs text-muted-foreground italic mb-3">
                  {loadingResources ? "Loading..." : `No ${r.id}s yet`}
                </p>
              ) : (
                <select
                  className="input-field text-xs py-1.5 mb-3 w-full"
                  value={selected || ""}
                  onChange={(e) => setSelectedResource(s => ({ ...s, [r.id]: e.target.value }))}
                >
                  <option value="">{resourceLabels[r.id]}</option>
                  {items.map((item: any) => (
                    <option key={item.id} value={item.id}>{item.name}</option>
                  ))}
                </select>
              )}

              <button
                onClick={() => generate(r.id)}
                disabled={generating === r.id || !selected || loadingResources}
                className="btn-primary w-full text-xs py-2 flex items-center justify-center gap-2 disabled:opacity-50"
              >
                {generating === r.id ? (
                  <><RefreshCw className="w-3 h-3 animate-spin" /> Generating...</>
                ) : (
                  <><Plus className="w-3.5 h-3.5" /> Generate PDF</>
                )}
              </button>
            </motion.div>
          );
        })}
      </div>

      {reports.length > 0 && (
        <div className="glass-card p-6">
          <h2 className="font-bold text-sm mb-4 flex items-center gap-2">
            <FileText className="w-4 h-4 text-brand-500" /> Generated Reports
          </h2>
          <div className="space-y-2">
            {reports.map((report) => (
              <div key={report.id} className="flex items-center justify-between p-3 bg-muted/20 rounded-xl">
                <div className="flex items-center gap-3">
                  <FileText className="w-4 h-4 text-brand-400 shrink-0" />
                  <div>
                    <p className="text-sm font-medium">{report.title}</p>
                    <p className="text-xs text-muted-foreground">
                      {report.type} · {Math.round(report.size_bytes / 1024)} KB · {new Date(report.created_at).toLocaleTimeString()}
                    </p>
                  </div>
                </div>
                <button
                  onClick={() => downloadReport(report)}
                  className="btn-secondary text-xs py-1.5 px-3 flex items-center gap-1.5"
                >
                  <Download className="w-3.5 h-3.5" /> Download
                </button>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
