"use client";
import { useState, useEffect } from "react";
import { motion } from "framer-motion";
import { Users, Mail, Shield, Crown, Eye, Plus, Trash2, RefreshCw, UserPlus } from "lucide-react";
import toast from "react-hot-toast";
import api from "@/lib/api";

const ROLE_STYLES: Record<string, { icon: any; color: string; bg: string }> = {
  admin:  { icon: Crown,  color: "text-amber-500",          bg: "bg-amber-500/10" },
  editor: { icon: Shield, color: "text-brand-500",          bg: "bg-brand-500/10" },
  viewer: { icon: Eye,    color: "text-muted-foreground",   bg: "bg-muted/40" },
};

export default function TeamPage() {
  const [projects, setProjects] = useState<any[]>([]);
  const [selectedProject, setSelectedProject] = useState<string>("");
  const [members, setMembers] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState("editor");
  const [inviting, setInviting] = useState(false);

  useEffect(() => {
    api.get("/api/projects/").then(r => {
      const ps = r.data || [];
      setProjects(ps);
      if (ps.length > 0) setSelectedProject(ps[0].id);
    }).catch(() => {});
  }, []);

  useEffect(() => {
    if (selectedProject) fetchMembers();
  }, [selectedProject]);

  async function fetchMembers() {
    if (!selectedProject) return;
    setLoading(true);
    try {
      const res = await api.get(`/api/team/projects/${selectedProject}/members`);
      setMembers(res.data || []);
    } catch { setMembers([]); }
    finally { setLoading(false); }
  }

  async function handleInvite() {
    if (!inviteEmail.trim()) return toast.error("Enter an email address");
    if (!selectedProject) return toast.error("Select a project first");
    setInviting(true);
    try {
      const res = await api.post(`/api/team/projects/${selectedProject}/invite`, {
        email: inviteEmail,
        role: inviteRole,
        project_id: selectedProject,
      });
      setMembers(prev => [...prev, res.data]);
      setInviteEmail("");
      toast.success(`Invitation sent to ${inviteEmail}`);
    } catch (e: any) {
      toast.error(e?.response?.data?.detail || "Invite failed");
    } finally { setInviting(false); }
  }

  async function handleRemove(memberId: string) {
    try {
      await api.delete(`/api/team/members/${memberId}`);
      setMembers(prev => prev.filter(m => m.id !== memberId));
      toast.success("Member removed");
    } catch (e: any) {
      toast.error(e?.response?.data?.detail || "Remove failed");
    }
  }

  async function handleRoleChange(memberId: string, role: string) {
    try {
      const res = await api.patch(`/api/team/members/${memberId}`, { role });
      setMembers(prev => prev.map(m => m.id === memberId ? res.data : m));
      toast.success("Role updated");
    } catch (e: any) {
      toast.error(e?.response?.data?.detail || "Update failed");
    }
  }

  const selectedProjectName = projects.find(p => p.id === selectedProject)?.name || "Unknown";

  return (
    <div className="p-6 md:p-8 animate-fade-in">
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-2xl font-black">Team Management</h1>
          <p className="text-muted-foreground text-sm mt-1">Invite collaborators and manage project access.</p>
        </div>
        <button onClick={fetchMembers} className="btn-secondary text-sm flex items-center gap-2">
          <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
        </button>
      </div>

      {/* Project selector */}
      <div className="glass-card p-4 mb-6 flex items-center gap-4">
        <Users className="w-5 h-5 text-brand-500 shrink-0" />
        <div className="flex-1">
          <label className="text-xs text-muted-foreground mb-1 block">Project</label>
          <select className="input-field text-sm py-1.5" value={selectedProject}
            onChange={e => setSelectedProject(e.target.value)}>
            <option value="">Select a project</option>
            {projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
        </div>
        <div className="text-right">
          <p className="text-xs text-muted-foreground">Members</p>
          <p className="text-2xl font-black">{members.length}</p>
        </div>
      </div>

      <div className="grid lg:grid-cols-3 gap-6">
        {/* Members list */}
        <div className="lg:col-span-2 glass-card p-5">
          <h2 className="font-bold text-sm mb-4">
            Team Members — {selectedProjectName}
          </h2>
          {loading ? (
            <div className="space-y-3">
              {[1,2,3].map(i => <div key={i} className="h-14 bg-muted/30 rounded-xl animate-pulse" />)}
            </div>
          ) : members.length === 0 ? (
            <div className="text-center py-8">
              <Users className="w-8 h-8 text-muted-foreground mx-auto mb-2 opacity-30" />
              <p className="text-sm text-muted-foreground">No team members yet</p>
              <p className="text-xs text-muted-foreground mt-1">Invite collaborators using the form →</p>
            </div>
          ) : (
            <div className="space-y-2">
              {members.map((member, i) => {
                const role = member.role || "viewer";
                const { icon: RoleIcon, color, bg } = ROLE_STYLES[role] || ROLE_STYLES.viewer;
                const name = member.user?.full_name || member.user?.email || "Unknown";
                const email = member.user?.email || "";
                const initials = name.split(" ").map((n: string) => n[0]).join("").slice(0, 2).toUpperCase();

                return (
                  <motion.div key={member.id} initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }}
                    transition={{ delay: i * 0.05 }}
                    className="flex items-center gap-3 p-3 rounded-xl bg-muted/20 hover:bg-muted/30 transition-colors">
                    <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-brand-500 to-violet-500 flex items-center justify-center text-white text-sm font-bold shrink-0">
                      {initials}
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium truncate">{name}</p>
                      <p className="text-xs text-muted-foreground truncate">{email}</p>
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      <select
                        value={role}
                        onChange={e => handleRoleChange(member.id, e.target.value)}
                        className={`text-xs px-2 py-1 rounded-lg border-0 outline-none font-medium cursor-pointer ${bg} ${color}`}
                      >
                        <option value="admin">Admin</option>
                        <option value="editor">Editor</option>
                        <option value="viewer">Viewer</option>
                      </select>
                      <button onClick={() => handleRemove(member.id)}
                        className="text-muted-foreground hover:text-rose-400 transition-colors p-1">
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </motion.div>
                );
              })}
            </div>
          )}
        </div>

        {/* Invite form */}
        <div className="space-y-4">
          <div className="glass-card p-5">
            <h2 className="font-bold text-sm mb-4 flex items-center gap-2">
              <UserPlus className="w-4 h-4 text-brand-500" /> Invite Member
            </h2>
            <div className="space-y-3">
              <div>
                <label className="text-xs text-muted-foreground mb-1 block">Email Address</label>
                <input
                  type="email"
                  className="input-field text-sm"
                  placeholder="colleague@company.com"
                  value={inviteEmail}
                  onChange={e => setInviteEmail(e.target.value)}
                  onKeyDown={e => e.key === "Enter" && handleInvite()}
                />
              </div>
              <div>
                <label className="text-xs text-muted-foreground mb-1 block">Role</label>
                <select className="input-field text-sm" value={inviteRole}
                  onChange={e => setInviteRole(e.target.value)}>
                  <option value="viewer">Viewer — read-only access</option>
                  <option value="editor">Editor — can train & deploy</option>
                  <option value="admin">Admin — full access</option>
                </select>
              </div>
              <button onClick={handleInvite} disabled={inviting || !inviteEmail || !selectedProject}
                className="btn-primary w-full text-sm flex items-center justify-center gap-2 disabled:opacity-50">
                {inviting ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Mail className="w-3.5 h-3.5" />}
                Send Invitation
              </button>
            </div>
          </div>

          {/* Role legend */}
          <div className="glass-card p-5">
            <h3 className="font-bold text-xs text-muted-foreground uppercase tracking-wider mb-3">Role Permissions</h3>
            <div className="space-y-2">
              {Object.entries(ROLE_STYLES).map(([role, { icon: Icon, color, bg }]) => (
                <div key={role} className="flex items-center gap-2">
                  <div className={`w-6 h-6 rounded-lg ${bg} flex items-center justify-center`}>
                    <Icon className={`w-3 h-3 ${color}`} />
                  </div>
                  <div>
                    <p className="text-xs font-medium capitalize">{role}</p>
                    <p className="text-xs text-muted-foreground">
                      {role === "admin" ? "Full access + invite members" :
                       role === "editor" ? "Train models, deploy, edit datasets" :
                       "View projects, models, results"}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
