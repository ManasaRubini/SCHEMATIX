import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  FolderGit2,
  Activity,
  AlertTriangle,
  ShieldAlert,
  Layers,
  Plus,
  ArrowRight,
  RefreshCw,
} from "lucide-react";
import { projectService } from "../services/projectService";
import { useToast } from "../hooks/useAppContexts";
import { LoadingSpinner } from "../components/LoadingSpinner";
import { ProjectFormModal } from "../components/ProjectFormModal";
import { extractErrorMessage, formatDate } from "../utils/helpers";

const RISK_META = [
  { key: "LOW", label: "Low", barColor: "bg-emerald-500", badge: "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-400" },
  { key: "MEDIUM", label: "Medium", barColor: "bg-amber-500", badge: "bg-amber-50 text-amber-700 dark:bg-amber-950/50 dark:text-amber-400" },
  { key: "HIGH", label: "High", barColor: "bg-orange-500", badge: "bg-orange-50 text-orange-700 dark:bg-orange-950/50 dark:text-orange-400" },
  { key: "CRITICAL", label: "Critical", barColor: "bg-red-500", badge: "bg-red-50 text-red-700 dark:bg-red-950/50 dark:text-red-400" },
];

export function DashboardPage() {
  const toast = useToast();
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [createOpen, setCreateOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const loadSummary = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await projectService.getDashboardSummary();
      setSummary(data);
    } catch (err) {
      setError(extractErrorMessage(err, "Failed to load dashboard metrics."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSummary();
  }, [loadSummary]);

  async function handleCreateProject(payload) {
    setSubmitting(true);
    try {
      await projectService.create(payload);
      toast.success(`Project "${payload.name}" created.`, "Project Created");
      setCreateOpen(false);
      await loadSummary();
    } catch (err) {
      toast.error(extractErrorMessage(err, "Failed to create project."));
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) {
    return <LoadingSpinner label="Loading dashboard metrics from PostgreSQL..." />;
  }

  if (error) {
    return (
      <div className="surface-card p-8 text-center">
        <p className="text-sm font-medium text-red-600 dark:text-red-400">{error}</p>
        <button type="button" onClick={loadSummary} className="btn-secondary mt-4">
          <RefreshCw className="h-4 w-4" />
          Retry
        </button>
      </div>
    );
  }

  const dist = summary?.risk_distribution || { LOW: 0, MEDIUM: 0, HIGH: 0, CRITICAL: 0 };
  const totalRiskEntries = dist.LOW + dist.MEDIUM + dist.HIGH + dist.CRITICAL;

  const statCards = [
    {
      label: "Total Projects",
      value: summary?.total_projects ?? 0,
      icon: FolderGit2,
      accent: "text-brand-600 bg-brand-50 dark:text-brand-400 dark:bg-brand-950/60",
    },
    {
      label: "Schema Analyses",
      value: summary?.total_schema_analyses ?? 0,
      icon: Activity,
      accent: "text-sky-600 bg-sky-50 dark:text-sky-400 dark:bg-sky-950/60",
    },
    {
      label: "High-Risk Changes",
      value: summary?.high_risk_changes ?? 0,
      icon: AlertTriangle,
      accent: "text-orange-600 bg-orange-50 dark:text-orange-400 dark:bg-orange-950/60",
    },
    {
      label: "Critical-Risk Changes",
      value: summary?.critical_risk_changes ?? 0,
      icon: ShieldAlert,
      accent: "text-red-600 bg-red-50 dark:text-red-400 dark:bg-red-950/60",
    },
    {
      label: "Affected Components",
      value: summary?.total_affected_components ?? 0,
      icon: Layers,
      accent: "text-emerald-600 bg-emerald-50 dark:text-emerald-400 dark:bg-emerald-950/60",
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Dashboard
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Live overview of your projects, schema analyses, and migration risk distribution.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <button type="button" onClick={loadSummary} className="btn-secondary">
            <RefreshCw className="h-4 w-4" />
            Refresh
          </button>
          <button type="button" onClick={() => setCreateOpen(true)} className="btn-primary">
            <Plus className="h-4 w-4" />
            New Project
          </button>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5">
        {statCards.map(({ label, value, icon: Icon, accent }) => (
          <div key={label} className="surface-card p-5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium uppercase tracking-wide text-slate-500 dark:text-slate-400">
                {label}
              </span>
              <div className={`rounded-lg p-2 ${accent}`}>
                <Icon className="h-4 w-4" />
              </div>
            </div>
            <div className="mt-3 text-3xl font-bold tracking-tight text-slate-900 dark:text-white">
              {value}
            </div>
          </div>
        ))}
      </div>

      {/* Middle Row: Risk Distribution + Recent Projects */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="surface-card p-6 lg:col-span-5">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900 dark:text-white">
              Migration Risk Distribution
            </h2>
            <span className="text-xs text-slate-500 dark:text-slate-400">
              {totalRiskEntries} total
            </span>
          </div>

          <div className="mt-6 space-y-4">
            {RISK_META.map(({ key, label, barColor }) => {
              const count = dist[key] || 0;
              const pct = totalRiskEntries > 0 ? Math.round((count / totalRiskEntries) * 100) : 0;
              return (
                <div key={key} className="space-y-1.5">
                  <div className="flex items-center justify-between text-sm">
                    <span className="font-medium text-slate-700 dark:text-slate-300">{label}</span>
                    <span className="font-mono text-xs text-slate-500 dark:text-slate-400">
                      {count} ({pct}%)
                    </span>
                  </div>
                  <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                    <div
                      className={`h-full rounded-full transition-all ${barColor}`}
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>

          {totalRiskEntries === 0 && (
            <p className="mt-6 rounded-lg border border-dashed border-slate-200 bg-slate-50 p-3 text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-400">
              No migration analyses have been recorded yet. Schema parsing and impact analysis will
              populate these live counts in Phases 2–4.
            </p>
          )}
        </div>

        <div className="surface-card p-6 lg:col-span-7">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900 dark:text-white">
              Recent Projects
            </h2>
            <Link
              to="/projects"
              className="inline-flex items-center gap-1 text-xs font-medium text-brand-600 hover:text-brand-700 dark:text-brand-400"
            >
              View all <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          {summary?.recent_projects?.length > 0 ? (
            <div className="mt-4 divide-y divide-slate-200 dark:divide-slate-800">
              {summary.recent_projects.map((proj) => (
                <Link
                  key={proj.id}
                  to={`/projects/${proj.id}`}
                  className="flex items-center justify-between gap-4 py-3.5 transition-colors hover:bg-slate-50 dark:hover:bg-slate-800/40 -mx-2 px-2 rounded-lg"
                >
                  <div className="min-w-0">
                    <div className="truncate text-sm font-semibold text-slate-900 dark:text-white">
                      {proj.name}
                    </div>
                    <div className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                      <span className="uppercase">{proj.database_type}</span> • {proj.file_count} files •{" "}
                      {proj.analysis_count} analyses
                    </div>
                  </div>
                  <div className="shrink-0 text-right">
                    <span className="inline-flex rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium capitalize text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                      {proj.status}
                    </span>
                    <div className="mt-1 text-[11px] text-slate-400">
                      {formatDate(proj.updated_at)}
                    </div>
                  </div>
                </Link>
              ))}
            </div>
          ) : (
            <div className="mt-6 flex flex-col items-center justify-center rounded-lg border border-dashed border-slate-200 py-10 text-center dark:border-slate-800">
              <FolderGit2 className="h-8 w-8 text-slate-400" />
              <p className="mt-3 text-sm font-medium text-slate-700 dark:text-slate-300">
                No projects yet
              </p>
              <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                Create your first project to organize PostgreSQL schemas and source code.
              </p>
              <button type="button" onClick={() => setCreateOpen(true)} className="btn-primary mt-4">
                <Plus className="h-4 w-4" />
                Create Project
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Analysis History Table */}
      <div className="surface-card p-6">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-slate-900 dark:text-white">
            Recent Migration Analyses
          </h2>
          <Link
            to="/history"
            className="inline-flex items-center gap-1 text-xs font-medium text-brand-600 hover:text-brand-700 dark:text-brand-400"
          >
            History <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>

        {summary?.recent_analyses?.length > 0 ? (
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-xs font-medium uppercase text-slate-500 dark:border-slate-800 dark:text-slate-400">
                  <th className="pb-2.5 pr-4">Project</th>
                  <th className="pb-2.5 pr-4">Risk Level</th>
                  <th className="pb-2.5 pr-4">Affected</th>
                  <th className="pb-2.5 pr-4">Status</th>
                  <th className="pb-2.5">Date</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {summary.recent_analyses.map((item) => {
                  const badgeStyle =
                    RISK_META.find((r) => r.key === item.overall_risk_level)?.badge ||
                    "bg-slate-100 text-slate-700";
                  return (
                    <tr key={item.id}>
                      <td className="py-3 pr-4 font-medium text-slate-900 dark:text-white">
                        {item.project_name}
                      </td>
                      <td className="py-3 pr-4">
                        <span className={`inline-flex rounded-full px-2 py-0.5 text-xs font-semibold ${badgeStyle}`}>
                          {item.overall_risk_level}
                        </span>
                      </td>
                      <td className="py-3 pr-4 font-mono text-xs text-slate-600 dark:text-slate-300">
                        {item.affected_components_count}
                      </td>
                      <td className="py-3 pr-4 capitalize text-slate-600 dark:text-slate-300">
                        {item.status}
                      </td>
                      <td className="py-3 text-xs text-slate-500 dark:text-slate-400">
                        {formatDate(item.created_at)}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="mt-4 text-sm text-slate-500 dark:text-slate-400">
            No migration analyses executed yet. Once schema upload and migration proposal analysis are
            enabled in Phases 2–4, every completed analysis will appear here automatically.
          </p>
        )}
      </div>

      <ProjectFormModal
        isOpen={createOpen}
        onClose={() => setCreateOpen(false)}
        onSubmit={handleCreateProject}
        submitting={submitting}
      />
    </div>
  );
}
