import { apiClient } from "./api";

export const authService = {
  async register(payload) {
    const { data } = await apiClient.post("/auth/register", payload);
    return data;
  },
  async login(payload) {
    const { data } = await apiClient.post("/auth/login", payload);
    return data;
  },
  async logout() {
    const { data } = await apiClient.post("/auth/logout");
    return data;
  },
  async getMe() {
    const { data } = await apiClient.get("/auth/me");
    return data;
  },
  async updateProfile(payload) {
    const { data } = await apiClient.put("/auth/me", payload);
    return data;
  },
};
