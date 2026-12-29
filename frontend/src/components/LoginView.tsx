import React, { useState } from 'react';
import { Lock, ShieldCheck, AlertOctagon, RefreshCw } from 'lucide-react';
import { api, AuthUser } from '../services/api';

interface LoginViewProps {
  bootstrapRequired: boolean;
  onLoginSuccess: (user: AuthUser) => void;
}

export const LoginView: React.FC<LoginViewProps> = ({ bootstrapRequired, onLoginSuccess }) => {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await api.login(username.trim(), password);
      onLoginSuccess(res.user);
    } catch (err: any) {
      setError(err.message || 'Sign in failed. Verify your credentials.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen w-screen flex items-center justify-center bg-[#f8f9fa] dark:bg-[#0e1017] px-4">
      <div className="w-full max-w-md bg-white dark:bg-[#161824] border border-[#dadce0] dark:border-[#262837] rounded-2xl shadow-lg p-7 space-y-5">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-[#1a73e8]/10 text-[#1a73e8] dark:text-[#60a5fa] flex items-center justify-center">
            <Lock className="w-5 h-5" />
          </div>
          <div>
            <h1 className="text-lg font-semibold text-[#1f1f1f] dark:text-[#f1f3f4]">
              OpenNotebook AI
            </h1>
            <p className="text-xs text-[#5f6368] dark:text-[#94a3b8]">
              Company Internal Document Intelligence &amp; PO Verification
            </p>
          </div>
        </div>

        {bootstrapRequired && (
          <div className="p-3 rounded-xl bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 text-xs text-amber-800 dark:text-amber-300">
            No user accounts are configured yet. Set <code>OPENNOTEBOOK_ADMIN_PASSWORD</code> in your server environment file (<code>.env</code>) and restart the backend container.
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-[#3c4043] dark:text-[#cbd5e1] mb-1">
              Username
            </label>
            <input
              type="text"
              required
              autoFocus
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="Enter company username"
              className="w-full px-3.5 py-2.5 rounded-xl bg-[#f8f9fa] dark:bg-[#12141e] border border-[#dadce0] dark:border-[#2e3247] text-sm text-[#1f1f1f] dark:text-[#f1f3f4] focus:outline-none focus:border-[#1a73e8]"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-[#3c4043] dark:text-[#cbd5e1] mb-1">
              Password
            </label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter password"
              className="w-full px-3.5 py-2.5 rounded-xl bg-[#f8f9fa] dark:bg-[#12141e] border border-[#dadce0] dark:border-[#2e3247] text-sm text-[#1f1f1f] dark:text-[#f1f3f4] focus:outline-none focus:border-[#1a73e8]"
            />
          </div>

          {error && (
            <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-300 text-xs flex items-center gap-2">
              <AlertOctagon className="w-4 h-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 rounded-full bg-[#1a73e8] hover:bg-[#1557b0] text-white text-xs font-semibold flex items-center justify-center gap-2 transition disabled:opacity-60"
          >
            {loading ? (
              <>
                <RefreshCw className="w-4 h-4 animate-spin" />
                <span>Signing in...</span>
              </>
            ) : (
              <span>Sign In to Workspace</span>
            )}
          </button>
        </form>

        <div className="pt-2 border-t border-[#f1f3f4] dark:border-[#222538] flex items-center gap-2 text-[11px] text-[#5f6368] dark:text-[#94a3b8]">
          <ShieldCheck className="w-4 h-4 text-emerald-600 dark:text-emerald-400 shrink-0" />
          <span>100% On-Premise Infrastructure — Documents &amp; AI stay inside your company server.</span>
        </div>
      </div>
    </div>
  );
};
