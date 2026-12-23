import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  Database,
  Upload,
  KeyRound,
  Link2,
  Search,
  ChevronDown,
  ChevronRight,
  AlertTriangle,
  Code2,
  Table2,
  Sparkles,
} from "lucide-react";
import { projectService } from "../services/projectService";
import { analysisService } from "../services/analysisService";
import { useToast } from "../hooks/useAppContexts";
import { LoadingSpinner } from "../components/LoadingSpinner";
import { extractErrorMessage } from "../utils/helpers";

export function SchemaExplorerPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const toast = useToast();
  const fileInputRef = useRef(null);

  const [projects, setProjects] = useState([]);
  const [selectedProjectId, setSelectedProjectId] = useState(searchParams.get("project") || "");
  const [schemaData, setSchemaData] = useState(null);
  const [loadingProjects, setLoadingProjects] = useState(true);
  const [loadingSchema, setLoadingSchema] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [dragActive, setDragActive] = useState(false);

  const [tableSearch, setTableSearch] = useState("");
  const [expandedTables, setExpandedTables] = useState({});
  const [selectedTableName, setSelectedTableName] = useState(null);
  const [showRawSql, setShowRawSql] = useState(false);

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

  const loadSchema = useCallback(
    async (projectId, versionId = null) => {
      if (!projectId) {
        setSchemaData(null);
        return;
      }
      setLoadingSchema(true);
      try {
        const data = await analysisService.getSchema(projectId, versionId);
        setSchemaData(data);
        const expanded = {};
        (data.tables || []).forEach((t) => {
          expanded[t.table_name] = true;
        });
        setExpandedTables(expanded);
        setSelectedTableName(data.tables?.[0]?.table_name || null);
      } catch (err) {
        toast.error(extractErrorMessage(err, "Failed to load schema."));
      } finally {
        setLoadingSchema(false);
      }
    },
    [toast]
  );

  useEffect(() => {
    if (selectedProjectId) {
      setSearchParams({ project: selectedProjectId }, { replace: true });
      loadSchema(selectedProjectId);
    }
  }, [selectedProjectId, loadSchema, setSearchParams]);

  async function handleFileUpload(file) {
    if (!file || !selectedProjectId) return;
    if (!file.name.toLowerCase().endsWith(".sql")) {
      toast.error("Only PostgreSQL .sql schema files are supported.");
      return;
    }
    setUploading(true);
    try {
      const res = await analysisService.uploadSchema(selectedProjectId, file);
      setSchemaData(res.schema_data);
      const expanded = {};
      (res.schema_data.tables || []).forEach((t) => {
        expanded[t.table_name] = true;
      });
      setExpandedTables(expanded);
      setSelectedTableName(res.schema_data.tables?.[0]?.table_name || null);
      toast.success(
        `Parsed ${res.schema_data.tables.length} tables (Schema v${res.schema_data.version_number}).`,
        "Schema Uploaded"
      );
      if (res.warnings?.length > 0) {
        toast.warning(`${res.warnings.length} parsing warning(s) noted.`, "SQLGlot Warnings");
      }
    } catch (err) {
      toast.error(extractErrorMessage(err, "Schema upload failed."));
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
        <Database className="mx-auto h-10 w-10 text-slate-400" />
        <h2 className="mt-4 text-lg font-semibold text-slate-900 dark:text-white">
          Create a project first
        </h2>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Schema Explorer organizes PostgreSQL .sql schema versions per project.
        </p>
        <Link to="/projects" className="btn-primary mt-5">
          Go to My Projects
        </Link>
      </div>
    );
  }

  const tables = schemaData?.tables || [];
  const relationships = schemaData?.relationships || [];
  const filteredTables = tables.filter((t) =>
    t.table_name.toLowerCase().includes(tableSearch.trim().toLowerCase())
  );
  const selectedTable = tables.find((t) => t.table_name === selectedTableName) || null;
  const relatedToSelected = new Set(
    selectedTableName
      ? relationships
          .filter((r) => r.source_table === selectedTableName || r.target_table === selectedTableName)
          .flatMap((r) => [r.source_table, r.target_table])
      : []
  );

  return (
    <div className="space-y-6">
      {/* Header & Project Selector */}
      <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Database Schema Explorer
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Upload PostgreSQL <code className="font-mono text-xs">.sql</code> files parsed safely by SQLGlot — never executed.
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

          {schemaData?.versions?.length > 1 && (
            <select
              value={schemaData.schema_version_id || ""}
              onChange={(e) => loadSchema(selectedProjectId, e.target.value)}
              className="input-field w-32"
              aria-label="Select schema version"
            >
              {schemaData.versions.map((v) => (
                <option key={v.id} value={v.id}>
                  v{v.version_number} ({v.table_count}t)
                </option>
              ))}
            </select>
          )}

          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            disabled={uploading}
            className="btn-primary"
          >
            <Upload className="h-4 w-4" />
            {uploading ? "Parsing..." : "Upload .sql Schema"}
          </button>
          <input
            ref={fileInputRef}
            type="file"
            accept=".sql"
            className="hidden"
            onChange={(e) => handleFileUpload(e.target.files?.[0])}
          />
        </div>
      </div>

      {/* Drag & Drop Zone */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={handleDrop}
        className={`rounded-xl border-2 border-dashed p-5 text-center transition-colors ${
          dragActive
            ? "border-cyan-400 bg-cyan-500/10"
            : "border-slate-300 bg-white/50 dark:border-navy-700 dark:bg-navy-900/40"
        }`}
      >
        <p className="text-sm text-slate-600 dark:text-slate-300">
          Drag and drop a PostgreSQL <code className="font-mono text-xs text-brand-500 dark:text-cyan-400">.sql</code> file here, or click{" "}
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="font-semibold text-brand-600 underline hover:text-brand-500 dark:text-cyan-400"
          >
            browse
          </button>{" "}
          to extract tables, columns, keys, constraints, and indexes.
        </p>
      </div>

      {loadingSchema ? (
        <LoadingSpinner label="Loading parsed schema..." />
      ) : tables.length === 0 ? (
        <div className="surface-card p-10 text-center">
          <Table2 className="mx-auto h-10 w-10 text-slate-400" />
          <h2 className="mt-3 text-base font-semibold text-slate-900 dark:text-white">
            No schema uploaded for this project yet
          </h2>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Upload a PostgreSQL <code className="font-mono text-xs">.sql</code> DDL file (for example,{" "}
            <code className="font-mono text-xs">sample_projects/sql_schemas/university_portal.sql</code>) to inspect it interactively.
          </p>
        </div>
      ) : (
        <>
          {/* Warnings Banner */}
          {schemaData?.warnings?.length > 0 && (
            <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-4">
              <div className="flex items-center gap-2 text-sm font-semibold text-amber-700 dark:text-amber-300">
                <AlertTriangle className="h-4 w-4" />
                {schemaData.warnings.length} Parser Notice(s)
              </div>
              <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-amber-800 dark:text-amber-200">
                {schemaData.warnings.slice(0, 6).map((w, idx) => (
                  <li key={idx}>{w}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Toolbar */}
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="relative w-full max-w-sm">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={tableSearch}
                onChange={(e) => setTableSearch(e.target.value)}
                placeholder="Search tables..."
                className="input-field pl-9"
              />
            </div>
            <div className="flex flex-wrap items-center gap-3 text-xs text-slate-500 dark:text-slate-400">
              <span>
                <strong className="text-slate-900 dark:text-white">{tables.length}</strong> tables
              </span>
              <span>•</span>
              <span>
                <strong className="text-slate-900 dark:text-white">{relationships.length}</strong> FK relationships
              </span>
              <button
                type="button"
                onClick={() => setShowRawSql((prev) => !prev)}
                className="btn-secondary px-3 py-1.5 text-xs"
              >
                <Code2 className="h-3.5 w-3.5" />
                {showRawSql ? "Hide Full SQL" : "View Full SQL"}
              </button>
            </div>
          </div>

          {showRawSql && schemaData?.raw_sql && (
            <div className="surface-card overflow-hidden">
              <div className="border-b border-slate-200 bg-slate-50 px-4 py-2 text-xs font-semibold text-slate-600 dark:border-navy-800 dark:bg-navy-950/70 dark:text-slate-300">
                Original Schema SQL (v{schemaData.version_number})
              </div>
              <pre className="max-h-72 overflow-auto p-4 font-mono text-xs leading-relaxed text-slate-800 dark:text-cyan-100">
                {schemaData.raw_sql}
              </pre>
            </div>
          )}

          {/* Main Grid: Table Cards + Details Panel */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:col-span-8">
              {filteredTables.map((tbl) => {
                const isSelected = tbl.table_name === selectedTableName;
                const isRelated = !isSelected && relatedToSelected.has(tbl.table_name);
                const isExpanded = expandedTables[tbl.table_name] ?? true;

                return (
                  <div
                    key={tbl.id}
                    onClick={() => setSelectedTableName(tbl.table_name)}
                    className={`surface-card cursor-pointer overflow-hidden transition-all ${
                      isSelected
                        ? "ring-2 ring-brand-500 shadow-glow"
                        : isRelated
                        ? "ring-1 ring-cyan-400/70"
                        : "hover:border-brand-500/40"
                    }`}
                  >
                    <div className="flex items-center justify-between border-b border-slate-200 bg-slate-50 px-4 py-3 dark:border-navy-800 dark:bg-navy-950/60">
                      <div className="flex items-center gap-2 min-w-0">
                        <Table2 className="h-4 w-4 shrink-0 text-brand-500 dark:text-cyan-400" />
                        <span className="truncate font-mono text-sm font-bold text-slate-900 dark:text-white">
                          {tbl.table_name}
                        </span>
                        {isRelated && (
                          <span className="rounded bg-cyan-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-cyan-600 dark:text-cyan-300">
                            FK Link
                          </span>
                        )}
                      </div>
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          setExpandedTables((prev) => ({
                            ...prev,
                            [tbl.table_name]: !isExpanded,
                          }));
                        }}
                        className="rounded p-1 text-slate-400 hover:bg-slate-200/60 dark:hover:bg-navy-800"
                        aria-label="Toggle columns"
                      >
                        {isExpanded ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
                      </button>
                    </div>

                    {isExpanded && (
                      <div className="divide-y divide-slate-100 dark:divide-navy-800/80">
                        {tbl.columns.map((col) => (
                          <div key={col.id} className="flex items-center justify-between gap-2 px-4 py-2 text-xs">
                            <div className="flex min-w-0 items-center gap-1.5">
                              {col.is_primary_key && (
                                <KeyRound className="h-3.5 w-3.5 shrink-0 text-amber-500" title="Primary Key" />
                              )}
                              {col.foreign_key_ref && (
                                <Link2 className="h-3.5 w-3.5 shrink-0 text-cyan-500" title={`FK → ${col.foreign_key_ref}`} />
                              )}
                              <span className="truncate font-mono font-medium text-slate-800 dark:text-slate-100">
                                {col.column_name}
                              </span>
                              {!col.is_nullable && (
                                <span className="text-[10px] font-semibold text-red-500" title="NOT NULL">
                                  *
                                </span>
                              )}
                              {col.is_unique && (
                                <span className="rounded bg-violet-500/10 px-1 text-[9px] font-semibold text-violet-600 dark:text-violet-300">
                                  UQ
                                </span>
                              )}
                            </div>
                            <span className="shrink-0 font-mono text-[11px] text-slate-500 dark:text-slate-400">
                              {col.data_type}
                            </span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>

            {/* Side Inspector Panel */}
            <div className="space-y-4 lg:col-span-4">
              {selectedTable && (
                <div className="surface-card p-5 space-y-4">
                  <div>
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-cyan-600 dark:text-cyan-400">
                      Selected Table
                    </div>
                    <h3 className="mt-0.5 font-mono text-lg font-bold text-slate-900 dark:text-white">
                      {selectedTable.schema_name}.{selectedTable.table_name}
                    </h3>
                  </div>

                  {/* Foreign Keys */}
                  <div>
                    <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
                      Foreign Key Relationships
                    </h4>
                    {relationships.filter(
                      (r) =>
                        r.source_table === selectedTable.table_name ||
                        r.target_table === selectedTable.table_name
                    ).length > 0 ? (
                      <ul className="mt-2 space-y-1.5 text-xs">
                        {relationships
                          .filter(
                            (r) =>
                              r.source_table === selectedTable.table_name ||
                              r.target_table === selectedTable.table_name
                          )
                          .map((r, i) => (
                            <li
                              key={i}
                              className="rounded-lg bg-slate-50 px-2.5 py-1.5 font-mono text-slate-700 dark:bg-navy-950/70 dark:text-cyan-200"
                            >
                              {r.source_table}.{r.source_column} → {r.target_table}.{r.target_column}
                            </li>
                          ))}
                      </ul>
                    ) : (
                      <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">No FK links.</p>
                    )}
                  </div>

                  {/* Indexes */}
                  <div>
                    <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
                      Indexes ({selectedTable.indexes?.length || 0})
                    </h4>
                    {selectedTable.indexes?.length > 0 ? (
                      <ul className="mt-2 space-y-1.5 text-xs">
                        {selectedTable.indexes.map((idx, i) => (
                          <li
                            key={i}
                            className="rounded-lg bg-slate-50 px-2.5 py-1.5 font-mono text-slate-700 dark:bg-navy-950/70 dark:text-slate-200"
                          >
                            {idx.index_name} ({(idx.columns || []).join(", ")})
                            {idx.is_unique ? " [UNIQUE]" : ""}
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">No explicit indexes.</p>
                    )}
                  </div>

                  {/* Raw Table DDL */}
                  {selectedTable.raw_sql && (
                    <div>
                      <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
                        Original CREATE TABLE SQL
                      </h4>
                      <pre className="mt-2 max-h-56 overflow-auto rounded-lg border border-slate-200 bg-slate-50 p-3 font-mono text-[11px] text-slate-800 dark:border-navy-700 dark:bg-navy-950 dark:text-blue-100">
                        {selectedTable.raw_sql}
                      </pre>
                    </div>
                  )}

                  <Link
                    to={`/source-analyzer?project=${selectedProjectId}`}
                    className="btn-secondary w-full text-xs"
                  >
                    <Sparkles className="h-3.5 w-3.5 text-cyan-400" />
                    Inspect Source Code References
                  </Link>
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
