import { useContext } from "react";
import { AlertCircle, CheckCircle2, Info, AlertTriangle, X } from "lucide-react";
import { ToastContext } from "../context/ToastContext";

const VARIANT_STYLES = {
  success: {
    icon: CheckCircle2,
    classes: "border-emerald-200 bg-white text-emerald-700 dark:border-emerald-800/60 dark:bg-slate-900 dark:text-emerald-400",
  },
  error: {
    icon: AlertCircle,
    classes: "border-red-200 bg-white text-red-700 dark:border-red-800/60 dark:bg-slate-900 dark:text-red-400",
  },
  warning: {
    icon: AlertTriangle,
    classes: "border-amber-200 bg-white text-amber-700 dark:border-amber-800/60 dark:bg-slate-900 dark:text-amber-400",
  },
  info: {
    icon: Info,
    classes: "border-slate-200 bg-white text-brand-600 dark:border-slate-700 dark:bg-slate-900 dark:text-brand-400",
  },
};

export function ToastContainer() {
  const ctx = useContext(ToastContext);
  if (!ctx || ctx.toasts.length === 0) return null;

  return (
    <div
      aria-live="polite"
      className="fixed bottom-4 right-4 z-50 flex w-full max-w-sm flex-col gap-2.5 px-4 sm:px-0"
    >
      {ctx.toasts.map((item) => {
        const variant = VARIANT_STYLES[item.type] || VARIANT_STYLES.info;
        const Icon = variant.icon;
        return (
          <div
            key={item.id}
            role="status"
            className={`flex items-start gap-3 rounded-xl border p-3.5 shadow-lg ${variant.classes}`}
          >
            <Icon className="mt-0.5 h-5 w-5 shrink-0" />
            <div className="min-w-0 flex-1">
              <p className="text-sm font-semibold text-slate-900 dark:text-slate-100">{item.title}</p>
              <p className="mt-0.5 text-sm text-slate-600 dark:text-slate-300">{item.message}</p>
            </div>
            <button
              type="button"
              onClick={() => ctx.removeToast(item.id)}
              className="rounded-md p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600 dark:hover:bg-slate-800 dark:hover:text-slate-200"
              aria-label="Dismiss notification"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        );
      })}
    </div>
  );
}
