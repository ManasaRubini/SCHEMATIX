import { Loader2 } from "lucide-react";

export function LoadingSpinner({ label = "Loading...", fullPage = false }) {
  const content = (
    <div className="flex flex-col items-center justify-center gap-3 py-10 text-slate-500 dark:text-slate-400">
      <Loader2 className="h-7 w-7 animate-spin text-brand-600 dark:text-brand-400" />
      <p className="text-sm font-medium">{label}</p>
    </div>
  );
  if (fullPage) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 dark:bg-slate-950">
        {content}
      </div>
    );
  }
  return content;
}
