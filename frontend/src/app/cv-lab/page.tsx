"use client";
import { useState, useRef, useCallback } from "react";
import { useDropzone } from "react-dropzone";
import { motion } from "framer-motion";
import {
  Eye, Upload, Camera, Scan, SmilePlus, Car,
  HardHat, Activity, Search, Layers, ChevronRight, Zap
} from "lucide-react";
import toast from "react-hot-toast";
import api from "@/lib/api";

const CV_TASKS = [
  { id: "object_detection", label: "Object Detection", icon: Search, desc: "Detect and locate objects with bounding boxes (YOLOv8)" },
  { id: "image_classification", label: "Image Classification", icon: Layers, desc: "Classify images into categories (ResNet, EfficientNet)" },
  { id: "ocr", label: "OCR / Text Extraction", icon: Scan, desc: "Extract text from images, receipts, invoices" },
  { id: "face_recognition", label: "Face Recognition", icon: SmilePlus, desc: "Detect and recognize faces in images" },
  { id: "emotion_detection", label: "Emotion Detection", icon: Activity, desc: "Classify facial emotions in real time" },
  { id: "vehicle_detection", label: "Vehicle Detection", icon: Car, desc: "Detect cars, trucks, motorbikes in images/video" },
  { id: "helmet_detection", label: "Helmet Detection", icon: HardHat, desc: "Safety compliance — detect helmets on workers" },
];

// Simulated detection results
async function analyzeImage(file: File, task: string): Promise<any> {
  const formData = new FormData();
  formData.append("task", task);
  formData.append("file", file);
  const res = await api.post("/api/cv/analyze", formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return res.data;
}

function ResultView({ task, result }: { task: string; result: any }) {
  if (!result) return null;
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <span className="text-xs text-muted-foreground">Processing time</span>
        <span className="text-xs font-mono font-bold text-emerald-500">{result.processing_ms}ms</span>
      </div>

      {task === "object_detection" && result.objects && (
        <div className="space-y-2">
          {result.objects.map((o: any, i: number) => (
            <div key={i} className="flex items-center justify-between bg-muted/40 rounded-xl px-3 py-2">
              <span className="text-sm font-medium capitalize">{o.label}</span>
              <div className="flex items-center gap-2">
                <div className="h-1.5 w-20 bg-muted rounded-full overflow-hidden">
                  <div className="h-full bg-brand-500 rounded-full" style={{ width: `${o.confidence * 100}%` }} />
                </div>
                <span className="text-xs font-mono text-muted-foreground">{(o.confidence * 100).toFixed(0)}%</span>
              </div>
            </div>
          ))}
        </div>
      )}

      {task === "image_classification" && result.top5 && (
        <div className="space-y-2">
          {result.top5.map((c: any, i: number) => (
            <div key={i} className="flex items-center gap-3">
              <span className="text-xs text-muted-foreground w-4">{i + 1}</span>
              <span className="text-sm flex-1 capitalize">{c.label}</span>
              <div className="h-1.5 w-24 bg-muted rounded-full overflow-hidden">
                <div className="h-full bg-violet-500 rounded-full" style={{ width: `${c.prob * 100}%` }} />
              </div>
              <span className="text-xs font-mono w-10 text-right">{(c.prob * 100).toFixed(0)}%</span>
            </div>
          ))}
        </div>
      )}

      {task === "ocr" && result.text && (
        <div>
          <div className="bg-black/40 rounded-xl p-4 font-mono text-xs text-green-400 whitespace-pre-wrap">{result.text}</div>
          <div className="flex gap-2 mt-3">
            <button className="btn-secondary text-xs py-1.5 px-3">Copy Text</button>
            <button className="btn-secondary text-xs py-1.5 px-3">Export PDF</button>
            <button className="btn-secondary text-xs py-1.5 px-3">Export CSV</button>
          </div>
        </div>
      )}

      {task === "emotion_detection" && result.emotions && (
        <div className="space-y-2">
          {Object.entries(result.emotions).map(([k, v]: any) => (
            <div key={k} className="flex items-center gap-3">
              <span className="text-sm capitalize w-20">{k}</span>
              <div className="h-2 flex-1 bg-muted rounded-full overflow-hidden">
                <div className="h-full bg-gradient-to-r from-brand-500 to-violet-500 rounded-full transition-all duration-500"
                  style={{ width: `${v * 100}%` }} />
              </div>
              <span className="text-xs font-mono w-10 text-right">{(v * 100).toFixed(0)}%</span>
            </div>
          ))}
        </div>
      )}

      {task === "helmet_detection" && (
        <div className="grid grid-cols-2 gap-3">
          {[
            { label: "Total Workers", value: result.workers_total },
            { label: "With Helmet", value: result.with_helmet, color: "text-emerald-500" },
            { label: "Without Helmet", value: result.without_helmet, color: "text-rose-500" },
            { label: "Compliance", value: `${(result.compliance_rate * 100).toFixed(0)}%`, color: result.compliance_rate > 0.8 ? "text-emerald-500" : "text-amber-500" },
          ].map((s) => (
            <div key={s.label} className="bg-muted/40 rounded-xl px-3 py-3 text-center">
              <div className={`text-xl font-black ${(s as any).color || ""}`}>{s.value}</div>
              <div className="text-xs text-muted-foreground mt-0.5">{s.label}</div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default function CVLabPage() {
  const [activeTask, setActiveTask] = useState("object_detection");
  const [imageUrl, setImageUrl] = useState<string | null>(null);
  const [processing, setProcessing] = useState(false);
  const [result, setResult] = useState<any>(null);

  const [currentFile, setCurrentFile] = useState<File | null>(null);

  const onDrop = useCallback((files: File[]) => {
    if (!files[0]) return;
    const url = URL.createObjectURL(files[0]);
    setImageUrl(url);
    setCurrentFile(files[0]);
    setResult(null);
  }, []);

  async function runAnalysis(file?: File, task?: string) {
    const f = file || currentFile;
    const t = task || activeTask;
    if (!f) return;
    setProcessing(true);
    setResult(null);
    try {
      const res = await analyzeImage(f, t);
      setResult(res);
      toast.success(`${t.replace(/_/g, " ")} complete — ${res.processing_ms}ms`);
    } catch (e: any) {
      toast.error(e?.response?.data?.detail || "Analysis failed");
    } finally {
      setProcessing(false);
    }
  }

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { "image/*": [".jpg", ".jpeg", ".png", ".webp", ".bmp"] },
    multiple: false,
  });

  const handleTaskChange = (taskId: string) => {
    setActiveTask(taskId);
    setResult(null);
    if (currentFile) {
      runAnalysis(currentFile, taskId);
    }
  };

  return (
    <div className="p-6 md:p-8 animate-fade-in">
      <div className="mb-8">
        <h1 className="text-2xl font-black">Computer Vision Lab</h1>
        <p className="text-muted-foreground text-sm mt-1">Object detection, OCR, emotion analysis, and more — powered by YOLOv8.</p>
      </div>

      <div className="grid lg:grid-cols-5 gap-6">
        {/* Task selector */}
        <div className="lg:col-span-1 space-y-1">
          <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wider mb-2 px-1">Tasks</p>
          {CV_TASKS.map((t) => (
            <button key={t.id} onClick={() => handleTaskChange(t.id)}
              className={`w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-left transition-all duration-200 ${activeTask === t.id ? "bg-brand-500/10 text-brand-600 dark:text-brand-400" : "text-muted-foreground hover:text-foreground hover:bg-muted/50"}`}>
              <t.icon className="w-4 h-4 shrink-0" />
              <span className="text-sm font-medium">{t.label}</span>
            </button>
          ))}
        </div>

        {/* Upload area */}
        <div className="lg:col-span-2 space-y-4">
          <div className="glass-card p-5">
            <div className="text-xs font-semibold text-muted-foreground mb-1">{CV_TASKS.find((t) => t.id === activeTask)?.label}</div>
            <p className="text-xs text-muted-foreground mb-4">{CV_TASKS.find((t) => t.id === activeTask)?.desc}</p>

            <div {...getRootProps()} className={`border-2 border-dashed rounded-xl p-6 text-center cursor-pointer transition-colors ${isDragActive ? "border-brand-500 bg-brand-500/5" : "border-border hover:border-brand-500/50"}`}>
              <input {...getInputProps()} />
              {imageUrl ? (
                <img src={imageUrl} alt="uploaded" className="max-h-48 mx-auto rounded-xl object-contain" />
              ) : (
                <>
                  <Eye className="w-8 h-8 text-muted-foreground/30 mx-auto mb-3" />
                  <p className="text-sm font-medium">Drop image or click to upload</p>
                  <p className="text-xs text-muted-foreground mt-1">JPG, PNG, WebP supported</p>
                </>
              )}
            </div>

            {imageUrl && !processing && !result && (
              <button onClick={() => runAnalysis()}
                className="btn-primary w-full flex items-center justify-center gap-2 mt-4 text-sm">
                <Zap className="w-4 h-4" /> Analyze Image
              </button>
            )}

            {processing && (
              <div className="mt-4 text-center">
                <div className="w-8 h-8 border-2 border-brand-500 border-t-transparent rounded-full animate-spin mx-auto mb-2" />
                <p className="text-sm text-muted-foreground animate-pulse">Running {CV_TASKS.find((t) => t.id === activeTask)?.label}...</p>
              </div>
            )}
          </div>

          {/* Webcam placeholder */}
          <div className="glass-card p-4 flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-rose-500/10 flex items-center justify-center shrink-0">
              <Camera className="w-5 h-5 text-rose-500" />
            </div>
            <div>
              <p className="text-sm font-medium">Live Webcam</p>
              <p className="text-xs text-muted-foreground">Real-time inference on webcam feed</p>
            </div>
            <button className="ml-auto btn-secondary text-xs py-1.5 px-3">Enable</button>
          </div>
        </div>

        {/* Results panel */}
        <div className="lg:col-span-2">
          <div className="glass-card p-5 h-full">
            <h2 className="font-bold text-sm mb-4 flex items-center gap-2">
              <Activity className="w-4 h-4 text-brand-500" /> Results
            </h2>
            {result ? (
              <motion.div initial={{ opacity: 0, y: 5 }} animate={{ opacity: 1, y: 0 }}>
                <ResultView task={activeTask} result={result} />
              </motion.div>
            ) : (
              <div className="h-full flex flex-col items-center justify-center py-16 text-center">
                <Eye className="w-10 h-10 text-muted-foreground/20 mb-3" />
                <p className="text-sm text-muted-foreground">Upload an image to see analysis results</p>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
