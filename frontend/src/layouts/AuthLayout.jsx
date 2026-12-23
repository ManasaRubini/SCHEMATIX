import { Moon, Sun, ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";
import { BrandLogo } from "../components/BrandLogo";
import { useTheme } from "../hooks/useAppContexts";

export function AuthLayout({ title, subtitle, children, footer }) {
  const { isDark, toggleTheme } = useTheme();

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-navy-950 lg:grid lg:grid-cols-12">
      {/* Left Brand Panel */}
      <div className="hidden bg-navy-900 px-10 py-12 text-white lg:col-span-5 lg:flex lg:flex-col lg:justify-between border-r border-navy-800 relative overflow-hidden">
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_top_left,rgba(59,130,246,0.22),transparent_55%),radial-gradient(ellipse_at_bottom_right,rgba(139,92,246,0.18),transparent_55%)]" />
        <Link to="/" className="relative flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-brand-500 via-violet-500 to-cyan-400 text-white shadow-glow">
            <ShieldCheck className="h-6 w-6" />
          </div>
          <div>
            <div className="text-base font-extrabold tracking-tight">
              Schema<span className="text-cyan-400">Tix</span>
            </div>
            <div className="text-xs text-slate-400">Predict the Impact. Protect the Code.</div>
          </div>
        </Link>

        <div className="relative space-y-6">
          <h1 className="text-3xl font-bold leading-tight tracking-tight">
            Catch breaking database migrations before they hit production.
          </h1>
          <p className="text-sm leading-relaxed text-slate-300">
            Combine deterministic SQLGlot, Python AST, and Tree-sitter parsing with interactive
            dependency graphs, rule-based risk assessment, and RAG-grounded AI recommendations.
          </p>
          <div className="grid grid-cols-2 gap-4 pt-2 text-xs text-slate-300">
            <div className="rounded-lg border border-navy-700 bg-navy-850/70 p-3.5">
              <div className="font-semibold text-cyan-300">Deterministic First</div>
              <div className="mt-1 text-slate-400">Evidence-backed SQL &amp; AST analysis without guessing.</div>
            </div>
            <div className="rounded-lg border border-navy-700 bg-navy-850/70 p-3.5">
              <div className="font-semibold text-violet-300">Safe By Design</div>
              <div className="mt-1 text-slate-400">Never touches production DBs or runs uploaded code.</div>
            </div>
          </div>
        </div>

        <div className="relative text-xs text-slate-500">
          SchemaTix • Intelligent Migration Impact Analyzer
        </div>
      </div>

      {/* Right Form Panel */}
      <div className="flex min-h-screen flex-col lg:col-span-7">
        <div className="flex items-center justify-between px-6 py-5 sm:px-10">
          <Link to="/" className="lg:hidden">
            <BrandLogo />
          </Link>
          <div className="ml-auto flex items-center gap-2">
            <Link to="/" className="text-xs font-medium text-slate-500 hover:text-brand-500 dark:text-slate-400 dark:hover:text-cyan-400 mr-2">
              ← Home
            </Link>
            <button
              type="button"
              onClick={toggleTheme}
              className="rounded-lg border border-slate-200 bg-white p-2 text-slate-600 hover:bg-slate-50 dark:border-navy-800 dark:bg-navy-900 dark:text-slate-300 dark:hover:bg-navy-800"
              aria-label="Toggle color theme"
            >
              {isDark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
          </div>
        </div>

        <div className="flex flex-1 items-center justify-center px-6 pb-12 sm:px-10">
          <div className="w-full max-w-md">
            <div className="mb-8">
              <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
                {title}
              </h2>
              {subtitle && (
                <p className="mt-1.5 text-sm text-slate-500 dark:text-slate-400">{subtitle}</p>
              )}
            </div>

            <div className="surface-card p-6 sm:p-8">{children}</div>

            {footer && <div className="mt-6 text-center text-sm text-slate-600 dark:text-slate-400">{footer}</div>}
          </div>
        </div>
      </div>
    </div>
  );
}
