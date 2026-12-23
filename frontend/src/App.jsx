import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { ThemeProvider } from "./context/ThemeContext";
import { ToastProvider } from "./context/ToastContext";
import { AuthProvider } from "./context/AuthContext";
import { ToastContainer } from "./components/ToastContainer";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { AppLayout } from "./layouts/AppLayout";
import { LandingPage } from "./pages/LandingPage";
import { LoginPage } from "./pages/LoginPage";
import { RegisterPage } from "./pages/RegisterPage";
import { DashboardPage } from "./pages/DashboardPage";
import { ProjectsPage } from "./pages/ProjectsPage";
import { ProjectDetailPage } from "./pages/ProjectDetailPage";
import { SchemaExplorerPage } from "./pages/SchemaExplorerPage";
import { SourceAnalyzerPage } from "./pages/SourceAnalyzerPage";
import { SettingsPage } from "./pages/SettingsPage";
import { PhasePlaceholderPage } from "./pages/PhasePlaceholderPage";

export default function App() {
  return (
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>
          <BrowserRouter>
            <Routes>
              <Route path="/" element={<LandingPage />} />
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<RegisterPage />} />

              <Route
                element={
                  <ProtectedRoute>
                    <AppLayout />
                  </ProtectedRoute>
                }
              >
                <Route path="/dashboard" element={<DashboardPage />} />
                <Route path="/projects" element={<ProjectsPage />} />
                <Route path="/projects/:projectId" element={<ProjectDetailPage />} />
                <Route path="/schema-explorer" element={<SchemaExplorerPage />} />
                <Route path="/schema-analysis" element={<Navigate to="/schema-explorer" replace />} />
                <Route path="/source-analyzer" element={<SourceAnalyzerPage />} />
                <Route path="/settings" element={<SettingsPage />} />

                <Route
                  path="/dependency-graph"
                  element={
                    <PhasePlaceholderPage
                      title="Interactive Dependency Graph"
                      phase={3}
                      description="Visualize connections between database tables, columns, SQL queries, backend functions, and source files with NetworkX and React Flow."
                      plannedFeatures={[
                        "NetworkX DFS/BFS traversal identifying direct and indirect dependency paths.",
                        "Draggable React Flow canvas with zoom, pan, search, node filtering, and risk-based highlighting.",
                        "Clear separation between confirmed dependencies and uncertain manual-review references.",
                      ]}
                    />
                  }
                />
                <Route
                  path="/migration-impact"
                  element={
                    <PhasePlaceholderPage
                      title="Migration Impact Analyzer"
                      phase={4}
                      description="Simulate database schema changes and run What-If comparisons against an immutable reference schema."
                      plannedFeatures={[
                        "Support for 10 schema modification types (rename/delete/add table or column, type, constraints, nullability, FKs).",
                        "What-If comparison across multiple proposed migration scenarios.",
                        "Deterministic graph traversal pinpointing every affected SQL query and function.",
                      ]}
                    />
                  }
                />
                <Route
                  path="/risk-assessment"
                  element={
                    <PhasePlaceholderPage
                      title="Risk Assessment Center"
                      phase={4}
                      description="Transparent, explainable rule-based risk classifications (Low, Medium, High, Critical) with source evidence."
                      plannedFeatures={[
                        "Configurable risk rules separating confirmed findings from uncertain patterns.",
                        "Risk Explanation Panel detailing what changed, why it fails, confidence, and remediation steps.",
                      ]}
                    />
                  }
                />
                <Route
                  path="/ai-recommendations"
                  element={
                    <PhasePlaceholderPage
                      title="AI Recommendation Assistant"
                      phase="5–6"
                      description="RAG-grounded explanations, Ask SchemaTix chatbot, and LangGraph multi-agent recommendations anchored in verified analysis evidence."
                      plannedFeatures={[
                        "Sentence Transformers embeddings stored in PostgreSQL with pgvector.",
                        "5-agent LangGraph workflow: Schema, Dependency, Risk, Recommendation, and Regression Test agents.",
                        "Clear separation between verified facts, AI suggestions, and uncertain items.",
                      ]}
                    />
                  }
                />
                <Route
                  path="/regression-testing"
                  element={
                    <PhasePlaceholderPage
                      title="Automated Regression Testing"
                      phase="6–7"
                      description="Review recommended compatibility tests, track checklist status, and execute approved checks in isolated temporary Docker PostgreSQL environments."
                      plannedFeatures={[
                        "Categorized test recommendations across schema validation, SQL compatibility, CRUD, and FKs.",
                        "Isolated temporary Docker PostgreSQL environment destroyed after every run.",
                      ]}
                    />
                  }
                />
                <Route
                  path="/impact-reports"
                  element={
                    <PhasePlaceholderPage
                      title="Impact Reports"
                      phase={7}
                      description="Export comprehensive PDF (ReportLab) and JSON migration impact reports."
                      plannedFeatures={[
                        "Includes project metadata, schema summary, proposed change, evidence, risk classification, AI recommendations, and test results.",
                      ]}
                    />
                  }
                />
                <Route
                  path="/history"
                  element={
                    <PhasePlaceholderPage
                      title="Analysis History"
                      phase={8}
                      description="Search, review, compare, download, and manage historical migration impact analyses across your projects."
                      plannedFeatures={[
                        "Side-by-side comparison between historical migration analysis runs.",
                        "Direct links to archived JSON/PDF reports and schema version snapshots.",
                      ]}
                    />
                  }
                />
              </Route>

              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </BrowserRouter>
          <ToastContainer />
        </AuthProvider>
      </ToastProvider>
    </ThemeProvider>
  );
}
