import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Database, Pencil, Trash2, FileCode2, Layers, Activity, Clock } from "lucide-react";
import { projectService } from "../services/projectService";
import { useToast } from "../hooks/useAppContexts";
import { LoadingSpinner } from "../components/LoadingSpinner";
import { ProjectFormModal } from "../components/ProjectFormModal";
import { ConfirmDeleteModal } from "../components/ConfirmDeleteModal";
import { extractErrorMessage, formatDateTime } from "../utils/helpers";

export function ProjectDetailPage() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const toast = useToast();

  const [project, setProject] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [editOpen, setEditOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const loadProject = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await projectService.get(projectId);
      setProject(data);
    } catch (err) {
      setError(extractErrorMessage(err, "Project could not be loaded."));
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  useEffect(() => {
    loadProject();
  }, [loadProject]);

  async function handleUpdate(payload) {
    setSubmitting(true);
    try {
      const updated = await projectService.update(projectId, payload);
      setProject(updated);
      setEditOpen(false);
      toast.success("Project updated successfully.", "Updated");
    } catch (err) {
      toast.error(extractErrorMessage(err, "Failed to update project."));
    } finally {
      setSubmitting(false);
    }
  }

  async function handleDelete() {
    setSubmitting(true);
    try {
      await projectService.remove(projectId);
      toast.success("Project deleted successfully.", "Deleted");
      navigate("/projects", { replace: true });
    } catch (err) {
      toast.error(extractErrorMessage(err, "Failed to delete project."));
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) {
    return <LoadingSpinner label="Loading project details..." />;
  }

  if (error || !project) {
    return (
      <div className="space-y-4">
        <Link to="/projects" className="btn-secondary">
          <ArrowLeft className="h-4 w-4" />
          Back to Projects
        </Link>
        <div className="surface-card p-8 text-center text-sm text-red-600 dark:text-red-400">
          {error || "Project not found."}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div className="space-y-2">
          <Link
            to="/projects"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            All Projects
          </Link>
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-50 text-brand-600 dark:bg-brand-950/60 dark:text-brand-400">
              <Database className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
                {project.name}
              </h1>
              <div className="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
                <span className="font-semibold uppercase">{project.database_type}</span>
                <span>•</span>
                <span className="rounded-full bg-slate-100 px-2 py-0.5 capitalize text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                  {project.status}
                </span>
                <span>•</span>
                <span className="font-mono">{project.id}</span>
              </div>
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <Link to={`/schema-explorer?project=${project.id}`} className="btn-primary">
            <Database className="h-4 w-4" />
            Schema Explorer
          </Link>
          <Link to={`/source-analyzer?project=${project.id}`} className="btn-secondary">
            <FileCode2 className="h-4 w-4" />
            Source Analyzer
          </Link>
          <button type="button" onClick={() => setEditOpen(true)} className="btn-secondary">
            <Pencil className="h-4 w-4" />
            Edit
          </button>
          <button type="button" onClick={() => setDeleteOpen(true)} className="btn-danger">
            <Trash2 className="h-4 w-4" />
            Delete
          </button>
        </div>
      </div>

      {/* Metadata Summary Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="surface-card p-5">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500 dark:text-slate-400">
            <span>Uploaded Files</span>
            <FileCode2 className="h-4 w-4" />
          </div>
          <div className="mt-2 font-mono text-2xl font-bold text-slate-900 dark:text-white">
            {project.file_count}
          </div>
        </div>
        <div className="surface-card p-5">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500 dark:text-slate-400">
            <span>Schema Versions</span>
            <Database className="h-4 w-4" />
          </div>
          <div className="mt-2 font-mono text-2xl font-bold text-slate-900 dark:text-white">
            {project.schema_version_count}
          </div>
        </div>
        <div className="surface-card p-5">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500 dark:text-slate-400">
            <span>Source Components</span>
            <Layers className="h-4 w-4" />
          </div>
          <div className="mt-2 font-mono text-2xl font-bold text-slate-900 dark:text-white">
            {project.component_count}
          </div>
        </div>
        <div className="surface-card p-5">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500 dark:text-slate-400">
            <span>Migration Analyses</span>
            <Activity className="h-4 w-4" />
          </div>
          <div className="mt-2 font-mono text-2xl font-bold text-slate-900 dark:text-white">
            {project.analysis_count}
          </div>
        </div>
      </div>

      {/* Overview & Phase 2 Notice */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="surface-card p-6 lg:col-span-7">
          <h2 className="text-base font-semibold text-slate-900 dark:text-white">Project Overview</h2>
          <p className="mt-2 text-sm leading-relaxed text-slate-600 dark:text-slate-300">
            {project.description || "No description provided for this project yet."}
          </p>
          <div className="mt-6 grid grid-cols-1 gap-4 border-t border-slate-200 pt-4 text-xs sm:grid-cols-2 dark:border-slate-800">
            <div className="flex items-center gap-2 text-slate-500 dark:text-slate-400">
              <Clock className="h-4 w-4 shrink-0" />
              <span>Created: {formatDateTime(project.created_at)}</span>
            </div>
            <div className="flex items-center gap-2 text-slate-500 dark:text-slate-400">
              <Clock className="h-4 w-4 shrink-0" />
              <span>Updated: {formatDateTime(project.updated_at)}</span>
            </div>
          </div>
        </div>

        <div className="surface-card p-6 lg:col-span-5">
          <h2 className="text-base font-semibold text-slate-900 dark:text-white">
            Upcoming Analysis Modules
          </h2>
          <p className="mt-2 text-sm text-slate-500 dark:text-slate-400">
            This project is ready for the next development phases:
          </p>
          <ul className="mt-4 space-y-2.5 text-sm text-slate-700 dark:text-slate-300">
            <li className="flex items-center justify-between">
              <span>SQL Schema Upload &amp; SQLGlot Parser</span>
              <span className="rounded bg-emerald-500/15 px-2 py-0.5 text-[11px] font-semibold text-emerald-700 dark:text-emerald-300">
                Active (P2)
              </span>
            </li>
            <li className="flex items-center justify-between">
              <span>Python/Java Source &amp; ZIP Extraction</span>
              <span className="rounded bg-emerald-500/15 px-2 py-0.5 text-[11px] font-semibold text-emerald-700 dark:text-emerald-300">
                Active (P2)
              </span>
            </li>
            <li className="flex items-center justify-between">
              <span>NetworkX &amp; React Flow Dependency Graph</span>
              <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600 dark:bg-navy-800 dark:text-slate-400">
                Phase 3
              </span>
            </li>
            <li className="flex items-center justify-between">
              <span>Migration Impact &amp; Risk Rules</span>
              <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600 dark:bg-navy-800 dark:text-slate-400">
                Phase 4
              </span>
            </li>
          </ul>
        </div>
      </div>

      <ProjectFormModal
        isOpen={editOpen}
        onClose={() => setEditOpen(false)}
        onSubmit={handleUpdate}
        initialData={project}
        submitting={submitting}
      />

      <ConfirmDeleteModal
        isOpen={deleteOpen}
        onClose={() => setDeleteOpen(false)}
        onConfirm={handleDelete}
        itemName={project.name}
        submitting={submitting}
      />
    </div>
  );
}
