import React, { useState } from 'react';
import {
  BookOpen, Plus, Folder, Trash2, Settings, ShieldCheck,
  Search, Cpu, ChevronRight, Layers, FileText
} from 'lucide-react';
import { Notebook } from '../types';

interface SidebarProps {
  notebooks: Notebook[];
  activeNotebook: Notebook | null;
  onSelectNotebook: (notebook: Notebook | null) => void;
  onCreateNotebook: () => void;
  onDeleteNotebook: (id: string) => void;
  onOpenSettings: () => void;
  allDocsCount: number;
}

export const Sidebar: React.FC<SidebarProps> = ({
  notebooks,
  activeNotebook,
  onSelectNotebook,
  onCreateNotebook,
  onDeleteNotebook,
  onOpenSettings,
  allDocsCount
}) => {
  const [searchTerm, setSearchTerm] = useState('');

  const filtered = notebooks.filter(n =>
    n.name.toLowerCase().includes(searchTerm.toLowerCase())
  );

  return (
    <aside className="w-72 bg-[#10121a] border-r border-white/5 flex flex-col h-screen select-none">
      {/* Brand Header */}
      <div className="p-4 border-b border-white/5 flex items-center justify-between">
        <div className="flex items-center space-x-3 cursor-pointer" onClick={() => onSelectNotebook(null)}>
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center shadow-lg shadow-indigo-500/20">
            <BookOpen className="w-4 h-4 text-white" />
          </div>
          <div>
            <h1 className="font-semibold text-sm tracking-tight text-white flex items-center gap-1.5">
              OpenNotebook
              <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-indigo-500/20 text-indigo-400 border border-indigo-500/30">AI</span>
            </h1>
            <p className="text-[11px] text-slate-400 flex items-center gap-1">
              <ShieldCheck className="w-3 h-3 text-emerald-400" />
              100% Local Intelligence
            </p>
          </div>
        </div>
      </div>

      {/* Action: New Notebook */}
      <div className="p-3">
        <button
          onClick={onCreateNotebook}
          className="w-full flex items-center justify-center space-x-2 px-3 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium transition-all shadow-md shadow-indigo-600/20 active:scale-[0.99]"
        >
          <Plus className="w-4 h-4" />
          <span>New Notebook</span>
        </button>
      </div>

      {/* Search Filter */}
      <div className="px-3 pb-2">
        <div className="relative">
          <Search className="w-3.5 h-3.5 absolute left-2.5 top-2.5 text-slate-400" />
          <input
            type="text"
            value={searchTerm}
            onChange={e => setSearchTerm(e.target.value)}
            placeholder="Search notebooks..."
            className="w-full bg-[#161822] border border-white/5 rounded-md pl-8 pr-3 py-1.5 text-xs text-slate-200 placeholder-slate-500 focus:outline-none focus:border-indigo-500/50"
          />
        </div>
      </div>

      {/* Navigation Sections */}
      <div className="flex-1 overflow-y-auto px-2 space-y-4 py-2">
        <div>
          <button
            onClick={() => onSelectNotebook(null)}
            className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium transition-all ${
              activeNotebook === null
                ? 'bg-white/10 text-white font-semibold'
                : 'text-slate-400 hover:bg-white/5 hover:text-slate-200'
            }`}
          >
            <div className="flex items-center space-x-2.5">
              <Layers className="w-4 h-4 text-indigo-400" />
              <span>All Documents Workspace</span>
            </div>
            <span className="text-[10px] bg-white/5 px-2 py-0.5 rounded-full text-slate-400">
              {allDocsCount}
            </span>
          </button>
        </div>

        <div>
          <div className="px-3 pb-1 text-[11px] font-semibold text-slate-400 uppercase tracking-wider">
            Notebooks ({filtered.length})
          </div>
          <div className="space-y-0.5">
            {filtered.map(nb => {
              const isActive = activeNotebook?.id === nb.id;
              return (
                <div
                  key={nb.id}
                  onClick={() => onSelectNotebook(nb)}
                  className={`group flex items-center justify-between px-3 py-2 rounded-lg text-xs cursor-pointer transition-all ${
                    isActive
                      ? 'bg-indigo-600/15 border border-indigo-500/30 text-white'
                      : 'text-slate-400 hover:bg-white/5 hover:text-slate-200'
                  }`}
                >
                  <div className="flex items-center space-x-2.5 truncate">
                    <Folder className={`w-3.5 h-3.5 flex-shrink-0 ${isActive ? 'text-indigo-400' : 'text-slate-500'}`} />
                    <span className="truncate">{nb.name}</span>
                  </div>
                  <div className="flex items-center space-x-1.5 opacity-0 group-hover:opacity-100 transition-opacity">
                    <span className="text-[10px] text-slate-500 bg-white/5 px-1.5 py-0.5 rounded">
                      {nb.document_count}
                    </span>
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        if (confirm(`Delete notebook "${nb.name}"?`)) onDeleteNotebook(nb.id);
                      }}
                      className="text-slate-500 hover:text-rose-400 p-1 rounded"
                    >
                      <Trash2 className="w-3 h-3" />
                    </button>
                  </div>
                </div>
              );
            })}
            {filtered.length === 0 && (
              <p className="px-3 py-2 text-xs text-slate-600">No notebooks found.</p>
            )}
          </div>
        </div>
      </div>

      {/* Footer Info & Settings */}
      <div className="p-3 border-t border-white/5 bg-[#0e1017]">
        <button
          onClick={onOpenSettings}
          className="w-full flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium text-slate-300 hover:bg-white/5 transition-all"
        >
          <div className="flex items-center space-x-2.5">
            <Settings className="w-4 h-4 text-slate-400" />
            <span>Settings & OCR Engine</span>
          </div>
          <ChevronRight className="w-3.5 h-3.5 text-slate-500" />
        </button>
      </div>
    </aside>
  );
};
