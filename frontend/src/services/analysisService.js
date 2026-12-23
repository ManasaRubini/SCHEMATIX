import { apiClient } from "./api";

export const analysisService = {
  async uploadSchema(projectId, file) {
    const formData = new FormData();
    formData.append("file", file);
    const { data } = await apiClient.post(`/projects/${projectId}/upload/schema`, formData, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    return data;
  },
  async uploadSource(projectId, file) {
    const formData = new FormData();
    formData.append("file", file);
    const { data } = await apiClient.post(`/projects/${projectId}/upload/source`, formData, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    return data;
  },
  async getSchema(projectId, versionId = null) {
    const params = versionId ? { version_id: versionId } : {};
    const { data } = await apiClient.get(`/projects/${projectId}/schema`, { params });
    return data;
  },
  async getSource(projectId) {
    const { data } = await apiClient.get(`/projects/${projectId}/source`);
    return data;
  },
  async getFileContent(projectId, fileId) {
    const { data } = await apiClient.get(`/projects/${projectId}/source/files/${fileId}/content`);
    return data;
  },
};
