import { ShieldCheck } from "lucide-react";

export function BrandLogo({ compact = false }) {
  return (
    <div className="flex items-center gap-2.5">
      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-brand-500 via-violet-500 to-cyan-400 text-white shadow-glow">
        <ShieldCheck className="h-5 w-5" />
      </div>
      {!compact && (
        <div className="leading-tight">
          <div className="text-sm font-extrabold tracking-tight text-slate-900 dark:text-white">
            Schema<span className="bg-gradient-to-r from-brand-500 to-cyan-400 bg-clip-text text-transparent">Tix</span>
          </div>
          <div className="text-[10px] font-medium tracking-wide text-slate-500 dark:text-slate-400">
            Predict. Protect. Migrate.
          </div>
        </div>
      )}
    </div>
  );
}
