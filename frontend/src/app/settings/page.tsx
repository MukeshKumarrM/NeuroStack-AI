"use client";
import { useState, useEffect } from "react";
import { useAuthStore } from "@/lib/store";
import { Settings, User, Key, Bell, Shield, Copy, Plus, Trash2, Eye, EyeOff, RefreshCw } from "lucide-react";
import toast from "react-hot-toast";
import api from "@/lib/api";

const TABS = [
  { id: "profile", label: "Profile", icon: User },
  { id: "api", label: "API Keys", icon: Key },
  { id: "notifications", label: "Notifications", icon: Bell },
  { id: "security", label: "Security", icon: Shield },
];

export default function SettingsPage() {
  const { user, setUser } = useAuthStore();
  const [activeTab, setActiveTab] = useState("profile");
  const [saving, setSaving] = useState(false);
  const [profile, setProfile] = useState({
    full_name: user?.full_name || "",
    username: user?.username || "",
  });
  const [passwords, setPasswords] = useState({ current: "", next: "", confirm: "" });
  const [showPw, setShowPw] = useState(false);
  const [apiKeys, setApiKeys] = useState<any[]>([]);
  const [loadingKeys, setLoadingKeys] = useState(false);
  const [newKeyName, setNewKeyName] = useState("");
  const [createdKey, setCreatedKey] = useState<string | null>(null);
  const [notifications, setNotifications] = useState({
    training_complete: true,
    deployment_failed: true,
    drift_detected: true,
    weekly_summary: false,
  });

  useEffect(() => {
    if (user) {
      setProfile({ full_name: user.full_name || "", username: user.username || "" });
    }
  }, [user]);

  useEffect(() => {
    if (activeTab === "api") fetchKeys();
  }, [activeTab]);

  async function fetchKeys() {
    setLoadingKeys(true);
    try {
      const res = await api.get("/api/keys/");
      setApiKeys(res.data || []);
    } catch { setApiKeys([]); }
    finally { setLoadingKeys(false); }
  }

  async function saveProfile() {
    setSaving(true);
    try {
      const res = await api.patch("/api/auth/me", profile);
      setUser(res.data);
      toast.success("Profile updated");
    } catch (e: any) {
      toast.error(e?.response?.data?.detail || "Save failed");
    } finally { setSaving(false); }
  }

  async function changePassword() {
    if (passwords.next !== passwords.confirm) return toast.error("Passwords don't match");
    if (passwords.next.length < 8) return toast.error("Password must be at least 8 characters");
    setSaving(true);
    try {
      await api.post("/api/auth/me/change-password", {
        current_password: passwords.current,
        new_password: passwords.next,
      });
      toast.success("Password changed");
      setPasswords({ current: "", next: "", confirm: "" });
    } catch (e: any) {
      toast.error(e?.response?.data?.detail || "Password change failed");
    } finally { setSaving(false); }
  }

  async function createApiKey() {
    if (!newKeyName.trim()) return;
    try {
      const res = await api.post("/api/keys/", { name: newKeyName });
      setCreatedKey(res.data.raw_key || res.data.key);
      setNewKeyName("");
      await fetchKeys();
      toast.success("API key created — copy it now, it won't be shown again");
    } catch (e: any) {
      toast.error(e?.response?.data?.detail || "Failed to create key");
    }
  }

  async function revokeKey(id: string) {
    try {
      await api.delete(`/api/keys/${id}`);
      setApiKeys(prev => prev.filter(k => k.id !== id));
      toast.success("Key revoked");
    } catch { toast.error("Failed to revoke key"); }
  }

  return (
    <div className="p-6 md:p-8 animate-fade-in">
      <div className="mb-8">
        <h1 className="text-2xl font-black">Settings</h1>
        <p className="text-muted-foreground text-sm mt-1">Manage your account, API keys, and security.</p>
      </div>

      <div className="flex gap-6">
        {/* Tab nav */}
        <div className="w-48 shrink-0 space-y-1">
          {TABS.map((tab) => (
            <button key={tab.id} onClick={() => setActiveTab(tab.id)}
              className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-all ${
                activeTab === tab.id
                  ? "bg-brand-500/10 text-brand-600 dark:text-brand-400"
                  : "text-muted-foreground hover:text-foreground hover:bg-muted/50"
              }`}>
              <tab.icon className="w-4 h-4" />
              {tab.label}
            </button>
          ))}
        </div>

        {/* Content */}
        <div className="flex-1 max-w-xl space-y-4">

          {/* Profile */}
          {activeTab === "profile" && (
            <div className="glass-card p-6 space-y-5">
              <h2 className="font-bold text-sm">Profile Information</h2>
              <div className="flex items-center gap-4">
                <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-brand-500 to-violet-500 flex items-center justify-center text-white text-2xl font-black">
                  {(profile.full_name || user?.email || "U").charAt(0).toUpperCase()}
                </div>
                <div>
                  <p className="text-sm font-medium">{user?.email}</p>
                  <p className="text-xs text-muted-foreground mt-0.5">
                    {user?.is_verified ? "✓ Email verified" : "⚠ Email not verified"}
                  </p>
                </div>
              </div>
              {[
                { label: "Full Name", key: "full_name", type: "text" },
                { label: "Username", key: "username", type: "text" },
              ].map((f) => (
                <div key={f.key}>
                  <label className="text-sm font-medium mb-1.5 block">{f.label}</label>
                  <input type={f.type} className="input-field" value={(profile as any)[f.key]}
                    onChange={(e) => setProfile({ ...profile, [f.key]: e.target.value })} />
                </div>
              ))}
              <button onClick={saveProfile} disabled={saving}
                className="btn-primary text-sm py-2.5 px-5 flex items-center gap-2 disabled:opacity-60">
                {saving ? <RefreshCw className="w-4 h-4 animate-spin" /> : null}
                Save Changes
              </button>
            </div>
          )}

          {/* API Keys */}
          {activeTab === "api" && (
            <div className="space-y-4">
              <div className="glass-card p-6 space-y-4">
                <h2 className="font-bold text-sm">Create New API Key</h2>
                <div className="flex gap-2">
                  <input type="text" placeholder="Key name (e.g. Production)" className="input-field flex-1"
                    value={newKeyName} onChange={(e) => setNewKeyName(e.target.value)}
                    onKeyDown={(e) => e.key === "Enter" && createApiKey()} />
                  <button onClick={createApiKey} disabled={!newKeyName.trim()}
                    className="btn-primary text-sm px-4 flex items-center gap-2 disabled:opacity-50">
                    <Plus className="w-4 h-4" /> Create
                  </button>
                </div>
                {createdKey && (
                  <div className="bg-emerald-500/10 border border-emerald-500/30 rounded-xl p-4">
                    <p className="text-xs text-emerald-400 font-medium mb-2">
                      Copy this key now — it will not be shown again!
                    </p>
                    <div className="flex items-center gap-2">
                      <code className="text-xs font-mono text-emerald-300 flex-1 break-all">{createdKey}</code>
                      <button onClick={() => { navigator.clipboard.writeText(createdKey); toast.success("Copied!"); }}
                        className="text-emerald-400 hover:text-emerald-300 shrink-0">
                        <Copy className="w-4 h-4" />
                      </button>
                    </div>
                  </div>
                )}
              </div>

              <div className="glass-card p-6">
                <div className="flex items-center justify-between mb-4">
                  <h2 className="font-bold text-sm">Your API Keys</h2>
                  <button onClick={fetchKeys} className="text-muted-foreground hover:text-foreground">
                    <RefreshCw className={`w-4 h-4 ${loadingKeys ? "animate-spin" : ""}`} />
                  </button>
                </div>
                {loadingKeys ? (
                  <div className="space-y-2">{[1,2].map(i => <div key={i} className="h-12 bg-muted/30 rounded animate-pulse" />)}</div>
                ) : apiKeys.length === 0 ? (
                  <p className="text-sm text-muted-foreground text-center py-6">No API keys yet</p>
                ) : (
                  <div className="space-y-2">
                    {apiKeys.map((key) => (
                      <div key={key.id} className="flex items-center justify-between p-3 bg-muted/20 rounded-xl">
                        <div>
                          <p className="text-sm font-medium">{key.name}</p>
                          <p className="text-xs text-muted-foreground font-mono">{key.key_prefix}••••••••</p>
                        </div>
                        <div className="flex items-center gap-3">
                          <span className="text-xs text-muted-foreground">
                            {key.request_count?.toLocaleString()} reqs
                          </span>
                          <span className={`text-xs font-medium ${key.is_active ? "text-emerald-500" : "text-red-400"}`}>
                            {key.is_active ? "Active" : "Revoked"}
                          </span>
                          {key.is_active && (
                            <button onClick={() => revokeKey(key.id)}
                              className="text-muted-foreground hover:text-red-400 transition-colors">
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Notifications */}
          {activeTab === "notifications" && (
            <div className="glass-card p-6 space-y-5">
              <h2 className="font-bold text-sm">Notification Preferences</h2>
              <div className="space-y-3">
                {Object.entries(notifications).map(([key, val]) => (
                  <div key={key} className="flex items-center justify-between py-2">
                    <div>
                      <p className="text-sm font-medium capitalize">{key.replace(/_/g, " ")}</p>
                    </div>
                    <button
                      onClick={() => setNotifications(n => ({ ...n, [key]: !n[key as keyof typeof n] }))}
                      className={`w-10 h-5.5 rounded-full transition-colors relative ${val ? "bg-brand-500" : "bg-muted"}`}
                      style={{ width: 40, height: 22 }}
                    >
                      <span className={`absolute top-0.5 w-4 h-4 bg-white rounded-full shadow transition-transform ${val ? "translate-x-5" : "translate-x-0.5"}`} style={{ transitionDuration: "150ms" }} />
                    </button>
                  </div>
                ))}
              </div>
              <button onClick={() => toast.success("Preferences saved")} className="btn-primary text-sm py-2.5 px-5">
                Save Preferences
              </button>
            </div>
          )}

          {/* Security */}
          {activeTab === "security" && (
            <div className="glass-card p-6 space-y-5">
              <h2 className="font-bold text-sm">Change Password</h2>
              {[
                { label: "Current Password", key: "current" },
                { label: "New Password", key: "next" },
                { label: "Confirm New Password", key: "confirm" },
              ].map((f) => (
                <div key={f.key} className="relative">
                  <label className="text-sm font-medium mb-1.5 block">{f.label}</label>
                  <input
                    type={showPw ? "text" : "password"}
                    className="input-field pr-10"
                    value={(passwords as any)[f.key]}
                    onChange={(e) => setPasswords(p => ({ ...p, [f.key]: e.target.value }))}
                  />
                  {f.key === "current" && (
                    <button onClick={() => setShowPw(s => !s)}
                      className="absolute right-3 top-9 text-muted-foreground hover:text-foreground">
                      {showPw ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                    </button>
                  )}
                </div>
              ))}
              <button onClick={changePassword} disabled={saving || !passwords.current || !passwords.next}
                className="btn-primary text-sm py-2.5 px-5 disabled:opacity-60 flex items-center gap-2">
                {saving && <RefreshCw className="w-4 h-4 animate-spin" />}
                Update Password
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
