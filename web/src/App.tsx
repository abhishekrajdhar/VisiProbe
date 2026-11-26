import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/layout/AppShell";
import { Loading } from "./components/ui";

// each module is its own chunk: the 3D warehouse is only loaded on pages that show it
const Home = lazy(() => import("./pages/Home"));
const TaskFactory = lazy(() => import("./pages/TaskFactory"));
const Validation = lazy(() => import("./pages/Validation"));
const Evaluation = lazy(() => import("./pages/Evaluation"));
const Analysis = lazy(() => import("./pages/Analysis"));
const Leaderboard = lazy(() => import("./pages/Leaderboard"));
const ModelComparison = lazy(() => import("./pages/ModelComparison"));
const TaskExplorer = lazy(() => import("./pages/TaskExplorer"));
const Reliability = lazy(() => import("./pages/Reliability"));
const FailureAnalysis = lazy(() => import("./pages/FailureAnalysis"));
const AnswerOrder = lazy(() => import("./pages/AnswerOrder"));
const IndependentAudit = lazy(() => import("./pages/IndependentAudit"));
const Reproducibility = lazy(() => import("./pages/Reproducibility"));
const ExportPage = lazy(() => import("./pages/Export"));
const Reports = lazy(() => import("./pages/Reports"));

export default function App() {
  return (
    <AppShell>
      <Suspense fallback={<div className="p-8"><Loading label="Loading module" /></div>}>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/factory" element={<TaskFactory />} />
          <Route path="/validation" element={<Validation />} />
          <Route path="/evaluation" element={<Evaluation />} />
          <Route path="/analysis" element={<Analysis />} />
          <Route path="/leaderboard" element={<Leaderboard />} />
          <Route path="/comparison" element={<ModelComparison />} />
          <Route path="/explorer" element={<TaskExplorer />} />
          <Route path="/reliability" element={<Reliability />} />
          <Route path="/failures" element={<FailureAnalysis />} />
          <Route path="/answer-order" element={<AnswerOrder />} />
          <Route path="/audit" element={<IndependentAudit />} />
          <Route path="/reproducibility" element={<Reproducibility />} />
          <Route path="/export" element={<ExportPage />} />
          <Route path="/reports" element={<Reports />} />
          <Route path="/reports/:id" element={<Reports />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Suspense>
    </AppShell>
  );
}
