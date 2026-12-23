import { useState, useEffect } from "react";
import { Modal } from "./Modal";

export function ProjectFormModal({ isOpen, onClose, onSubmit, initialData = null, submitting = false }) {
  const isEditing = Boolean(initialData);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [databaseType, setDatabaseType] = useState("postgresql");
  const [programmingLanguage, setProgrammingLanguage] = useState("python");
  const [applicationType, setApplicationType] = useState("backend_api");
  const [errors, setErrors] = useState({});

  useEffect(() => {
    if (isOpen) {
      setName(initialData?.name || "");
      setDescription(initialData?.description || "");
      setDatabaseType(initialData?.database_type || "postgresql");
      setProgrammingLanguage(initialData?.programming_language || "python");
      setApplicationType(initialData?.application_type || "backend_api");
      setErrors({});
    }
  }, [isOpen, initialData]);

  function handleSubmit(e) {
    e.preventDefault();
    const nextErrors = {};
    if (name.trim().length < 2) {
      nextErrors.name = "Project name must be at least 2 characters.";
    }
    if (name.trim().length > 140) {
      nextErrors.name = "Project name must be under 140 characters.";
    }
    if (description.length > 2000) {
      nextErrors.description = "Description cannot exceed 2000 characters.";
    }
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;

    onSubmit({
      name: name.trim(),
      description: description.trim() || null,
      database_type: databaseType,
      programming_language: programmingLanguage,
      application_type: applicationType,
    });
  }

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={isEditing ? "Edit Project" : "Create New Project"}
      description={
        isEditing
          ? "Update your project metadata and target stack."
          : "Create an isolated workspace for schema exploration, code analysis, and migration checks."
      }
    >
      <form onSubmit={handleSubmit} className="space-y-4" noValidate>
        <div>
          <label htmlFor="project-name" className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-300">
            Project Name <span className="text-red-500">*</span>
          </label>
          <input
            id="project-name"
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="e.g., University Student Portal"
            className="input-field"
            disabled={submitting}
            autoFocus
          />
          {errors.name && <p className="mt-1 text-xs text-red-600 dark:text-red-400">{errors.name}</p>}
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div>
            <label htmlFor="project-db-type" className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-300">
              Database
            </label>
            <select
              id="project-db-type"
              value={databaseType}
              onChange={(e) => setDatabaseType(e.target.value)}
              className="input-field"
              disabled={submitting}
            >
              <option value="postgresql">PostgreSQL</option>
            </select>
          </div>
          <div>
            <label htmlFor="project-lang" className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-300">
              Language
            </label>
            <select
              id="project-lang"
              value={programmingLanguage}
              onChange={(e) => setProgrammingLanguage(e.target.value)}
              className="input-field"
              disabled={submitting}
            >
              <option value="python">Python</option>
              <option value="java">Java</option>
              <option value="sql">SQL</option>
              <option value="mixed">Mixed</option>
            </select>
          </div>
          <div>
            <label htmlFor="project-app-type" className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-300">
              App Type
            </label>
            <select
              id="project-app-type"
              value={applicationType}
              onChange={(e) => setApplicationType(e.target.value)}
              className="input-field"
              disabled={submitting}
            >
              <option value="backend_api">Backend API</option>
              <option value="web_app">Web App</option>
              <option value="microservice">Microservice</option>
              <option value="data_pipeline">Data Pipeline</option>
              <option value="other">Other</option>
            </select>
          </div>
        </div>

        <div>
          <label htmlFor="project-description" className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-300">
            Description
          </label>
          <textarea
            id="project-description"
            rows={3}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Briefly describe the database schema and backend services..."
            className="input-field resize-none"
            disabled={submitting}
          />
          {errors.description && (
            <p className="mt-1 text-xs text-red-600 dark:text-red-400">{errors.description}</p>
          )}
        </div>

        <div className="flex justify-end gap-2.5 pt-2">
          <button type="button" onClick={onClose} className="btn-secondary" disabled={submitting}>
            Cancel
          </button>
          <button type="submit" className="btn-primary" disabled={submitting}>
            {submitting ? (isEditing ? "Saving..." : "Creating...") : isEditing ? "Save Changes" : "Create Project"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
