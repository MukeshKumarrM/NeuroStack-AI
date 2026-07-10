"use client";
import Link from "next/link";
import { motion } from "framer-motion";
import {
  Zap, ArrowRight, Brain, Database, Rocket, Activity,
  Eye, MessageSquare, Shield, ChevronRight, Star,
  CheckCircle2, Globe, Users, BarChart3
} from "lucide-react";

const features = [
  { icon: Database, title: "Dataset Studio", desc: "Upload CSV, Excel, images. Auto-analysis with quality scoring, outlier detection, and AI recommendations.", color: "from-blue-500 to-cyan-500" },
  { icon: Brain, title: "AutoML Engine", desc: "Train Random Forest, XGBoost, BERT, ResNet, YOLOv8 with one click. Real-time epoch tracking.", color: "from-brand-500 to-violet-500" },
  { icon: Rocket, title: "One-Click Deploy", desc: "Deploy any model as a REST API in seconds. Swagger docs generated automatically.", color: "from-emerald-500 to-teal-500" },
  { icon: Activity, title: "Model Monitoring", desc: "Detect accuracy drift, data drift, and prediction drift. Get alerts before problems escalate.", color: "from-amber-500 to-orange-500" },
  { icon: Eye, title: "Computer Vision Lab", desc: "Object detection, segmentation, OCR, pose estimation. Live webcam + GradCAM heatmaps.", color: "from-pink-500 to-rose-500" },
  { icon: MessageSquare, title: "Document Chat", desc: "Upload PDFs and chat with your documents. RAG-powered Q&A with source citations.", color: "from-violet-500 to-purple-500" },
];

const stats = [
  { value: "50+", label: "ML Algorithms" },
  { value: "10x", label: "Faster Training" },
  { value: "99.9%", label: "API Uptime" },
  { value: "500+", label: "Teams Using It" },
];

const testimonials = [
  { name: "Priya Sharma", role: "Head of ML, Infosys", text: "NeuroStack cut our model deployment time from weeks to hours. The monitoring alerts saved us from a major accuracy drift incident.", avatar: "PS" },
  { name: "Marcus Chen", role: "Lead Data Scientist, Razorpay", text: "The AutoML engine is genuinely impressive. We ran 40 experiments in a day and the experiment tracker made comparison effortless.", avatar: "MC" },
  { name: "Aisha Okonkwo", role: "AI Engineer, Flipkart", text: "Document chat alone was worth the investment. Our support team now queries 10,000 docs instantly.", avatar: "AO" },
];

const pricing = [
  { name: "Starter", price: "Free", features: ["3 Projects", "5GB Storage", "100 API calls/day", "Community Support"], highlighted: false },
  { name: "Pro", price: "$49/mo", features: ["Unlimited Projects", "100GB Storage", "50K API calls/day", "Priority Support", "Custom Models", "Team Collaboration"], highlighted: true },
  { name: "Enterprise", price: "Custom", features: ["Everything in Pro", "Unlimited Storage", "Unlimited API calls", "Dedicated Support", "On-premise deploy", "SLA Guarantee"], highlighted: false },
];

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-background overflow-x-hidden">
      {/* Nav */}
      <nav className="fixed top-0 inset-x-0 z-50 flex items-center justify-between px-6 md:px-12 h-16 bg-background/80 backdrop-blur-md border-b border-border">
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-brand-600 to-violet-500 flex items-center justify-center">
            <Zap className="w-4 h-4 text-white" />
          </div>
          <span className="font-bold text-sm">NeuroStack <span className="text-brand-500">AI</span></span>
        </div>
        <div className="hidden md:flex items-center gap-6 text-sm text-muted-foreground">
          {["Features", "Pricing", "Docs", "Blog"].map((item) => (
            <a key={item} href={`#${item.toLowerCase()}`} className="hover:text-foreground transition-colors">{item}</a>
          ))}
        </div>
        <div className="flex items-center gap-3">
          <Link href="/auth/login" className="text-sm text-muted-foreground hover:text-foreground transition-colors">Sign in</Link>
          <Link href="/auth/register" className="btn-primary text-sm py-2 px-4">
            Get started free
          </Link>
        </div>
      </nav>

      {/* Hero */}
      <section className="relative pt-32 pb-20 px-6 md:px-12 text-center overflow-hidden">
        <div className="absolute inset-0 bg-grid opacity-40" />
        <div className="absolute top-20 left-1/4 w-96 h-96 bg-brand-500/10 rounded-full blur-3xl" />
        <div className="absolute top-40 right-1/4 w-72 h-72 bg-violet-500/10 rounded-full blur-3xl" />

        <motion.div
          initial={{ opacity: 0, y: 30 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6 }}
          className="relative max-w-4xl mx-auto"
        >
          <div className="inline-flex items-center gap-2 bg-brand-500/10 border border-brand-500/20 rounded-full px-4 py-1.5 text-sm text-brand-600 dark:text-brand-400 mb-8">
            <span className="w-2 h-2 rounded-full bg-brand-500 animate-pulse" />
            Now with YOLOv8 + RAG Document Chat
          </div>

          <h1 className="text-5xl md:text-7xl font-black tracking-tight mb-6 leading-none">
            Build. Train.
            <br />
            <span className="gradient-text">Deploy. Monitor.</span>
          </h1>

          <p className="text-xl text-muted-foreground max-w-2xl mx-auto mb-10 leading-relaxed">
            The enterprise AI platform that replaces Vertex AI, SageMaker, and MLflow —
            without the complexity or the price tag.
          </p>

          <div className="flex flex-col sm:flex-row gap-4 justify-center">
            <Link href="/auth/register" className="btn-primary flex items-center justify-center gap-2 text-base px-6 py-3">
              Start building free <ArrowRight className="w-4 h-4" />
            </Link>
            <Link href="/dashboard" className="btn-secondary flex items-center justify-center gap-2 text-base px-6 py-3">
              View live demo
            </Link>
          </div>
        </motion.div>

        {/* Stats */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.4, duration: 0.5 }}
          className="grid grid-cols-2 md:grid-cols-4 gap-4 max-w-2xl mx-auto mt-20"
        >
          {stats.map((stat) => (
            <div key={stat.label} className="glass-card p-4 text-center">
              <div className="text-2xl font-black gradient-text">{stat.value}</div>
              <div className="text-xs text-muted-foreground mt-1">{stat.label}</div>
            </div>
          ))}
        </motion.div>
      </section>

      {/* Features */}
      <section id="features" className="py-24 px-6 md:px-12">
        <div className="max-w-6xl mx-auto">
          <div className="text-center mb-16">
            <h2 className="text-4xl font-black mb-4">Everything your ML team needs</h2>
            <p className="text-muted-foreground text-lg max-w-2xl mx-auto">
              From raw data to production API — NeuroStack handles every step of the AI lifecycle.
            </p>
          </div>

          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
            {features.map((f, i) => (
              <motion.div
                key={f.title}
                initial={{ opacity: 0, y: 20 }}
                whileInView={{ opacity: 1, y: 0 }}
                transition={{ delay: i * 0.08, duration: 0.4 }}
                viewport={{ once: true }}
                className="glass-card p-6 hover:shadow-glow group transition-all duration-300"
              >
                <div className={`w-10 h-10 rounded-xl bg-gradient-to-br ${f.color} flex items-center justify-center mb-4 group-hover:scale-110 transition-transform duration-300`}>
                  <f.icon className="w-5 h-5 text-white" />
                </div>
                <h3 className="font-bold text-base mb-2">{f.title}</h3>
                <p className="text-sm text-muted-foreground leading-relaxed">{f.desc}</p>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* Testimonials */}
      <section className="py-24 px-6 md:px-12 bg-muted/30">
        <div className="max-w-5xl mx-auto">
          <h2 className="text-4xl font-black text-center mb-16">Trusted by data teams</h2>
          <div className="grid md:grid-cols-3 gap-6">
            {testimonials.map((t, i) => (
              <motion.div
                key={t.name}
                initial={{ opacity: 0, scale: 0.95 }}
                whileInView={{ opacity: 1, scale: 1 }}
                transition={{ delay: i * 0.1 }}
                viewport={{ once: true }}
                className="glass-card p-6"
              >
                <div className="flex gap-1 mb-4">
                  {[...Array(5)].map((_, j) => (
                    <Star key={j} className="w-4 h-4 fill-amber-400 text-amber-400" />
                  ))}
                </div>
                <p className="text-sm text-muted-foreground mb-6 leading-relaxed">"{t.text}"</p>
                <div className="flex items-center gap-3">
                  <div className="w-9 h-9 rounded-full bg-gradient-to-br from-brand-500 to-violet-500 flex items-center justify-center text-white text-xs font-bold">
                    {t.avatar}
                  </div>
                  <div>
                    <p className="text-sm font-semibold">{t.name}</p>
                    <p className="text-xs text-muted-foreground">{t.role}</p>
                  </div>
                </div>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* Pricing */}
      <section id="pricing" className="py-24 px-6 md:px-12">
        <div className="max-w-5xl mx-auto">
          <h2 className="text-4xl font-black text-center mb-4">Simple, honest pricing</h2>
          <p className="text-muted-foreground text-center mb-16">No hidden fees. No credit card for free tier.</p>
          <div className="grid md:grid-cols-3 gap-6">
            {pricing.map((plan, i) => (
              <div
                key={plan.name}
                className={`glass-card p-8 ${plan.highlighted ? "border-brand-500/50 shadow-glow" : ""}`}
              >
                {plan.highlighted && (
                  <div className="badge-info mb-4 w-fit">Most Popular</div>
                )}
                <h3 className="font-bold text-lg mb-1">{plan.name}</h3>
                <div className="text-3xl font-black mb-6">{plan.price}</div>
                <ul className="space-y-3 mb-8">
                  {plan.features.map((f) => (
                    <li key={f} className="flex items-center gap-2 text-sm">
                      <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" />
                      {f}
                    </li>
                  ))}
                </ul>
                <Link
                  href="/auth/register"
                  className={plan.highlighted ? "btn-primary w-full text-center block py-2.5 text-sm" : "btn-secondary w-full text-center block py-2.5 text-sm"}
                >
                  {plan.name === "Enterprise" ? "Contact sales" : "Get started"}
                </Link>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="py-24 px-6 md:px-12 text-center relative overflow-hidden">
        <div className="absolute inset-0 bg-gradient-to-br from-brand-600/10 to-violet-600/10" />
        <div className="relative max-w-2xl mx-auto">
          <h2 className="text-4xl font-black mb-4">Ready to build your first model?</h2>
          <p className="text-muted-foreground mb-8">Join 500+ teams shipping AI faster with NeuroStack.</p>
          <Link href="/auth/register" className="btn-primary text-base px-8 py-3 inline-flex items-center gap-2">
            Start for free <ArrowRight className="w-4 h-4" />
          </Link>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-border px-6 md:px-12 py-12">
        <div className="max-w-6xl mx-auto flex flex-col md:flex-row justify-between gap-8">
          <div>
            <div className="flex items-center gap-2 mb-3">
              <div className="w-6 h-6 rounded-lg bg-gradient-to-br from-brand-600 to-violet-500 flex items-center justify-center">
                <Zap className="w-3 h-3 text-white" />
              </div>
              <span className="font-bold text-sm">NeuroStack AI</span>
            </div>
            <p className="text-xs text-muted-foreground max-w-xs">
              The enterprise AI platform. Build, train, deploy, and monitor ML models at scale.
            </p>
          </div>
          <div className="grid grid-cols-3 gap-8 text-sm">
            {[
              { heading: "Product", links: ["Features", "Pricing", "Changelog", "Roadmap"] },
              { heading: "Developers", links: ["Docs", "API Reference", "SDK", "Status"] },
              { heading: "Company", links: ["About", "Blog", "Careers", "Contact"] },
            ].map((col) => (
              <div key={col.heading}>
                <p className="font-semibold mb-3">{col.heading}</p>
                <ul className="space-y-2">
                  {col.links.map((l) => (
                    <li key={l}><a href="#" className="text-muted-foreground hover:text-foreground transition-colors">{l}</a></li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </div>
        <div className="max-w-6xl mx-auto mt-8 pt-8 border-t border-border text-xs text-muted-foreground flex justify-between">
          <span>© 2025 NeuroStack AI. All rights reserved.</span>
          <span>Privacy · Terms · Security</span>
        </div>
      </footer>
    </div>
  );
}
