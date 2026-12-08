import { NavLink } from "react-router-dom";
import { MessageSquare, FileText, Server, ShieldCheck, Activity, Settings, ChevronLeft, ChevronRight, Zap } from "lucide-react";
import { useState } from "react";
import clsx from "clsx";

const links = [
  { to: "/chat", icon: MessageSquare, label: "Chat" },
  { to: "/knowledge", icon: FileText, label: "Knowledge Base" },
  { to: "/mcp", icon: Server, label: "MCP Ecosystem" },
  { to: "/approvals", icon: ShieldCheck, label: "Approvals" },
  { to: "/executions", icon: Activity, label: "Execution Traces" },
  { to: "/settings", icon: Settings, label: "Settings" },
];

export default function Sidebar() {
  const [collapsed, setCollapsed] = useState(false);

  return (
    <aside className={clsx(
      "flex flex-col bg-[#1a1b26] border-r border-[#2d2e3f] transition-all duration-200 select-none",
      collapsed ? "w-16" : "w-60"
    )}>
      {/* Logo */}
      <div className="flex items-center gap-2 px-4 py-4 border-b border-[#2d2e3f]">
        <Zap className="w-6 h-6 text-blue-500 shrink-0" />
        {!collapsed && <span className="font-bold text-lg bg-gradient-to-r from-blue-400 to-purple-400 bg-clip-text text-transparent">Agent Nexus</span>}
      </div>

      {/* Nav */}
      <nav className="flex-1 py-3 space-y-1 px-2">
        {links.map(({ to, icon: Icon, label }) => (
          <NavLink key={to} to={to}
            className={({ isActive }) => clsx(
              "flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition-colors",
              isActive ? "bg-blue-600/20 text-blue-400 font-medium" : "text-gray-400 hover:bg-[#24253a] hover:text-gray-200"
            )}>
            <Icon className="w-5 h-5 shrink-0" />
            {!collapsed && <span>{label}</span>}
          </NavLink>
        ))}
      </nav>

      {/* Collapse toggle */}
      <button onClick={() => setCollapsed(!collapsed)}
        className="flex items-center justify-center py-3 border-t border-[#2d2e3f] text-gray-500 hover:text-gray-300 transition-colors">
        {collapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
      </button>
    </aside>
  );
}
