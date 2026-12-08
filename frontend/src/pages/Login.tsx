import { useState, FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { Brain, Loader2, Mail, Lock, User, AlertCircle } from 'lucide-react';

type Tab = 'signin' | 'signup';

export default function Login() {
  const [tab, setTab] = useState<Tab>('signin');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [username, setUsername] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const { login, register, demo, enterDemo } = useAuth();
  const [entering, setEntering] = useState<string | null>(null);
  const navigate = useNavigate();

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);

    try {
      if (tab === 'signup') {
        if (password !== confirmPassword) {
          setError('Passwords do not match');
          setLoading(false);
          return;
        }
        if (password.length < 8) {
          setError('Password must be at least 8 characters');
          setLoading(false);
          return;
        }
        await register(username, email, password);
      } else {
        await login(email, password);
      }
      navigate('/chat');
    } catch (err: any) {
      setError(err?.response?.data?.detail || err?.message || 'Authentication failed');
    } finally {
      setLoading(false);
    }
  };

  const switchTab = (newTab: Tab) => {
    setTab(newTab);
    setError('');
  };

  return (
    <div className="min-h-screen bg-[#0f1117] flex items-center justify-center p-4">
      {/* Background gradient */}
      <div className="absolute inset-0 bg-gradient-to-br from-blue-500/5 via-transparent to-purple-500/5" />

      <div className="relative w-full max-w-md">
        {/* Logo */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-16 h-16 rounded-2xl bg-gradient-to-br from-blue-500 to-purple-600 mb-4">
            <Brain className="w-8 h-8 text-white" />
          </div>
          <h1 className="text-3xl font-bold text-white">Agent Nexus</h1>
          <p className="text-[#8b8d93] mt-2">Intelligent Agent Orchestration Platform</p>
        </div>

        {/* Card */}
        <div className="bg-[#1a1b26] rounded-2xl border border-[#2a2b36] p-8 shadow-2xl shadow-black/20">
          {/* Tabs */}
          <div className="flex mb-6 bg-[#0f1117] rounded-lg p-1">
            <button
              onClick={() => switchTab('signin')}
              className={`flex-1 py-2.5 text-sm font-medium rounded-md transition-all duration-200 ${
                tab === 'signin'
                  ? 'bg-[#1a1b26] text-white shadow-sm'
                  : 'text-[#8b8d93] hover:text-white'
              }`}
            >
              Sign In
            </button>
            {demo?.registration !== false && (
              <button
                onClick={() => switchTab('signup')}
                className={`flex-1 py-2.5 text-sm font-medium rounded-md transition-all duration-200 ${
                  tab === 'signup'
                    ? 'bg-[#1a1b26] text-white shadow-sm'
                    : 'text-[#8b8d93] hover:text-white'
                }`}
              >
                Sign Up
              </button>
            )}
          </div>

          {/* Error */}
          {error && (
            <div className="mb-4 p-3 rounded-lg bg-red-500/10 border border-red-500/20 flex items-center gap-2 text-red-400 text-sm">
              <AlertCircle className="w-4 h-4 flex-shrink-0" />
              {error}
            </div>
          )}

          {/* Form */}
          <form onSubmit={handleSubmit} className="space-y-4">
            {tab === 'signup' && (
              <div>
                <label className="block text-sm font-medium text-[#8b8d93] mb-1.5">Username</label>
                <div className="relative">
                  <User className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-[#8b8d93]" />
                  <input
                    type="text"
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    className="w-full pl-10 pr-4 py-2.5 bg-[#0f1117] border border-[#2a2b36] rounded-lg text-white placeholder-[#8b8d93] focus:outline-none focus:border-blue-500 focus:ring-1 focus:ring-blue-500 transition-colors"
                    placeholder="Enter username"
                    required
                  />
                </div>
              </div>
            )}

            <div>
              <label className="block text-sm font-medium text-[#8b8d93] mb-1.5">{tab === 'signin' ? 'Username or email' : 'Email'}</label>
              <div className="relative">
                <Mail className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-[#8b8d93]" />
                <input
                  type={tab === 'signin' ? 'text' : 'email'}
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full pl-10 pr-4 py-2.5 bg-[#0f1117] border border-[#2a2b36] rounded-lg text-white placeholder-[#8b8d93] focus:outline-none focus:border-blue-500 focus:ring-1 focus:ring-blue-500 transition-colors"
                  placeholder={tab === 'signin' ? 'e.g. alice' : 'you@company.com'}
                  required
                />
              </div>
            </div>

            <div>
              <label className="block text-sm font-medium text-[#8b8d93] mb-1.5">Password</label>
              <div className="relative">
                <Lock className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-[#8b8d93]" />
                <input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full pl-10 pr-4 py-2.5 bg-[#0f1117] border border-[#2a2b36] rounded-lg text-white placeholder-[#8b8d93] focus:outline-none focus:border-blue-500 focus:ring-1 focus:ring-blue-500 transition-colors"
                  placeholder="Enter password"
                  required
                />
              </div>
            </div>

            {tab === 'signup' && (
              <div>
                <label className="block text-sm font-medium text-[#8b8d93] mb-1.5">Confirm Password</label>
                <div className="relative">
                  <Lock className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-[#8b8d93]" />
                  <input
                    type="password"
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    className="w-full pl-10 pr-4 py-2.5 bg-[#0f1117] border border-[#2a2b36] rounded-lg text-white placeholder-[#8b8d93] focus:outline-none focus:border-blue-500 focus:ring-1 focus:ring-blue-500 transition-colors"
                    placeholder="Confirm password"
                    required
                  />
                </div>
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 bg-gradient-to-r from-blue-500 to-purple-600 text-white font-medium rounded-lg hover:from-blue-600 hover:to-purple-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 focus:ring-offset-[#1a1b26] transition-all duration-200 disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2"
            >
              {loading && <Loader2 className="w-4 h-4 animate-spin" />}
              {tab === 'signin' ? 'Sign In' : 'Create Account'}
            </button>
          </form>
        </div>

        {/* One-click demo (only when the API runs with DEMO_MODE) */}
        {demo?.enabled && (
          <div className="mt-6 rounded-xl border border-purple-500/30 bg-purple-500/5 p-4">
            <p className="text-sm font-semibold text-white">Explore the live demo</p>
            <p className="text-xs text-[#8b8d93] mb-3">No sign-up. Pick a role; each one sees different tools.</p>
            <div className="grid gap-2">
              {demo.accounts.map((a) => (
                <button
                  key={a.username}
                  type="button"
                  disabled={!!entering}
                  onClick={async () => {
                    setEntering(a.username);
                    try {
                      await enterDemo(a.username);
                    } catch {
                      setEntering(null);
                      setError('Demo sign-in failed. Is the API running and seeded?');
                    }
                  }}
                  className="text-left px-3 py-2 rounded-lg border border-[#2a2b36] bg-[#1a1b26] hover:border-blue-500/60 hover:bg-[#202134] transition-colors disabled:opacity-60"
                >
                  <span className="text-sm text-white font-medium">{a.title}</span>
                  <span className="ml-2 text-xs text-[#8b8d93] font-mono">{a.username}</span>
                  {entering === a.username && <Loader2 className="inline w-3.5 h-3.5 ml-2 animate-spin text-blue-400" />}
                  <span className="block text-xs text-[#8b8d93] mt-0.5">{a.blurb}</span>
                </button>
              ))}
            </div>
          </div>
        )}
        <p className="text-center text-[#8b8d93] text-sm mt-4">Powered by LangGraph & the Model Context Protocol</p>
      </div>
    </div>
  );
}
