import React, { useState } from 'react';
import { Settings as SettingsIcon, User, Key, Shield, Check, Info } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export default function Settings() {
  const { user } = useAuth();
  const [geminiApiKey, setGeminiApiKey] = useState('');
  const [savedKey, setSavedKey] = useState(false);

  const handleSaveKey = (e: React.FormEvent) => {
    e.preventDefault();
    setSavedKey(true);
    setTimeout(() => setSavedKey(false), 2500);
  };

  return (
    <div className="p-6 max-w-4xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex items-center gap-3">
        <div className="p-2.5 rounded-lg bg-blue-500/10 border border-blue-500/20 text-blue-400">
          <SettingsIcon className="w-6 h-6" />
        </div>
        <div>
          <h1 className="text-2xl font-bold text-white">System Settings</h1>
          <p className="text-sm text-[#8b8d93]">Configure your identity, LLM provider, and platform preferences</p>
        </div>
      </div>

      <div className="space-y-6">
        {/* User Profile Card */}
        <div className="bg-[#1a1b26] border border-[#2a2b36] rounded-xl p-6">
          <div className="flex items-center gap-2.5 pb-4 border-b border-[#2a2b36] mb-5">
            <User className="w-5 h-5 text-blue-400" />
            <h2 className="text-base font-semibold text-white">Account Profile</h2>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-[#8b8d93] mb-1">Username</label>
              <input
                type="text"
                readOnly
                value={user?.username || 'user'}
                className="w-full px-3 py-2 rounded-lg bg-[#0f1117] border border-[#2a2b36] text-white text-sm font-mono focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-[#8b8d93] mb-1">Email</label>
              <input
                type="text"
                readOnly
                value={user?.email || 'user@example.com'}
                className="w-full px-3 py-2 rounded-lg bg-[#0f1117] border border-[#2a2b36] text-white text-sm font-mono focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-[#8b8d93] mb-1">Platform Role</label>
              <div className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-purple-500/10 border border-purple-500/20 text-purple-400 text-xs font-semibold">
                <Shield className="w-3.5 h-3.5" />
                {user?.role?.toUpperCase() || 'USER'}
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-[#8b8d93] mb-1">Status</label>
              <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 text-xs font-semibold">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
                ACTIVE
              </span>
            </div>
          </div>
        </div>

        {/* LLM & Model Engine Card */}
        <div className="bg-[#1a1b26] border border-[#2a2b36] rounded-xl p-6">
          <div className="flex items-center gap-2.5 pb-4 border-b border-[#2a2b36] mb-5">
            <Key className="w-5 h-5 text-emerald-400" />
            <h2 className="text-base font-semibold text-white">LLM Provider Configuration</h2>
          </div>

          <form onSubmit={handleSaveKey} className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-[#8b8d93] mb-1">
                Google Gemini API Key (Backend Override)
              </label>
              <div className="flex gap-2">
                <input
                  type="password"
                  value={geminiApiKey}
                  onChange={(e) => setGeminiApiKey(e.target.value)}
                  placeholder="AIzaSy..."
                  className="flex-1 px-3 py-2 rounded-lg bg-[#0f1117] border border-[#2a2b36] text-white text-sm font-mono focus:outline-none focus:border-blue-500 placeholder-[#8b8d93]"
                />
                <button
                  type="submit"
                  className="px-4 py-2 rounded-lg bg-blue-500 hover:bg-blue-600 text-white text-xs font-medium transition-colors flex items-center gap-1.5"
                >
                  {savedKey ? <Check className="w-4 h-4" /> : 'Save Key'}
                </button>
              </div>
              <p className="text-xs text-[#8b8d93] mt-2">
                By default, the backend loads the key configured in the root <code className="text-blue-400">.env</code>.
              </p>
            </div>
          </form>
        </div>

        {/* System Architecture Info */}
        <div className="bg-[#1a1b26] border border-[#2a2b36] rounded-xl p-6">
          <div className="flex items-center gap-2.5 pb-4 border-b border-[#2a2b36] mb-4">
            <Info className="w-5 h-5 text-purple-400" />
            <h2 className="text-base font-semibold text-white">Agent Nexus Architecture</h2>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-xs">
            <div className="p-3 rounded-lg bg-[#0f1117] border border-[#232431]">
              <span className="text-[#8b8d93] block mb-1">Graph Engine</span>
              <span className="font-semibold text-white">LangGraph StateGraph</span>
            </div>
            <div className="p-3 rounded-lg bg-[#0f1117] border border-[#232431]">
              <span className="text-[#8b8d93] block mb-1">Vector Storage</span>
              <span className="font-semibold text-white">PostgreSQL pgvector</span>
            </div>
            <div className="p-3 rounded-lg bg-[#0f1117] border border-[#232431]">
              <span className="text-[#8b8d93] block mb-1">MCP Transport</span>
              <span className="font-semibold text-white">Streamable HTTP</span>
            </div>
            <div className="p-3 rounded-lg bg-[#0f1117] border border-[#232431]">
              <span className="text-[#8b8d93] block mb-1">Security Standard</span>
              <span className="font-semibold text-white">RBAC + SHA-256 HITL</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
