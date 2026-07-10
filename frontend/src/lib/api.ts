import axios from "axios";

const api = axios.create({
  baseURL: process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000",
  withCredentials: false,
});

api.interceptors.request.use((config) => {
  if (typeof window !== "undefined") {
    const token = localStorage.getItem("ns_access_token");
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
  }
  return config;
});

api.interceptors.response.use(
  (res) => res,
  async (error) => {
    if (error.response?.status === 401 && typeof window !== "undefined") {
      const refresh = localStorage.getItem("ns_refresh_token");
      if (refresh) {
        try {
          const res = await axios.post(
            `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}/api/auth/refresh`,
            { refresh_token: refresh }
          );
          localStorage.setItem("ns_access_token", res.data.access_token);
          error.config.headers.Authorization = `Bearer ${res.data.access_token}`;
          return api.request(error.config);
        } catch {
          localStorage.removeItem("ns_access_token");
          localStorage.removeItem("ns_refresh_token");
          window.location.href = "/auth/login";
        }
      }
    }
    return Promise.reject(error);
  }
);

export default api;

// ─── Auth ─────────────────────────────────────────────────────────────────────
export const authApi = {
  login: (email: string, password: string) =>
    api.post("/api/auth/login", { email, password }),
  register: (data: { email: string; username: string; full_name: string; password: string }) =>
    api.post("/api/auth/register", data),
  me: () => api.get("/api/auth/me"),
  logout: () => {
    localStorage.removeItem("ns_access_token");
    localStorage.removeItem("ns_refresh_token");
  },
  forgotPassword: (email: string) =>
    api.post("/api/auth/forgot-password", { email }),
  resetPassword: (token: string, password: string) =>
    api.post("/api/auth/reset-password", { token, password }),
};

// ─── Projects ─────────────────────────────────────────────────────────────────
export const projectsApi = {
  list: (archived = false) => api.get(`/api/projects/?archived=${archived}`),
  create: (data: any) => api.post("/api/projects/", data),
  get: (id: string) => api.get(`/api/projects/${id}`),
  update: (id: string, data: any) => api.patch(`/api/projects/${id}`, data),
  archive: (id: string) => api.post(`/api/projects/${id}/archive`),
  delete: (id: string) => api.delete(`/api/projects/${id}`),
};

// ─── Datasets ─────────────────────────────────────────────────────────────────
export const datasetsApi = {
  list: (projectId?: string) =>
    api.get(`/api/datasets/${projectId ? `?project_id=${projectId}` : ""}`),
  upload: (formData: FormData) =>
    api.post("/api/datasets/upload", formData, {
      headers: { "Content-Type": "multipart/form-data" },
    }),
  get: (id: string) => api.get(`/api/datasets/${id}`),
  delete: (id: string) => api.delete(`/api/datasets/${id}`),
};

// ─── Training ─────────────────────────────────────────────────────────────────
export const trainingApi = {
  start: (config: any) => api.post("/api/training/start", config),
  status: (id: string) => api.get(`/api/training/${id}/status`),
  cancel: (id: string) => api.post(`/api/training/${id}/cancel`),
};

// ─── Models ───────────────────────────────────────────────────────────────────
export const modelsApi = {
  list: (projectId?: string) =>
    api.get(`/api/models/${projectId ? `?project_id=${projectId}` : ""}`),
  get: (id: string) => api.get(`/api/models/${id}`),
  setChampion: (id: string) => api.post(`/api/models/${id}/champion`),
  delete: (id: string) => api.delete(`/api/models/${id}`),
};
