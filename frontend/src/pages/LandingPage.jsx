import { useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  Database,
  GitBranch,
  AlertTriangle,
  Sparkles,
  FlaskConical,
  FileCode2,
  ShieldCheck,
  CheckCircle2,
  ChevronDown,
  Moon,
  Sun,
  Play,
  Layers,
} from "lucide-react";
import { BrandLogo } from "../components/BrandLogo";
import { useAuth, useTheme } from "../hooks/useAppContexts";

const DEMO_SCENARIOS = [
  {
    id: "rename_column",
    label: "Rename Column",
    change: "students.student_name → students.full_name",
    risk: "HIGH",
    riskClasses: "border-orange-500/40 bg-orange-500/10 text-orange-400",
    summary: "2 confirmed SQL queries and 2 repository methods depend directly on students.student_name.",
    affected: [
      {
        file: "student_service.py:10",
        fn: "StudentRepository.get_student_profile",
        sql: "SELECT s.student_id, s.student_name, s.email FROM students s ...",
        confidence: "Confirmed",
      },
      {
        file: "EnrollmentRepository.java:16",
        fn: "EnrollmentRepository.findEnrollmentsByStudent",
        sql: "SELECT e.enrollment_id, s.student_name, c.course_code FROM enrollments e ...",
        confidence: "Confirmed",
      },
      {
        file: "student_service.py:25",
        fn: "StudentRepository.search_students_dynamic",
        sql: "SELECT student_id, student_name FROM students WHERE {filter_col} = ...",
        confidence: "Needs Manual Review",
      },
    ],
    recommendation:
      "Add full_name as a nullable column, backfill data, dual-write during deployment, update SQL queries, and drop student_name only after verifying zero active reads.",
  },
  {
    id: "delete_table",
    label: "Delete Table",
    change: "DROP TABLE attendance",
    risk: "CRITICAL",
    riskClasses: "border-red-500/40 bg-red-500/10 text-red-400",
    summary: "Destructive schema change affecting foreign key integrity and both Python and Java write paths.",
    affected: [
      {
        file: "student_service.py:20",
        fn: "StudentRepository.delete_attendance_record",
        sql: "DELETE FROM attendance WHERE attendance_id = %s",
        confidence: "Confirmed",
      },
      {
        file: "EnrollmentRepository.java:27",
        fn: "EnrollmentRepository.recordAttendance",
        sql: "INSERT INTO attendance (enrollment_id, attendance_date, status) VALUES (...)",
        confidence: "Confirmed",
      },
    ],
    recommendation:
      "Do not drop attendance immediately. Archive rows to cold storage, remove application write paths behind a feature flag, and verify zero reads for one release cycle.",
  },
  {
    id: "add_column",
    label: "Add Nullable Column",
    change: "ALTER TABLE students ADD COLUMN phone_number VARCHAR(20)",
    risk: "LOW",
    riskClasses: "border-emerald-500/40 bg-emerald-500/10 text-emerald-400",
    summary: "Additive nullable change with zero confirmed breaking dependencies across uploaded queries.",
    affected: [],
    recommendation:
      "Safe to deploy as an expand migration. Ensure explicit column lists are used in INSERT statements and validate optional phone formatting in API tests.",
  },
];

const FEATURES = [
  {
    icon: Database,
    title: "Database Schema Explorer",
    description:
      "Upload PostgreSQL .sql files parsed safely by SQLGlot to inspect tables, columns, PK/FK relationships, constraints, and indexes.",
    color: "text-brand-400 bg-brand-500/10",
  },
  {
    icon: FileCode2,
    title: "Source Code Analyzer",
    description:
      "Analyze Python and Java code via Python AST and Tree-sitter without executing untrusted code. Dynamic SQL is clearly flagged for review.",
    color: "text-cyan-400 bg-cyan-500/10",
  },
  {
    icon: GitBranch,
    title: "Interactive Dependency Graph",
    description:
      "Trace paths from database columns to SQL queries, backend functions, and source files with risk-based highlighting.",
    color: "text-violet-400 bg-violet-500/10",
  },
  {
    icon: AlertTriangle,
    title: "Migration Impact & Risk Rules",
    description:
      "Simulate renames, drops, type changes, and constraint updates with transparent, rule-based Low/Medium/High/Critical classifications.",
    color: "text-amber-400 bg-amber-500/10",
  },
  {
    icon: Sparkles,
    title: "Explainable AI Recommendations",
    description:
      "RAG-grounded explanations and SQL/code fix suggestions anchored strictly in verified analysis evidence.",
    color: "text-brand-400 bg-brand-500/10",
  },
  {
    icon: FlaskConical,
    title: "Isolated Regression Testing",
    description:
      "Review suggested compatibility tests and validate migrations safely inside temporary Docker PostgreSQL environments.",
    color: "text-emerald-400 bg-emerald-500/10",
  },
];

const STEPS = [
  { num: "01", title: "Upload Schema & Code", desc: "Upload PostgreSQL .sql schemas alongside .py, .java, or .zip source bundles." },
  { num: "02", title: "Parse & Map Dependencies", desc: "Deterministic SQLGlot, AST, and Tree-sitter parsers extract tables, columns, and queries." },
  { num: "03", title: "Simulate Migration Changes", desc: "Compare original vs. proposed modifications and trace affected components." },
  { num: "04", title: "Review Risks & Export Report", desc: "Inspect evidence, safer migration paths, regression tests, and PDF/JSON reports." },
];

const FAQS = [
  {
    q: "Does SchemaTix ever modify my production database?",
    a: "No. Uploaded SQL is parsed statically using SQLGlot and never executed against production or the application database. Regression tests run strictly in isolated temporary environments.",
  },
  {
    q: "Does SchemaTix execute uploaded Python or Java code?",
    a: "Never. Source files are analyzed statically using Python AST and Tree-sitter grammars to preserve complete host security.",
  },
  {
    q: "How does SchemaTix handle dynamic SQL queries?",
    a: "Dynamic patterns (such as Python f-strings or concatenated Java strings) are explicitly flagged as Needs Manual Review instead of fabricating unverified dependencies.",
  },
];

export function LandingPage() {
  const { isAuthenticated } = useAuth();
  const { isDark, toggleTheme } = useTheme();
  const [activeScenarioId, setActiveScenarioId] = useState(DEMO_SCENARIOS[0].id);
  const [openFaq, setOpenFaq] = useState(0);

  const scenario = DEMO_SCENARIOS.find((s) => s.id === activeScenarioId) || DEMO_SCENARIOS[0];

  return (
    <div id="home" className="min-h-screen bg-slate-50 text-slate-900 dark:bg-navy-950 dark:text-slate-100">
      {/* Navbar */}
      <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/80 backdrop-blur-md dark:border-navy-800/80 dark:bg-navy-950/80">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <BrandLogo />
          <nav className="hidden items-center gap-7 text-sm font-medium text-slate-600 md:flex dark:text-slate-300">
            <a href="#home" className="hover:text-brand-500 dark:hover:text-cyan-400">Home</a>
            <a href="#features" className="hover:text-brand-500 dark:hover:text-cyan-400">Features</a>
            <a href="#how-it-works" className="hover:text-brand-500 dark:hover:text-cyan-400">How It Works</a>
            <a href="#demo" className="hover:text-brand-500 dark:hover:text-cyan-400">Demo</a>
            <a href="#about" className="hover:text-brand-500 dark:hover:text-cyan-400">About</a>
          </nav>
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={toggleTheme}
              className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-100 dark:border-navy-800 dark:text-slate-300 dark:hover:bg-navy-900"
              aria-label="Toggle color theme"
            >
              {isDark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            {isAuthenticated ? (
              <Link to="/dashboard" className="btn-primary">
                Dashboard <ArrowRight className="h-4 w-4" />
              </Link>
            ) : (
              <>
                <Link to="/login" className="btn-secondary hidden sm:inline-flex">
                  Login
                </Link>
                <Link to="/register" className="btn-primary">
                  Get Started
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="relative overflow-hidden border-b border-slate-200/70 dark:border-navy-800/70">
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_top,rgba(59,130,246,0.18),transparent_60%),radial-gradient(ellipse_at_bottom_right,rgba(139,92,246,0.14),transparent_50%)]" />
        <div className="relative mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8 lg:py-28">
          <div className="mx-auto max-w-3xl text-center">
            <div className="inline-flex items-center gap-2 rounded-full border border-brand-500/30 bg-brand-500/10 px-3.5 py-1 text-xs font-semibold text-brand-600 dark:text-cyan-300">
              <ShieldCheck className="h-3.5 w-3.5" />
              Predict the Impact. Protect the Code.
            </div>
            <h1 className="mt-6 text-4xl font-extrabold tracking-tight text-slate-900 sm:text-5xl lg:text-6xl dark:text-white">
              Database Changes Shouldn&apos;t{" "}
              <span className="bg-gradient-to-r from-brand-500 via-violet-500 to-cyan-400 bg-clip-text text-transparent">
                Break Your Application.
              </span>
            </h1>
            <p className="mt-6 text-base leading-relaxed text-slate-600 sm:text-lg dark:text-slate-300">
              SchemaTix helps developers analyze database schema modifications, identify affected
              application components, visualize dependencies, and receive intelligent migration
              recommendations before making changes.
            </p>
            <div className="mt-9 flex flex-wrap items-center justify-center gap-3.5">
              <Link to={isAuthenticated ? "/dashboard" : "/register"} className="btn-primary px-6 py-3 text-base">
                Get Started <ArrowRight className="h-4 w-4" />
              </Link>
              <a href="#demo" className="btn-secondary px-6 py-3 text-base">
                <Play className="h-4 w-4 text-cyan-500" />
                Explore Demo
              </a>
            </div>
          </div>
        </div>
      </section>

      {/* Interactive Demo Preview */}
      <section id="demo" className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8">
        <div className="mb-8 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <span className="text-xs font-semibold uppercase tracking-widest text-cyan-600 dark:text-cyan-400">
              Interactive Sample Preview
            </span>
            <h2 className="mt-1 text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl dark:text-white">
              Simulate a Migration Before Deploying
            </h2>
            <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
              Sample preview using the University Portal fixture. Sign in to analyze your own PostgreSQL schemas and code.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            {DEMO_SCENARIOS.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => setActiveScenarioId(item.id)}
                className={`rounded-lg px-3.5 py-2 text-xs font-semibold transition-all ${
                  activeScenarioId === item.id
                    ? "bg-brand-600 text-white shadow-glow"
                    : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50 dark:border-navy-700 dark:bg-navy-900 dark:text-slate-300 dark:hover:bg-navy-800"
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>
        </div>

        <div className="surface-card overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-200 bg-slate-50 px-6 py-4 dark:border-navy-800 dark:bg-navy-950/60">
            <div className="flex items-center gap-3">
              <Layers className="h-5 w-5 text-brand-500" />
              <code className="font-mono text-sm font-semibold text-slate-900 dark:text-cyan-300">
                {scenario.change}
              </code>
            </div>
            <span className={`inline-flex rounded-full border px-3 py-0.5 text-xs font-bold ${scenario.riskClasses}`}>
              {scenario.risk} RISK
            </span>
          </div>

          <div className="grid grid-cols-1 gap-6 p-6 lg:grid-cols-12">
            <div className="space-y-4 lg:col-span-7">
              <p className="text-sm text-slate-600 dark:text-slate-300">{scenario.summary}</p>
              {scenario.affected.length > 0 ? (
                <div className="space-y-3">
                  {scenario.affected.map((ref) => (
                    <div
                      key={ref.file + ref.fn}
                      className="rounded-lg border border-slate-200 bg-slate-50 p-3.5 dark:border-navy-700 dark:bg-navy-950/70"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                        <span className="font-mono font-semibold text-brand-600 dark:text-brand-400">
                          {ref.file} — {ref.fn}
                        </span>
                        <span
                          className={`rounded px-2 py-0.5 font-medium ${
                            ref.confidence === "Confirmed"
                              ? "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400"
                              : "bg-amber-500/10 text-amber-600 dark:text-amber-400"
                          }`}
                        >
                          {ref.confidence}
                        </span>
                      </div>
                      <pre className="mt-2 overflow-x-auto font-mono text-xs text-slate-600 dark:text-slate-300">
                        {ref.sql}
                      </pre>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="flex items-center gap-2.5 rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-4 text-sm text-emerald-700 dark:text-emerald-300">
                  <CheckCircle2 className="h-5 w-5 shrink-0" />
                  No breaking SQL query or backend function dependencies detected for this additive change.
                </div>
              )}
            </div>

            <div className="rounded-xl border border-violet-500/20 bg-violet-500/5 p-5 lg:col-span-5">
              <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-violet-600 dark:text-violet-400">
                <Sparkles className="h-4 w-4" />
                Recommended Safe Migration Strategy
              </div>
              <p className="mt-3 text-sm leading-relaxed text-slate-700 dark:text-slate-300">
                {scenario.recommendation}
              </p>
              <Link to={isAuthenticated ? "/projects" : "/register"} className="btn-primary mt-5 w-full">
                Try With Your Own Schema <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* Features */}
      <section id="features" className="border-t border-slate-200/70 bg-white/50 py-20 dark:border-navy-800/70 dark:bg-navy-900/30">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="text-center">
            <span className="text-xs font-semibold uppercase tracking-widest text-brand-600 dark:text-brand-400">
              Key Capabilities
            </span>
            <h2 className="mt-2 text-3xl font-bold tracking-tight text-slate-900 dark:text-white">
              Why SchemaTix?
            </h2>
          </div>

          <div className="mt-12 grid grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map(({ icon: Icon, title, description, color }) => (
              <div key={title} className="surface-card p-6 transition-transform hover:-translate-y-0.5">
                <div className={`inline-flex rounded-xl p-3 ${color}`}>
                  <Icon className="h-5 w-5" />
                </div>
                <h3 className="mt-4 text-base font-semibold text-slate-900 dark:text-white">{title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600 dark:text-slate-400">
                  {description}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8">
        <div className="text-center">
          <span className="text-xs font-semibold uppercase tracking-widest text-violet-600 dark:text-violet-400">
            Workflow
          </span>
          <h2 className="mt-2 text-3xl font-bold tracking-tight text-slate-900 dark:text-white">
            How It Works
          </h2>
        </div>
        <div className="mt-12 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
          {STEPS.map((step) => (
            <div key={step.num} className="surface-card p-6">
              <div className="font-mono text-2xl font-bold text-brand-500/80 dark:text-cyan-400/90">
                {step.num}
              </div>
              <h3 className="mt-3 text-base font-semibold text-slate-900 dark:text-white">
                {step.title}
              </h3>
              <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">{step.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* FAQ & About */}
      <section id="about" className="border-t border-slate-200/70 bg-white/50 py-20 dark:border-navy-800/70 dark:bg-navy-900/30">
        <div className="mx-auto max-w-3xl px-4 sm:px-6 lg:px-8">
          <h2 className="text-center text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl dark:text-white">
            Frequently Asked Questions
          </h2>
          <div className="mt-8 space-y-3">
            {FAQS.map((faq, idx) => (
              <div key={faq.q} className="surface-card overflow-hidden">
                <button
                  type="button"
                  onClick={() => setOpenFaq(openFaq === idx ? -1 : idx)}
                  className="flex w-full items-center justify-between px-5 py-4 text-left text-sm font-semibold text-slate-900 dark:text-white"
                >
                  <span>{faq.q}</span>
                  <ChevronDown
                    className={`h-4 w-4 shrink-0 text-slate-400 transition-transform ${
                      openFaq === idx ? "rotate-180" : ""
                    }`}
                  />
                </button>
                {openFaq === idx && (
                  <div className="border-t border-slate-200 px-5 py-4 text-sm text-slate-600 dark:border-navy-800 dark:text-slate-400">
                    {faq.a}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-slate-200 py-8 dark:border-navy-800">
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-4 px-4 sm:flex-row sm:px-6 lg:px-8">
          <BrandLogo />
          <p className="text-xs text-slate-500 dark:text-slate-400">
            SchemaTix — Intelligent Database Migration Impact Analysis Platform • Built with FastAPI, SQLGlot, Tree-sitter &amp; React
          </p>
        </div>
      </footer>
    </div>
  );
}
