"use client";
import { useState, useEffect, Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { Search, Package, Database, FolderOpen, Rocket, FlaskConical, Loader2 } from "lucide-react";
import Link from "next/link";
import api from "@/lib/api";

const TYPE_CONFIG: Record<string, { icon: any; color: string; href: string }> = {
  project:    { icon: FolderOpen, color: "text-brand-500",   href: "/projects" },
  dataset:    { icon: Database,   color: "text-blue-500",    href: "/datasets" },
  model:      { icon: Package,    color: "text-violet-500",  href: "/models" },
  deployment: { icon: Rocket,     color: "text-emerald-500", href: "/deploy" },
  experiment: { icon: FlaskConical, color: "text-amber-500", href: "/experiments" },
};

function SearchResults() {
  const searchParams = useSearchParams();
  const query = searchParams.get("q") || "";
  const [results, setResults] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!query) return;
    setLoading(true);

    // Search across all resource types in parallel
    const searches = [
      api.get("/api/projects/").then(r => (r.data || [])
        .filter((p: any) => p.name.toLowerCase().includes(query.toLowerCase()) ||
                             p.description?.toLowerCase().includes(query.toLowerCase()))
        .map((p: any) => ({ ...p, _type: "project" }))),
      api.get("/api/datasets/").then(r => (r.data || [])
        .filter((d: any) => d.name.toLowerCase().includes(query.toLowerCase()))
        .map((d: any) => ({ ...d, _type: "dataset" }))),
      api.get("/api/models/").then(r => (r.data || [])
        .filter((m: any) => m.name.toLowerCase().includes(query.toLowerCase()) ||
                             m.algorithm?.toLowerCase().includes(query.toLowerCase()))
        .map((m: any) => ({ ...m, _type: "model" }))),
      api.get("/api/deploy/").then(r => (r.data || [])
        .filter((d: any) => d.name.toLowerCase().includes(query.toLowerCase()))
        .map((d: any) => ({ ...d, _type: "deployment" }))),
      api.get("/api/experiments/").then(r => (r.data || [])
        .filter((e: any) => e.name.toLowerCase().includes(query.toLowerCase()) ||
                             e.algorithm?.toLowerCase().includes(query.toLowerCase()))
        .map((e: any) => ({ ...e, _type: "experiment" }))),
    ];

    Promise.all(searches)
      .then(all => setResults(all.flat()))
      .catch(() => setResults([]))
      .finally(() => setLoading(false));
  }, [query]);

  if (!query) return (
    <div className="text-center py-16 text-muted-foreground">
      <Search className="w-10 h-10 mx-auto mb-3 opacity-30" />
      <p>Enter a search term above</p>
    </div>
  );

  return (
    <>
      <p className="text-sm text-muted-foreground mb-4">
        {loading ? "Searching..." : `${results.length} results for "${query}"`}
      </p>

      {loading ? (
        <div className="flex items-center justify-center py-12">
          <Loader2 className="w-6 h-6 animate-spin text-brand-500" />
        </div>
      ) : results.length === 0 ? (
        <div className="text-center py-12 text-muted-foreground">
          <Search className="w-8 h-8 mx-auto mb-2 opacity-30" />
          <p className="text-sm">No results found for "{query}"</p>
        </div>
      ) : (
        <div className="space-y-2">
          {results.map((item) => {
            const type = item._type;
            const cfg = TYPE_CONFIG[type] || TYPE_CONFIG.project;
            const Icon = cfg.icon;
            return (
              <Link key={`${type}-${item.id}`} href={`${cfg.href}/${item.id}`}>
                <div className="glass-card p-4 hover:shadow-glow-sm transition-all flex items-center gap-4">
                  <div className={`w-10 h-10 rounded-xl bg-muted/40 flex items-center justify-center shrink-0`}>
                    <Icon className={`w-5 h-5 ${cfg.color}`} />
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-0.5">
                      <p className="text-sm font-semibold truncate">{item.name}</p>
                      <span className="text-xs text-muted-foreground bg-muted/40 px-2 py-0.5 rounded-full capitalize">
                        {type}
                      </span>
                    </div>
                    <p className="text-xs text-muted-foreground truncate">
                      {item.algorithm || item.description || item.status || item.file_type || ""}
                    </p>
                  </div>
                  {item.accuracy && (
                    <span className="text-xs text-emerald-400 font-medium shrink-0">
                      {(item.accuracy * 100).toFixed(1)}%
                    </span>
                  )}
                </div>
              </Link>
            );
          })}
        </div>
      )}
    </>
  );
}

export default function SearchPage() {
  return (
    <div className="p-6 md:p-8 animate-fade-in">
      <div className="mb-8">
        <h1 className="text-2xl font-black">Search</h1>
        <p className="text-muted-foreground text-sm mt-1">Search across projects, datasets, models, and deployments.</p>
      </div>
      <Suspense fallback={<Loader2 className="w-5 h-5 animate-spin" />}>
        <SearchResults />
      </Suspense>
    </div>
  );
}
