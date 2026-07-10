"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { motion, AnimatePresence } from "framer-motion";
import { cn } from "@/lib/utils";
import { useAuthStore } from "@/lib/store";
import {
  LayoutDashboard, FolderOpen, Database, Cpu, FlaskConical,
  Package, Rocket, Activity, MessageSquare, FileText,
  Users, Settings, ChevronLeft, ChevronRight, Bell,
  Key, Eye, Boxes, Zap, Shield, LogOut, Bot, BarChart3, CreditCard, GitBranch, TrendingUp
} from "lucide-react";
import { useState } from "react";

const navSections = [
  {
    label: "Core",
    items: [
      { href: "/dashboard", icon: LayoutDashboard, label: "Dashboard" },
      { href: "/projects", icon: FolderOpen, label: "Projects" },
    ],
  },
  {
    label: "Data & Training",
    items: [
      { href: "/datasets", icon: Database, label: "Dataset Studio" },
      { href: "/training", icon: Cpu, label: "Training Studio" },
      { href: "/experiments", icon: FlaskConical, label: "Experiments" },
    ],
  },
  {
    label: "Models & Deploy",
    items: [
      { href: "/models", icon: Package, label: "Model Registry" },
      { href: "/deploy", icon: Rocket, label: "Deployment" },
      { href: "/monitoring", icon: Activity, label: "Monitoring" },
    ],
  },
  {
    label: "AI Tools",
    items: [
      { href: "/cv-lab", icon: Eye, label: "CV Lab" },
      { href: "/rag-chat", icon: MessageSquare, label: "Doc Chat" },
      { href: "/mlops", icon: Boxes, label: "MLOps" },
    ],
  },
  {
    label: "Platform",
    items: [
      { href: "/reports", icon: FileText, label: "Reports" },
      { href: "/analytics", icon: BarChart3, label: "Analytics" },
      { href: "/team", icon: Users, label: "Team" },
      { href: "/settings", icon: Settings, label: "Settings" },
    ],
  },
];

export function Sidebar() {
  const pathname = usePathname();
  const { user, logout } = useAuthStore();
  const [collapsed, setCollapsed] = useState(false);

  return (
    <motion.aside
      animate={{ width: collapsed ? 68 : 260 }}
      transition={{ duration: 0.2, ease: "easeInOut" }}
      className="relative flex flex-col h-screen bg-card border-r border-border overflow-hidden shrink-0"
    >
      {/* Logo */}
      <div className="flex items-center gap-3 px-4 h-16 border-b border-border shrink-0">
        <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-brand-600 to-accent-violet flex items-center justify-center shrink-0">
          <Zap className="w-4 h-4 text-white" />
        </div>
        <AnimatePresence>
          {!collapsed && (
            <motion.span
              initial={{ opacity: 0, x: -10 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -10 }}
              className="font-bold text-sm tracking-tight"
            >
              NeuroStack <span className="text-brand-500">AI</span>
            </motion.span>
          )}
        </AnimatePresence>
      </div>

      {/* Nav */}
      <nav className="flex-1 overflow-y-auto py-4 space-y-1 scrollbar-hide">
        {navSections.map((section) => (
          <div key={section.label} className="px-3 mb-2">
            <AnimatePresence>
              {!collapsed && (
                <motion.p
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  className="text-[10px] font-semibold uppercase tracking-widest text-muted-foreground/50 mb-1 px-3"
                >
                  {section.label}
                </motion.p>
              )}
            </AnimatePresence>
            {section.items.map((item) => {
              const active = pathname === item.href || pathname.startsWith(item.href + "/");
              const Icon = item.icon;
              return (
                <Link key={item.href} href={item.href}>
                  <div
                    className={cn(
                      "nav-item",
                      active && "active",
                      collapsed && "justify-center px-2"
                    )}
                    title={collapsed ? item.label : undefined}
                  >
                    <Icon className="w-4 h-4 shrink-0" />
                    <AnimatePresence>
                      {!collapsed && (
                        <motion.span
                          initial={{ opacity: 0, x: -5 }}
                          animate={{ opacity: 1, x: 0 }}
                          exit={{ opacity: 0 }}
                          className="text-sm"
                        >
                          {item.label}
                        </motion.span>
                      )}
                    </AnimatePresence>
                    {active && (
                      <motion.div
                        layoutId="activeIndicator"
                        className="absolute right-3 w-1 h-4 rounded-full bg-brand-500"
                      />
                    )}
                  </div>
                </Link>
              );
            })}
          </div>
        ))}
      </nav>

      {/* User + collapse */}
      <div className="border-t border-border px-3 py-3 space-y-1">
        <AnimatePresence>
          {!collapsed && user && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="flex items-center gap-3 px-3 py-2 rounded-xl mb-1"
            >
              <div className="w-7 h-7 rounded-full bg-gradient-to-br from-brand-500 to-accent-violet flex items-center justify-center text-white text-xs font-bold shrink-0">
                {user.full_name?.charAt(0) || "U"}
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium truncate">{user.full_name}</p>
                <p className="text-xs text-muted-foreground truncate">{user.role}</p>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
        <button
          onClick={logout}
          className={cn("nav-item w-full text-rose-500 hover:text-rose-600 hover:bg-rose-500/10", collapsed && "justify-center px-2")}
          title={collapsed ? "Logout" : undefined}
        >
          <LogOut className="w-4 h-4 shrink-0" />
          <AnimatePresence>
            {!collapsed && (
              <motion.span initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
                Logout
              </motion.span>
            )}
          </AnimatePresence>
        </button>
        <button
          onClick={() => setCollapsed(!collapsed)}
          className={cn("nav-item w-full", collapsed && "justify-center px-2")}
        >
          {collapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
          <AnimatePresence>
            {!collapsed && (
              <motion.span initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="text-xs">
                Collapse
              </motion.span>
            )}
          </AnimatePresence>
        </button>
      </div>
    </motion.aside>
  );
}
