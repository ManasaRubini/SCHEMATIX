import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  FileCode2,
  Upload,
  Search,
  AlertTriangle,
  CheckCircle2,
  FileText,
  Filter,
} from "lucide-react";
import { projectService } from "../services/projectService";
import { analysisService } from "../services/analysisService";
import { useToast } from "../hooks/useAppContexts";
import { LoadingSpinner } from "../components/LoadingSpinner";
import { extractErrorMessage } from "../utils/helpers";

export function SourceAnalyzerPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const toast = useToast();
  const fileInputRef = useRef(null);

  const [projects, setProjects] = useState([]);
  const [selectedProjectId, setSelectedProjectId] = useState(searchParams.get("project") || "");
  const [analysisData, setAnalysisData] = useState(null);
  const [selectedFileId, setSelectedFileId] = useState(null);
  const [fileContentData, setFileContentData] = useState(null);

  const [loadingProjects, setLoadingProjects] = useState(true);
  const [loadingSource, setLoadingSource] = useState(false);
  const [loadingFile, setLoadingFile] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [dragActive, setDragActive] = useState(false);

  const [refFilter, setRefFilter] = useState("");
  const [codeSearch, setCodeSearch] = useState("");

  useEffect(() => {
    let active = true;
    projectService
      .list()
      .then((res) => {
        if (!active) return;
        const items = res.items || [];
        setProjects(items);
        if (!selectedProjectId && items.length > 0) {
          setSelectedProjectId(items[0].id);
        }
      })
      .catch((err) => toast.error(extractErrorMessage(err, "Failed to load projects.")))
      .finally(() => {
        if (active) setLoadingProjects(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const loadSource = useCallback(
    async (projectId) => {
      if (!projectId) return;
      setLoadingSource(true);
      try {
        const data = await analysisService.getSource(projectId);
        setAnalysisData(data);
        if (data.files?.length > 0) {
          setSelectedFileId(data.files[0].id);
        } else {
          setSelectedFileId(null);
          setFileContentData(null);
        }
      } catch (err) {
        toast.error(extractErrorMessage(err, "Failed to load source analysis."));
      } finally {
        setLoadingSource(false);
      }
    },
    [toast]
  );

  useEffect(() => {
    if (selectedProjectId) {
      setSearchParams({ project: selectedProjectId }, { replace: true });
      loadSource(selectedProjectId);
    }
  }, [selectedProjectId, loadSource, setSearchParams]);

  useEffect(() => {
    if (!selectedProjectId || !selectedFileId) return;
    let active = true;
    setLoadingFile(true);
    analysisService
      .getFileContent(selectedProjectId, selectedFileId)
      .then((data) => {
        if (active) setFileContentData(data);
      })
      .catch((err) => {
        if (active) toast.error(extractErrorMessage(err, "Failed to load source file content."));
      })
      .finally(() => {
        if (active) setLoadingFile(false);
      });
    return () => {
      active = false;
    };
  }, [selectedProjectId, selectedFileId, toast]);

  async function handleFileUpload(file) {
    if (!file || !selectedProjectId) return;
    setUploading(true);
    try {
      const res = await analysisService.uploadSource(selectedProjectId, file);
      toast.success(
        `Analyzed ${res.uploaded_files.length} file(s): ${res.extracted_components_count} components, ${res.extracted_queries_count} SQL queries.`,
        "Source Analyzed"
      );
      if (res.skipped_files?.length > 0) {
        toast.info(`Skipped ${res.skipped_files.length} unsupported item(s) inside archive.`);
      }
      await loadSource(selectedProjectId);
    } catch (err) {
      toast.error(extractErrorMessage(err, "Source upload failed."));
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  }

  function handleDrop(e) {
    e.preventDefault();
    setDragActive(false);
    const file = e.dataTransfer?.files?.[0];
    if (file) handleFileUpload(file);
  }

  if (loadingProjects) {
    return <LoadingSpinner label="Loading workspace projects..." />;
  }

  if (projects.length === 0) {
    return (
      <div className="surface-card p-10 text-center">
        <FileCode2 className="mx-auto h-10 w-10 text-slate-400" />
        <h2 className="mt-4 text-lg font-semibold text-slate-900 dark:text-white">
          Create a project first
        </h2>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Upload Python, Java, SQL, or ZIP archives inside a project workspace.
        </p>
        <Link to="/projects" className="btn-primary mt-5">
          Go to My Projects
        </Link>
      </div>
    );
  }

  const files = analysisData?.files || [];
  const allQueries = analysisData?.queries || [];
  const filterNorm = refFilter.trim().toLowerCase();
  const filteredQueries = filterNorm
    ? allQueries.filter(
        (q) =>
          q.query_text.toLowerCase().includes(filterNorm) ||
          (q.function_name || "").toLowerCase().includes(filterNorm) ||
          (q.referenced_tables || []).some((t) => t.toLowerCase().includes(filterNorm)) ||
          (q.referenced_columns || []).some((c) => c.toLowerCase().includes(filterNorm))
      )
    : allQueries;

  // Build quick dependency highlight filter pills from detected columns
  const columnSuggestions = Array.from(
    new Set(allQueries.flatMap((q) => q.referenced_columns || []))
  ).slice(0, 8);

  // Determine highlighted lines in the active file viewer
  const highlightedLines = new Set();
  const dynamicLines = new Set();
  (fileContentData?.queries || []).forEach((q) => {
    const matchesFilter =
      !filterNorm ||
      (q.referenced_tables || []).some((t) => t.toLowerCase().includes(filterNorm)) ||
      (q.referenced_columns || []).some((c) => c.toLowerCase().includes(filterNorm));
    if (q.line_number && matchesFilter) {
      highlightedLines.add(q.line_number);
      if (q.is_dynamic) dynamicLines.add(q.line_number);
    }
  });

  const codeLines = (fileContentData?.content || "").split(/\r?\n/);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Source Code Analyzer
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Static AST &amp; Tree-sitter analysis for <code className="font-mono text-xs">.py</code>,{" "}
            <code className="font-mono text-xs">.java</code>, <code className="font-mono text-xs">.sql</code>, and{" "}
            <code className="font-mono text-xs">.zip</code> — zero code execution.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <select
            value={selectedProjectId}
            onChange={(e) => setSelectedProjectId(e.target.value)}
            className="input-field w-56"
            aria-label="Select project"
          >
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            disabled={uploading}
            className="btn-primary"
          >
            <Upload className="h-4 w-4" />
            {uploading ? "Analyzing..." : "Upload Source / ZIP"}
          </button>
          <input
            ref={fileInputRef}
            type="file"
            accept=".py,.java,.sql,.zip"
            className="hidden"
            onChange={(e) => handleFileUpload(e.target.files?.[0])}
          />
        </div>
      </div>

      {/* Drop Zone */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={handleDrop}
        className={`rounded-xl border-2 border-dashed p-5 text-center transition-colors ${
          dragActive
            ? "border-violet-400 bg-violet-500/10"
            : "border-slate-300 bg-white/50 dark:border-navy-700 dark:bg-navy-900/40"
        }`}
      >
        <p className="text-sm text-slate-600 dark:text-slate-300">
          Drag and drop <code className="font-mono text-xs text-cyan-500">.py</code>,{" "}
          <code className="font-mono text-xs text-cyan-500">.java</code>,{" "}
          <code className="font-mono text-xs text-cyan-500">.sql</code>, or safe{" "}
          <code className="font-mono text-xs text-cyan-500">.zip</code> archives to extract functions, SQL queries, and table/column references.
        </p>
      </div>

      {loadingSource ? (
        <LoadingSpinner label="Loading extracted source analysis..." />
      ) : files.length === 0 ? (
        <div className="surface-card p-10 text-center">
          <FileCode2 className="mx-auto h-10 w-10 text-slate-400" />
          <h2 className="mt-3 text-base font-semibold text-slate-900 dark:text-white">
            No source files uploaded yet
          </h2>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Try uploading <code className="font-mono text-xs">sample_projects/python_sample/student_service.py</code> or{" "}
            <code className="font-mono text-xs">sample_projects/java_sample/EnrollmentRepository.java</code>.
          </p>
        </div>
      ) : (
        <>
          {/* Summary Stats */}
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            <div className="surface-card p-4">
              <div className="text-xs text-slate-500 dark:text-slate-400">Source Files</div>
              <div className="mt-1 font-mono text-2xl font-bold text-slate-900 dark:text-white">
                {files.length}
              </div>
            </div>
            <div className="surface-card p-4">
              <div className="text-xs text-slate-500 dark:text-slate-400">Classes &amp; Functions</div>
              <div className="mt-1 font-mono text-2xl font-bold text-brand-600 dark:text-brand-400">
                {analysisData?.components?.length || 0}
              </div>
            </div>
            <div className="surface-card p-4">
              <div className="text-xs text-slate-500 dark:text-slate-400">SQL Queries Detected</div>
              <div className="mt-1 font-mono text-2xl font-bold text-cyan-600 dark:text-cyan-400">
                {allQueries.length}
              </div>
            </div>
            <div className="surface-card p-4">
              <div className="text-xs text-slate-500 dark:text-slate-400">Needs Manual Review</div>
              <div className="mt-1 font-mono text-2xl font-bold text-amber-600 dark:text-amber-400">
                {allQueries.filter((q) => q.is_dynamic).length}
              </div>
            </div>
          </div>

          {/* VS Code-inspired Explorer + Viewer */}
          <div className="surface-card overflow-hidden">
            <div className="grid grid-cols-1 lg:grid-cols-12">
              <div className="border-b border-slate-200 bg-slate-50 p-3 dark:border-navy-800 dark:bg-navy-950/60 lg:col-span-3 lg:border-b-0 lg:border-r">
                <div className="mb-2 px-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                  File Explorer
                </div>
                <div className="space-y-1">
                  {files.map((f) => (
                    <button
                      key={f.id}
                      type="button"
                      onClick={() => setSelectedFileId(f.id)}
                      className={`flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left font-mono text-xs transition-colors ${
                        selectedFileId === f.id
                          ? "bg-brand-500/15 font-semibold text-brand-700 dark:text-cyan-300"
                          : "text-slate-600 hover:bg-slate-200/50 dark:text-slate-300 dark:hover:bg-navy-800"
                      }`}
                    >
                      <FileText className="h-3.5 w-3.5 shrink-0" />
                      <span className="truncate">{f.relative_path}</span>
                    </button>
                  ))}
                </div>
              </div>

              <div className="lg:col-span-9">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 bg-slate-50 px-4 py-2 dark:border-navy-800 dark:bg-navy-950/60">
                  <span className="font-mono text-xs font-semibold text-slate-700 dark:text-slate-200">
                    {fileContentData?.file?.relative_path || "Select a file"}
                  </span>
                  <div className="relative w-56">
                    <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
                    <input
                      type="text"
                      value={codeSearch}
                      onChange={(e) => setCodeSearch(e.target.value)}
                      placeholder="Find in file..."
                      className="w-full rounded-md border border-slate-200 bg-white py-1 pl-8 pr-2 text-xs text-slate-900 focus:border-brand-500 focus:outline-none dark:border-navy-700 dark:bg-navy-900 dark:text-slate-100"
                    />
                  </div>
                </div>

                {loadingFile ? (
                  <LoadingSpinner label="Loading file content..." />
                ) : (
                  <div className="max-h-96 overflow-auto bg-white font-mono text-xs dark:bg-[#070d1d]">
                    {codeLines.map((line, idx) => {
                      const lineNum = idx + 1;
                      const isSql = highlightedLines.has(lineNum);
                      const isDyn = dynamicLines.has(lineNum);
                      const matchesSearch =
                        codeSearch.trim() &&
                        line.toLowerCase().includes(codeSearch.trim().toLowerCase());
                      return (
                        <div
                          key={lineNum}
                          className={`flex px-3 py-0.5 ${
                            isDyn
                              ? "bg-amber-500/15 border-l-2 border-amber-500"
                              : isSql
                              ? "bg-brand-500/15 border-l-2 border-cyan-400"
                              : matchesSearch
                              ? "bg-violet-500/15"
                              : "border-l-2 border-transparent"
                          }`}
                        >
                          <span className="w-10 shrink-0 select-none pr-3 text-right text-slate-400 dark:text-slate-600">
                            {lineNum}
                          </span>
                          <pre className="whitespace-pre text-slate-800 dark:text-slate-200">
                            {line || " "}
                          </pre>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Extracted Queries + Dependency Highlighting */}
          <div className="surface-card p-6 space-y-4">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex items-center gap-2">
                <Filter className="h-4 w-4 text-cyan-500" />
                <h2 className="text-base font-semibold text-slate-900 dark:text-white">
                  Detected SQL Queries &amp; Dependency Highlighting
                </h2>
              </div>
              <input
                type="text"
                value={refFilter}
                onChange={(e) => setRefFilter(e.target.value)}
                placeholder="Filter by table, column (e.g. students.student_name), or function..."
                className="input-field w-full sm:w-80 text-xs"
              />
            </div>

            {columnSuggestions.length > 0 && (
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs text-slate-500 dark:text-slate-400">Quick highlight:</span>
                {columnSuggestions.map((col) => (
                  <button
                    key={col}
                    type="button"
                    onClick={() => setRefFilter(refFilter === col ? "" : col)}
                    className={`rounded-md px-2 py-0.5 font-mono text-[11px] transition-colors ${
                      refFilter === col
                        ? "bg-cyan-500 text-navy-950 font-semibold"
                        : "bg-slate-100 text-slate-600 hover:bg-slate-200 dark:bg-navy-800 dark:text-cyan-300 dark:hover:bg-navy-700"
                    }`}
                  >
                    {col}
                  </button>
                ))}
              </div>
            )}

            <div className="space-y-3">
              {filteredQueries.map((q) => (
                <div
                  key={q.id}
                  className={`rounded-lg border p-4 ${
                    q.is_dynamic
                      ? "border-amber-500/40 bg-amber-500/5"
                      : "border-slate-200 bg-slate-50 dark:border-navy-700 dark:bg-navy-950/60"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded bg-brand-500/15 px-2 py-0.5 font-mono font-semibold text-brand-700 dark:text-brand-300">
                        {q.operation_type || "SQL"}
                      </span>
                      <span className="font-mono text-slate-700 dark:text-slate-200">
                        {q.file_path}:{q.line_number || "?"}
                      </span>
                      {q.function_name && (
                        <span className="font-mono text-cyan-700 dark:text-cyan-300">
                          → {q.function_name}
                        </span>
                      )}
                    </div>
                    {q.is_dynamic ? (
                      <span className="inline-flex items-center gap-1 rounded-full bg-amber-500/15 px-2.5 py-0.5 font-semibold text-amber-700 dark:text-amber-300">
                        <AlertTriangle className="h-3 w-3" />
                        Needs Manual Review
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-0.5 font-semibold text-emerald-700 dark:text-emerald-300">
                        <CheckCircle2 className="h-3 w-3" />
                        Confirmed
                      </span>
                    )}
                  </div>

                  <pre className="mt-2 overflow-x-auto font-mono text-xs text-slate-800 dark:text-slate-200">
                    {q.query_text}
                  </pre>

                  <div className="mt-2 flex flex-wrap gap-2 text-[11px]">
                    {(q.referenced_tables || []).map((t) => (
                      <span
                        key={t}
                        className="rounded bg-violet-500/10 px-2 py-0.5 font-mono text-violet-700 dark:text-violet-300"
                      >
                        table: {t}
                      </span>
                    ))}
                    {(q.referenced_columns || []).map((c) => (
                      <span
                        key={c}
                        className="rounded bg-cyan-500/10 px-2 py-0.5 font-mono text-cyan-700 dark:text-cyan-300"
                      >
                        col: {c}
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
