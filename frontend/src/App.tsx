import React, { Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { Loader2 } from "lucide-react";
import MainLayout from "./components/Layout/MainLayout";
import { useAuth } from "./context/AuthContext";
import Login from "./pages/Login";

const Chat = React.lazy(() => import("./pages/Chat"));
const KnowledgeBase = React.lazy(() => import("./pages/KnowledgeBase"));
const MCPServers = React.lazy(() => import("./pages/MCPServers"));
const Approvals = React.lazy(() => import("./pages/Approvals"));
const ExecutionTraces = React.lazy(() => import("./pages/ExecutionTraces"));
const Settings = React.lazy(() => import("./pages/Settings"));

function Spinner() {
  return (
    <div className="flex items-center justify-center h-full min-h-screen bg-[#0f1117]">
      <Loader2 className="w-8 h-8 text-blue-500 animate-spin" />
    </div>
  );
}

export default function App() {
  const { user, loading } = useAuth();
  if (loading) return <Spinner />;

  if (!user) {
    return (
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    );
  }

  return (
    <MainLayout>
      <Suspense fallback={<Spinner />}>
        <Routes>
          <Route path="/chat" element={<Chat />} />
          <Route path="/knowledge" element={<KnowledgeBase />} />
          <Route path="/mcp" element={<MCPServers />} />
          <Route path="/approvals" element={<Approvals />} />
          <Route path="/executions" element={<ExecutionTraces />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="*" element={<Navigate to="/chat" replace />} />
        </Routes>
      </Suspense>
    </MainLayout>
  );
}
