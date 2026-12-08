import { useEffect, useRef, useState } from "react";
import { Check, ChevronDown, LogOut, Sparkles, User } from "lucide-react";
import { useAuth } from "../../context/AuthContext";

export default function Header() {
  const { user, logout, demo, enterDemo } = useAuth();
  const [open, setOpen] = useState(false);
  const [switching, setSwitching] = useState<string | null>(null);
  const menuRef = useRef<HTMLDivElement>(null);

  const demoAccount = demo?.enabled ? demo.accounts.find((a) => a.username === user?.username) : undefined;

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => {
      if (!menuRef.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [open]);

  const switchTo = async (username: string) => {
    if (username === user?.username) return setOpen(false);
    setSwitching(username);
    try {
      await enterDemo(username);
    } catch {
      setSwitching(null);
    }
  };

  return (
    <header className="h-14 bg-[#1a1b26] border-b border-[#2d2e3f] flex items-center justify-between px-6">
      <div className="min-w-0">
        {demoAccount && (
          <div className="flex items-center gap-2 text-xs text-gray-400 truncate">
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-purple-500/15 text-purple-300 font-medium">
              <Sparkles className="w-3 h-3" /> Live demo
            </span>
            <span className="hidden md:inline truncate">
              Nexora Ltd is a fictional company. Switch roles to see what each one is allowed to do.
            </span>
          </div>
        )}
      </div>

      <div className="flex items-center gap-4">
        {user && demoAccount && demo && (
          <div className="relative" ref={menuRef}>
            <button
              onClick={() => setOpen((o) => !o)}
              className="flex items-center gap-2 text-sm text-gray-300 px-2.5 py-1.5 rounded-lg border border-[#2d2e3f] hover:border-blue-500/50 hover:bg-[#24253a] transition-colors"
              title="Switch demo role"
            >
              <User className="w-4 h-4 text-gray-400" />
              <span className="hidden sm:inline">Viewing as</span>
              <span className="font-medium text-white">{demoAccount.title}</span>
              <span className="px-1.5 py-0.5 rounded text-xs bg-blue-600/20 text-blue-400">{user.username}</span>
              <ChevronDown className="w-3.5 h-3.5 text-gray-500" />
            </button>
            {open && (
              <div className="absolute right-0 mt-2 w-80 rounded-xl border border-[#2d2e3f] bg-[#1a1b26] shadow-2xl shadow-black/40 p-1.5 z-50">
                <p className="px-3 pt-2 pb-1 text-[11px] uppercase tracking-wide text-gray-500">Switch role</p>
                {demo.accounts.map((a) => (
                  <button
                    key={a.username}
                    onClick={() => switchTo(a.username)}
                    disabled={!!switching}
                    className="w-full text-left px-3 py-2 rounded-lg hover:bg-[#24253a] disabled:opacity-60 flex gap-3"
                  >
                    <span className="mt-0.5 w-4 shrink-0">
                      {a.username === user.username && <Check className="w-4 h-4 text-blue-400" />}
                    </span>
                    <span className="min-w-0">
                      <span className="text-sm text-white font-medium">{a.title}</span>
                      <span className="ml-2 text-xs text-gray-500 font-mono">{a.username}</span>
                      <span className="block text-xs text-gray-400 mt-0.5">
                        {switching === a.username ? "Switching…" : a.blurb}
                      </span>
                    </span>
                  </button>
                ))}
              </div>
            )}
          </div>
        )}

        {user && !demoAccount && (
          <div className="flex items-center gap-2 text-sm text-gray-400">
            <User className="w-4 h-4" />
            <span>{user.username}</span>
            <span className="px-1.5 py-0.5 rounded text-xs bg-blue-600/20 text-blue-400">{user.role}</span>
          </div>
        )}

        {user && (
          <button onClick={logout} className="text-gray-500 hover:text-red-400 transition-colors" title="Sign out">
            <LogOut className="w-4 h-4" />
          </button>
        )}
      </div>
    </header>
  );
}
