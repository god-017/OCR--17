import React, { useState } from 'react';
import {
  Plus, Share2, MoreVertical, Settings, Check, Edit2,
  ChevronDown, Trash2, Sun, Moon, ShieldCheck, BookOpen, LogOut, User
} from 'lucide-react';
import { Notebook } from '../types';
import { AuthUser } from '../services/api';

interface TopBarProps {
  notebooks: Notebook[];
  activeNotebook: Notebook | null;
  onSelectNotebook: (notebook: Notebook | null) => void;
  onCreateNotebook: () => void;
  onDeleteNotebook: (id: string) => void;
  onRenameNotebook: (id: string, newName: string) => void;
  onOpenSettings: () => void;
  currentModel: string;
  isDarkMode?: boolean;
  onToggleTheme?: () => void;
  activeView?: 'notebook' | 'po_comparison';
  onSelectView?: (view: 'notebook' | 'po_comparison') => void;
  currentUser?: AuthUser | null;
  onLogout?: () => void;
}

export const TopBar: React.FC<TopBarProps> = ({
  notebooks,
  activeNotebook,
  onSelectNotebook,
  onCreateNotebook,
  onDeleteNotebook,
  onRenameNotebook,
  onOpenSettings,
  currentModel,
  isDarkMode = false,
  onToggleTheme,
  activeView = 'notebook',
  onSelectView,
  currentUser,
  onLogout,
}) => {
  const [isEditingTitle, setIsEditingTitle] = useState(false);
  const [titleInput, setTitleInput] = useState(activeNotebook ? activeNotebook.name : 'Untitled notebook');
  const [isNotebookMenuOpen, setIsNotebookMenuOpen] = useState(false);
  const [isMoreMenuOpen, setIsMoreMenuOpen] = useState(false);

  React.useEffect(() => {
    setTitleInput(activeNotebook ? activeNotebook.name : 'Untitled notebook');
  }, [activeNotebook]);

  const handleTitleSubmit = (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!titleInput.trim()) return;
    if (activeNotebook && titleInput.trim() !== activeNotebook.name) {
      onRenameNotebook(activeNotebook.id, titleInput.trim());
    }
    setIsEditingTitle(false);
  };

  return (
    <header className="h-14 bg-[#ffffff] dark:bg-[#13151f] border-b border-[#e0e0e0] dark:border-[#262837] px-4 flex items-center justify-between select-none z-40 relative transition-colors">
      {/* Left side: Logo & Editable Notebook Title */}
      <div className="flex items-center gap-3">
        {/* NotebookLM Curved Wave SVG Icon */}
        <div
          onClick={() => setIsNotebookMenuOpen(!isNotebookMenuOpen)}
          className="cursor-pointer flex items-center gap-2 group"
          title="Switch Notebook"
        >
          <svg className="w-6 h-6 text-[#1a73e8]" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
            <path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1-2.5-2.5Z" stroke="#1a73e8" fill={isDarkMode ? '#1e293b' : '#e8f0fe'} strokeWidth="1.75"/>
            <path d="M8 7h8" stroke="#1a73e8" strokeWidth="2"/>
            <path d="M8 11h8" stroke="#1a73e8" strokeWidth="2"/>
            <path d="M8 15h5" stroke="#1a73e8" strokeWidth="2"/>
          </svg>
        </div>

        {/* Notebook Title & Switcher */}
        <div className="relative">
          {isEditingTitle ? (
            <form onSubmit={handleTitleSubmit} className="flex items-center gap-1.5">
              <input
                type="text"
                value={titleInput}
                onChange={(e) => setTitleInput(e.target.value)}
                onBlur={() => handleTitleSubmit()}
                autoFocus
                className="text-[17px] font-normal text-[#1f1f1f] dark:text-[#f1f3f4] border-b-2 border-[#1a73e8] focus:outline-none bg-transparent px-1 py-0.5"
              />
              <button type="submit" className="text-emerald-600 hover:text-emerald-700 p-1">
                <Check className="w-4 h-4" />
              </button>
            </form>
          ) : (
            <div className="flex items-center gap-1.5 group">
              <span
                onClick={() => setIsEditingTitle(true)}
                className="text-[17px] font-normal text-[#1f1f1f] dark:text-[#f1f3f4] hover:bg-[#f1f3f4] dark:hover:bg-[#1e2130] px-2 py-1 rounded-md cursor-pointer tracking-tight transition"
                title="Click to rename notebook"
              >
                {activeNotebook ? activeNotebook.name : 'Untitled notebook'}
              </span>
              <button
                onClick={() => setIsNotebookMenuOpen(!isNotebookMenuOpen)}
                className="text-[#5f6368] dark:text-[#94a3b8] hover:text-[#1f1f1f] dark:hover:text-white p-1 rounded hover:bg-[#f1f3f4] dark:hover:bg-[#1e2130] transition"
                title="Select notebook"
              >
                <ChevronDown className="w-3.5 h-3.5" />
              </button>
            </div>
          )}

          {/* Notebook Switcher Dropdown */}
          {isNotebookMenuOpen && (
            <div className="absolute left-0 top-11 z-50 w-64 bg-white dark:bg-[#1a1c29] border border-[#dadce0] dark:border-[#2e3247] rounded-2xl shadow-xl p-2 space-y-1 text-xs">
              <div className="px-3 py-1.5 font-semibold text-[#5f6368] dark:text-[#94a3b8] text-[11px] uppercase tracking-wider flex items-center justify-between">
                <span>My Notebooks</span>
                <button
                  onClick={() => { onCreateNotebook(); setIsNotebookMenuOpen(false); }}
                  className="text-[#1a73e8] dark:text-[#60a5fa] hover:underline normal-case font-medium flex items-center gap-1"
                >
                  <Plus className="w-3 h-3" /> New
                </button>
              </div>
              <div className="max-h-56 overflow-y-auto space-y-0.5">
                {notebooks.map((nb) => (
                  <button
                    key={nb.id}
                    onClick={() => { onSelectNotebook(nb); setIsNotebookMenuOpen(false); }}
                    className={`w-full flex items-center justify-between px-3 py-2 rounded-xl text-left transition ${
                      activeNotebook?.id === nb.id
                        ? 'bg-[#e8f0fe] dark:bg-[#25324d] text-[#1a73e8] dark:text-[#60a5fa] font-medium'
                        : 'text-[#1f1f1f] dark:text-[#e2e8f0] hover:bg-[#f1f3f4] dark:hover:bg-[#242738]'
                    }`}
                  >
                    <span className="truncate">{nb.name}</span>
                    {activeNotebook?.id === nb.id && <Check className="w-3.5 h-3.5 text-[#1a73e8] dark:text-[#60a5fa]" />}
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Center: Module View Switcher (Notebook LM vs Purchase Order Comparison) */}
      {onSelectView && (
        <div className="hidden md:flex items-center bg-[#f1f3f4] dark:bg-[#1a1c29] p-0.5 rounded-full border border-[#dadce0] dark:border-[#2e3247] text-xs shadow-2xs">
          <button
            onClick={() => onSelectView('notebook')}
            className={`px-3.5 py-1 rounded-full font-medium transition flex items-center gap-1.5 ${
              activeView === 'notebook'
                ? 'bg-white dark:bg-[#282b3d] text-[#1a73e8] dark:text-[#60a5fa] shadow-2xs'
                : 'text-[#5f6368] dark:text-[#94a3b8] hover:text-[#1f1f1f] dark:hover:text-white'
            }`}
          >
            <BookOpen className="w-3.5 h-3.5" />
            <span>Notebook Intelligence</span>
          </button>
          <button
            onClick={() => onSelectView('po_comparison')}
            className={`px-3.5 py-1 rounded-full font-medium transition flex items-center gap-1.5 ${
              activeView === 'po_comparison'
                ? 'bg-white dark:bg-[#282b3d] text-purple-600 dark:text-purple-400 shadow-2xs font-semibold'
                : 'text-[#5f6368] dark:text-[#94a3b8] hover:text-[#1f1f1f] dark:hover:text-white'
            }`}
          >
            <ShieldCheck className="w-3.5 h-3.5 text-purple-600 dark:text-purple-400" />
            <span>PO Comparison</span>
          </button>
        </div>
      )}

      {/* Right side controls */}
      <div className="flex items-center gap-1.5 sm:gap-2">
        {/* + Create notebook button */}
        <button
          onClick={onCreateNotebook}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-full hover:bg-[#f1f3f4] dark:hover:bg-[#1e2130] text-xs font-medium text-[#1f1f1f] dark:text-[#e2e8f0] transition"
        >
          <Plus className="w-3.5 h-3.5 text-[#1a73e8]" />
          <span className="hidden sm:inline">Create notebook</span>
        </button>

        {/* Share button */}
        <button
          onClick={() => alert("OpenNotebook AI runs 100% locally on your computer with complete privacy.")}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-full hover:bg-[#f1f3f4] dark:hover:bg-[#1e2130] text-xs font-medium text-[#1f1f1f] dark:text-[#e2e8f0] transition"
        >
          <Share2 className="w-3.5 h-3.5 text-[#5f6368] dark:text-[#94a3b8]" />
          <span className="hidden sm:inline">Share</span>
        </button>

        {/* More options 3 dots */}
        <div className="relative">
          <button
            onClick={() => setIsMoreMenuOpen(!isMoreMenuOpen)}
            className="p-1.5 rounded-full hover:bg-[#f1f3f4] dark:hover:bg-[#1e2130] text-[#5f6368] dark:text-[#94a3b8] hover:text-[#1f1f1f] dark:hover:text-white transition"
            title="More options"
          >
            <MoreVertical className="w-4 h-4" />
          </button>
          {isMoreMenuOpen && (
            <div className="absolute right-0 top-10 z-50 w-48 bg-white dark:bg-[#1a1c29] border border-[#dadce0] dark:border-[#2e3247] rounded-xl shadow-lg py-1 text-xs">
              <button
                onClick={() => { setIsEditingTitle(true); setIsMoreMenuOpen(false); }}
                className="w-full text-left px-3 py-2 hover:bg-[#f1f3f4] dark:hover:bg-[#242738] text-[#1f1f1f] dark:text-[#e2e8f0] flex items-center gap-2"
              >
                <Edit2 className="w-3.5 h-3.5 text-[#5f6368]" /> Rename Notebook
              </button>
              {activeNotebook && (
                <button
                  onClick={() => {
                    if (confirm(`Delete notebook "${activeNotebook.name}"?`)) {
                      onDeleteNotebook(activeNotebook.id);
                    }
                    setIsMoreMenuOpen(false);
                  }}
                  className="w-full text-left px-3 py-2 hover:bg-rose-50 dark:hover:bg-rose-950/40 text-rose-600 dark:text-rose-400 flex items-center gap-2"
                >
                  <Trash2 className="w-3.5 h-3.5" /> Delete Notebook
                </button>
              )}
            </div>
          )}
        </div>

        {/* Dark Mode / Light Mode Toggle Pill */}
        {onToggleTheme && (
          <button
            onClick={onToggleTheme}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-full border border-[#dadce0] dark:border-[#2e3247] bg-[#f8f9fa] dark:bg-[#1a1c29] hover:bg-[#f1f3f4] dark:hover:bg-[#222538] text-xs font-medium text-[#1f1f1f] dark:text-[#f1f3f4] transition shadow-2xs active:scale-[0.98]"
            title={isDarkMode ? "Switch to Light Mode" : "Switch to Dark Mode"}
          >
            {isDarkMode ? (
              <>
                <Sun className="w-3.5 h-3.5 text-amber-400" />
                <span className="font-medium">Light</span>
              </>
            ) : (
              <>
                <Moon className="w-3.5 h-3.5 text-[#5f6368]" />
                <span className="font-medium">Dark</span>
              </>
            )}
          </button>
        )}

        {/* Authenticated User & Sign Out */}
        {currentUser && (
          <div className="hidden md:flex items-center gap-1.5 pl-2 border-l border-[#e0e0e0] dark:border-[#262837] text-xs">
            <span className="flex items-center gap-1 px-2.5 py-1 rounded-full bg-[#f1f3f4] dark:bg-[#1a1c29] text-[#3c4043] dark:text-[#cbd5e1]">
              <User className="w-3 h-3 text-[#1a73e8]" />
              <span className="font-medium">{currentUser.username}</span>
              <span className="text-[10px] opacity-70">({currentUser.role})</span>
            </span>
            {onLogout && (
              <button
                onClick={onLogout}
                className="p-1.5 rounded-full hover:bg-rose-50 dark:hover:bg-rose-950/40 text-[#5f6368] hover:text-rose-600 transition"
                title="Sign Out"
              >
                <LogOut className="w-3.5 h-3.5" />
              </button>
            )}
          </div>
        )}

        {/* Settings Gear */}
        <button
          onClick={onOpenSettings}
          className="p-1.5 rounded-full hover:bg-[#f1f3f4] dark:hover:bg-[#1e2130] text-[#5f6368] dark:text-[#94a3b8] hover:text-[#1f1f1f] dark:hover:text-white transition"
          title="Settings & OCR / Model Selection"
        >
          <Settings className="w-4 h-4" />
        </button>
      </div>
    </header>
  );
};