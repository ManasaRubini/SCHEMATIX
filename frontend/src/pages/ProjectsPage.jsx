import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Plus,
  Search,
  Database,
  Pencil,
  Trash2,
  FolderOpen,
  ArrowUpRight,
  Copy,
  FileCode2,
} from "lucide-react";
import { projectService } from "../services/projectService";
import { useToast } from "../hooks/useAppContexts";
import { LoadingSpinner } from "../components/LoadingSpinner";
import { ProjectFormModal } from "../components/ProjectFormModal";
import { ConfirmDeleteModal } from "../components/ConfirmDeleteModal";
import { extractErrorMessage, formatDate } from "../utils/helpers";

const HEALTH_BADGES = {
  Healthy: "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300",
  "Needs Review": "bg-amber-500/15 text-amber-700 dark:text-amber-300",
  "High Risk": "bg-orange-500/15 text-orange-700 dark:text-orange-300",
  Critical: "bg-red-500/15 text-red-700 dark:text-red-300",
  "Not Analyzed": "bg-slate-100 text-slate-600 dark:bg-navy-800 dark:text-slate-300",
};

export function ProjectsPage() {
  const toast = useToast();
  const [projects, setProjects] = useState([]);
  const [total, setTotal] = useState(0);
  const [search, setSearch] = useState("");
  const [sortBy, setSortBy] = useState("updated_at");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [formOpen, setFormOpen] = useState(false);
  const [editingProject, setEditingProject] = useState(null);
  const [deletingProject, setDeletingProject] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  const loadProjects = useCallback(async (query = "", sort = "updated_at") => {
    setLoading(true);
    setError("");
    try {
      const data = await projectService.list(query, sort);
      setProjects(data.items || []);
      setTotal(data.total ?? 0);
    } catch (err) {
      setError(extractErrorMessage(err, "Failed to load projects."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      loadProjects(search, sortBy);
    }, 200);
    return () => window.clearTimeout(timer);
  }, [search, sortBy, loadProjects]);

  function openCreate() {
    setEditingProject(null);
    setFormOpen(true);
  }

  function openEdit(project) {
    setEditingProject(project);
    setFormOpen(true);
  }

  async function handleFormSubmit(payload) {
    setSubmitting(true);
    try {
      if (editingProject) {
        await projectService.update(editingProject.id, payload);
        toast.success(`Project "${payload.name}" updated.`, "Project Updated");
      } else {
        await projectService.create(payload);
        toast.success(`Project "${payload.name}" created.`, "Project Created");
      }
      setFormOpen(false);
      setEditingProject(null);
      await loadProjects(search, sortBy);
    } catch (err) {
      toast.error(extractErrorMessage(err, "Failed to save project."));
    } finally {
      setSubmitting(false);
    }
  }

  async function handleDuplicate(project) {
    try {
      await projectService.duplicate(project.id);
      toast.success(`Duplicated configuration for "${project.name}".`, "Project Duplicated");
      await loadProjects(search, sortBy);
    } catch (err) {
      toast.error(extractErrorMessage(err, "Failed to duplicate project."));
    }
  }

  async function handleConfirmDelete() {
    if (!deletingProject) return;
    setSubmitting(true);
    try {
      await projectService.remove(deletingProject.id);
      toast.success(`Project "${deletingProject.name}" deleted.`, "Project Deleted");
      setDeletingProject(null);
      await loadProjects(search, sortBy);
    } catch (err) {
      toast.error(extractErrorMessage(err, "Failed to delete project."));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            My Projects
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Manage isolated workspaces for your PostgreSQL schemas and backend source code.
          </p>
        </div>
        <button type="button" onClick={openCreate} className="btn-primary">
          <Plus className="h-4 w-4" />
          New Project
        </button>
      </div>

      {/* Search & Sort */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-1 flex-col gap-3 sm:flex-row sm:items-center">
          <div className="relative w-full max-w-md">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search projects by name, description, or language..."
              className="input-field pl-9"
              aria-label="Search projects"
            />
          </div>
          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
            className="input-field w-44"
            aria-label="Sort projects"
          >
            <option value="updated_at">Sort: Last Updated</option>
            <option value="created_at">Sort: Newest</option>
            <option value="name">Sort: Name (A–Z)</option>
          </select>
        </div>
        <div className="text-xs font-medium text-slate-500 dark:text-slate-400">
          Showing {projects.length} of {total} project{total === 1 ? "" : "s"}
        </div>
      </div>

      {loading ? (
        <LoadingSpinner label="Loading projects..." />
      ) : error ? (
        <div className="surface-card p-6 text-center text-sm text-red-600 dark:text-red-400">
          {error}
        </div>
      ) : projects.length === 0 ? (
        <div className="surface-card flex flex-col items-center justify-center px-6 py-16 text-center">
          <FolderOpen className="h-10 w-10 text-slate-400" />
          <h2 className="mt-4 text-base font-semibold text-slate-900 dark:text-white">
            {search.trim() ? "No matching projects found" : "No projects created yet"}
          </h2>
          <p className="mt-1 max-w-sm text-sm text-slate-500 dark:text-slate-400">
            {search.trim()
              ? "Try adjusting your search keywords or clear the filter."
              : "Create your first project to upload PostgreSQL schemas, analyze source code, and inspect dependencies."}
          </p>
          {!search.trim() && (
            <button type="button" onClick={openCreate} className="btn-primary mt-5">
              <Plus className="h-4 w-4" />
              Create First Project
            </button>
          )}
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {projects.map((project) => {
            const healthCls =
              HEALTH_BADGES[project.health_status] || HEALTH_BADGES["Not Analyzed"];
            return (
              <div key={project.id} className="surface-card flex flex-col p-5 transition-all hover:border-brand-500/40">
                <div className="flex items-start justify-between gap-3">
                  <div className="flex min-w-0 items-center gap-2.5">
                    <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-brand-500/15 text-brand-600 dark:text-cyan-400">
                      <Database className="h-4 w-4" />
                    </div>
                    <div className="min-w-0">
                      <Link
                        to={`/projects/${project.id}`}
                        className="block truncate text-sm font-semibold text-slate-900 hover:text-brand-500 dark:text-white dark:hover:text-cyan-400"
                      >
                        {project.name}
                      </Link>
                      <span className="text-[11px] font-medium uppercase tracking-wide text-slate-500 dark:text-slate-400">
                        {project.database_type} • {project.programming_language}
                      </span>
                    </div>
                  </div>
                  <span className={`shrink-0 rounded-full px-2 py-0.5 text-[11px] font-semibold ${healthCls}`}>
                    {project.health_status}
                  </span>
                </div>

                <p className="mt-3 line-clamp-2 min-h-[2.5rem] text-sm text-slate-600 dark:text-slate-400">
                  {project.description || "No description provided."}
                </p>

                <div className="mt-4 grid grid-cols-4 gap-2 rounded-lg bg-slate-50 p-2.5 text-center dark:bg-navy-950/70">
                  <div>
                    <div className="font-mono text-sm font-semibold text-slate-900 dark:text-white">
                      {project.table_count ?? 0}
                    </div>
                    <div className="text-[10px] uppercase tracking-wide text-slate-500 dark:text-slate-400">
                      Tables
                    </div>
                  </div>
                  <div>
                    <div className="font-mono text-sm font-semibold text-slate-900 dark:text-white">
                      {project.query_count ?? 0}
                    </div>
                    <div className="text-[10px] uppercase tracking-wide text-slate-500 dark:text-slate-400">
                      Queries
                    </div>
                  </div>
                  <div>
                    <div className="font-mono text-sm font-semibold text-slate-900 dark:text-white">
                      {project.file_count}
                    </div>
                    <div className="text-[10px] uppercase tracking-wide text-slate-500 dark:text-slate-400">
                      Files
                    </div>
                  </div>
                  <div>
                    <div className="font-mono text-sm font-semibold text-slate-900 dark:text-white">
                      {project.analysis_count}
                    </div>
                    <div className="text-[10px] uppercase tracking-wide text-slate-500 dark:text-slate-400">
                      Runs
                    </div>
                  </div>
                </div>

                <div className="mt-4 flex items-center justify-between border-t border-slate-200 pt-3 dark:border-navy-800">
                  <span className="text-xs text-slate-500 dark:text-slate-400">
                    Updated {formatDate(project.updated_at)}
                  </span>
                  <div className="flex items-center gap-1">
                    <Link
                      to={`/schema-explorer?project=${project.id}`}
                      className="rounded-md p-1.5 text-slate-500 hover:bg-slate-100 hover:text-cyan-500 dark:text-slate-400 dark:hover:bg-navy-800 dark:hover:text-cyan-400"
                      title="Schema Explorer"
                    >
                      <Database className="h-4 w-4" />
                    </Link>
                    <Link
                      to={`/source-analyzer?project=${project.id}`}
                      className="rounded-md p-1.5 text-slate-500 hover:bg-slate-100 hover:text-violet-500 dark:text-slate-400 dark:hover:bg-navy-800 dark:hover:text-violet-400"
                      title="Source Analyzer"
                    >
                      <FileCode2 className="h-4 w-4" />
                    </Link>
                    <button
                      type="button"
                      onClick={() => handleDuplicate(project)}
                      className="rounded-md p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-navy-800 dark:hover:text-white"
                      title="Duplicate configuration"
                    >
                      <Copy className="h-4 w-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => openEdit(project)}
                      className="rounded-md p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-navy-800 dark:hover:text-white"
                      title="Edit project"
                    >
                      <Pencil className="h-4 w-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => setDeletingProject(project)}
                      className="rounded-md p-1.5 text-slate-500 hover:bg-red-50 hover:text-red-600 dark:text-slate-400 dark:hover:bg-red-950/40 dark:hover:text-red-400"
                      title="Delete project"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                    <Link
                      to={`/projects/${project.id}`}
                      className="rounded-md p-1.5 text-brand-600 hover:bg-brand-50 dark:text-brand-400 dark:hover:bg-navy-800"
                      title="Open project"
                    >
                      <ArrowUpRight className="h-4 w-4" />
                    </Link>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      <ProjectFormModal
        isOpen={formOpen}
        onClose={() => {
          setFormOpen(false);
          setEditingProject(null);
        }}
        onSubmit={handleFormSubmit}
        initialData={editingProject}
        submitting={submitting}
      />

      <ConfirmDeleteModal
        isOpen={Boolean(deletingProject)}
        onClose={() => setDeletingProject(null)}
        onConfirm={handleConfirmDelete}
        itemName={deletingProject?.name}
        submitting={submitting}
      />
    </div>
  );
}
