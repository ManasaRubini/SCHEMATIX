import { apiClient } from "./api";

export const projectService = {
  async list(search = "", sortBy = "updated_at") {
    const params = { sort_by: sortBy };
    if (search.trim()) params.search = search.trim();
    const { data } = await apiClient.get("/projects", { params });
    return data;
  },
  async get(projectId) {
    const { data } = await apiClient.get(`/projects/${projectId}`);
    return data;
  },
  async create(payload) {
    const { data } = await apiClient.post("/projects", payload);
    return data;
  },
  async update(projectId, payload) {
    const { data } = await apiClient.put(`/projects/${projectId}`, payload);
    return data;
  },
  async duplicate(projectId) {
    const { data } = await apiClient.post(`/projects/${projectId}/duplicate`);
    return data;
  },
  async remove(projectId) {
    const { data } = await apiClient.delete(`/projects/${projectId}`);
    return data;
  },
  async getDashboardSummary() {
    const { data } = await apiClient.get("/dashboard/summary");
    return data;
  },
  async getHealth() {
    const { data } = await apiClient.get("/health");
    return data;
  },
};
