import { Link } from "react-router-dom";
import { ArrowRight, Clock } from "lucide-react";

export function PhasePlaceholderPage({ title, phase, description, plannedFeatures = [] }) {
  return (
    <div className="space-y-6">
      <div>
        <div className="inline-flex items-center gap-1.5 rounded-full border border-brand-200 bg-brand-50 px-2.5 py-0.5 text-xs font-medium text-brand-700 dark:border-brand-800/60 dark:bg-brand-950/60 dark:text-brand-300">
          <Clock className="h-3 w-3" />
          Planned for Phase {phase}
        </div>
        <h1 className="mt-3 text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          {title}
        </h1>
        <p className="mt-1 max-w-2xl text-sm text-slate-500 dark:text-slate-400">{description}</p>
      </div>

      <div className="surface-card p-6 sm:p-8">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
          No mock data displayed — real implementation scheduled
        </h2>
        {plannedFeatures.length > 0 && (
          <ul className="mt-4 space-y-2.5 text-sm text-slate-700 dark:text-slate-300">
            {plannedFeatures.map((item) => (
              <li key={item} className="flex items-start gap-2.5">
                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-brand-500" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        )}
        <div className="mt-6 flex flex-wrap gap-3">
          <Link to="/projects" className="btn-primary">
            Manage Projects <ArrowRight className="h-4 w-4" />
          </Link>
          <Link to="/dashboard" className="btn-secondary">
            Return to Dashboard
          </Link>
        </div>
      </div>
    </div>
  );
}
