"use client";
import { useState } from "react";
import { motion } from "framer-motion";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { projectsApi } from "@/lib/api";
import { Plus, FolderOpen, Brain, Globe, Database, BarChart3, Clock, Archive, Trash2, MoreVertical } from "lucide-react";
import toast from "react-hot-toast";

const TYPE_COLORS: Record<string, string> = {
  classification: "badge-info",
  regression: "badge-warning",
  nlp: "badge-success",
  computer_vision: "badge-neutral",
  time_series: "badge-neutral",
  rag: "badge-info",
};

const TYPE_ICONS: Record<string, any> = {
  classification: Brain,
  regression: BarChart3,
  nlp: Globe,
  computer_vision: Globe,
  time_series: Clock,
  rag: Database,
};

const PROJECT_TYPES = [
  "classification", "regression", "nlp", "computer_vision", "time_series", "rag"
];

function CreateProjectModal({ onClose, onCreated }: { onClose: () => void; onCreated: () => void }) {
  const [form, setForm] = useState({ name: "", description: "", type: "classification" });
  const [loading, setLoading] = useState(false);

  const handleCreate = async () => {
    if (!form.name) return;
    setLoading(true);
    try {
      await projectsApi.create(form);
      toast.success("Project created");
      onCreated();
      onClose();
    } catch {
      toast.error("Failed to create project");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm p-4">
      <motion.div
        initial={{ scale: 0.95, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        className="glass-card p-6 w-full max-w-md"
      >
        <h2 className="font-bold text-lg mb-4">New Project</h2>
        <div className="space-y-4">
          <div>
            <label className="text-sm font-medium mb-1.5 block">Project Name</label>
            <input
              className="input-field"
              placeholder="Customer Churn Predictor"
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
            />
          </div>
          <div>
            <label className="text-sm font-medium mb-1.5 block">Description</label>
            <textarea
              className="input-field resize-none h-20"
              placeholder="What does this project do?"
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
            />
          </div>
          <div>
            <label className="text-sm font-medium mb-1.5 block">Project Type</label>
            <select
              className="input-field"
              value={form.type}
              onChange={(e) => setForm({ ...form, type: e.target.value })}
            >
              {PROJECT_TYPES.map((t) => (
                <option key={t} value={t}>{t.replace("_", " ")}</option>
              ))}
            </select>
          </div>
          <div className="flex gap-3 pt-2">
            <button onClick={onClose} className="btn-secondary flex-1">Cancel</button>
            <button onClick={handleCreate} disabled={loading} className="btn-primary flex-1">
              {loading ? "Creating..." : "Create Project"}
            </button>
          </div>
        </div>
      </motion.div>
    </div>
  );
}

export default function ProjectsPage() {
  const [showCreate, setShowCreate] = useState(false);
  const qc = useQueryClient();
  const { data: projects = [], isLoading } = useQuery({
    queryKey: ["projects"],
    queryFn: () => projectsApi.list().then((r) => r.data),
  });

  const archiveMutation = useMutation({
    mutationFn: (id: string) => projectsApi.archive(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["projects"] }); toast.success("Project archived"); },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => projectsApi.delete(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["projects"] }); toast.success("Project deleted"); },
  });

  return (
    <div className="p-6 md:p-8 animate-fade-in">
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-2xl font-black">Projects</h1>
          <p className="text-muted-foreground text-sm mt-1">{projects.length} projects</p>
        </div>
        <button onClick={() => setShowCreate(true)} className="btn-primary flex items-center gap-2 text-sm">
          <Plus className="w-4 h-4" />
          New Project
        </button>
      </div>

      {isLoading ? (
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
          {[...Array(6)].map((_, i) => (
            <div key={i} className="glass-card p-6 h-40 animate-pulse bg-muted/40" />
          ))}
        </div>
      ) : projects.length === 0 ? (
        <div className="text-center py-24">
          <FolderOpen className="w-12 h-12 text-muted-foreground/30 mx-auto mb-4" />
          <h2 className="font-bold text-lg mb-2">No projects yet</h2>
          <p className="text-muted-foreground text-sm mb-6">Create your first AI project to get started.</p>
          <button onClick={() => setShowCreate(true)} className="btn-primary">Create first project</button>
        </div>
      ) : (
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
          {projects.map((p: any, i: number) => {
            const Icon = TYPE_ICONS[p.type] || FolderOpen;
            return (
              <motion.div
                key={p.id}
                initial={{ opacity: 0, y: 15 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: i * 0.05 }}
                className="glass-card p-6 hover:shadow-glow group transition-all duration-300 cursor-pointer"
              >
                <div className="flex items-start justify-between mb-4">
                  <div className="w-10 h-10 rounded-xl bg-brand-500/10 flex items-center justify-center">
                    <Icon className="w-5 h-5 text-brand-500" />
                  </div>
                  <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                    <button
                      onClick={() => archiveMutation.mutate(p.id)}
                      className="w-7 h-7 rounded-lg hover:bg-muted flex items-center justify-center text-muted-foreground hover:text-foreground"
                    >
                      <Archive className="w-3.5 h-3.5" />
                    </button>
                    <button
                      onClick={() => { if (confirm("Delete project?")) deleteMutation.mutate(p.id); }}
                      className="w-7 h-7 rounded-lg hover:bg-rose-500/10 flex items-center justify-center text-muted-foreground hover:text-rose-500"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>

                <h3 className="font-bold mb-1">{p.name}</h3>
                <p className="text-xs text-muted-foreground mb-4 line-clamp-2">{p.description || "No description"}</p>

                <div className="flex items-center justify-between">
                  <span className={`badge ${TYPE_COLORS[p.type] || "badge-neutral"} capitalize`}>
                    {p.type?.replace("_", " ")}
                  </span>
                  <div className="flex items-center gap-3 text-xs text-muted-foreground">
                    <span>{p.dataset_count} datasets</span>
                    <span>{p.model_count} models</span>
                  </div>
                </div>
              </motion.div>
            );
          })}
        </div>
      )}

      {showCreate && (
        <CreateProjectModal
          onClose={() => setShowCreate(false)}
          onCreated={() => qc.invalidateQueries({ queryKey: ["projects"] })}
        />
      )}
    </div>
  );
}
