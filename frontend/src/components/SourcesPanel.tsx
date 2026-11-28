import React, { useState } from 'react';
import {
  FileText, Plus, X, Globe, Zap, ArrowRight, CheckCircle,
  Clock, AlertCircle, Trash2, RefreshCw, ExternalLink, ChevronDown,
  PanelLeftClose, PanelLeft, FileUp, Sparkles, BookOpen
} from 'lucide-react';
import { DocumentItem, CitationItem } from '../types';

interface SourcesPanelProps {
  documents: DocumentItem[];
  selectedCitation: CitationItem | null;
  onSelectCitation: (citation: CitationItem | null) => void;
  onOpenPageViewer: (docId: string, pageNumber: number) => void;
  onDeleteDocument: (id: string) => void;
  onReprocessDocument: (id: string) => void;
  onAddSourcesClick: () => void;
  onCreateNoteClick?: () => void;
  isCollapsed?: boolean;
  onToggleCollapse?: () => void;
}

export const SourcesPanel: React.FC<SourcesPanelProps> = ({
  documents,
  selectedCitation,
  onSelectCitation,
  onOpenPageViewer,
  onDeleteDocument,
  onReprocessDocument,
  onAddSourcesClick,
  onCreateNoteClick,
  isCollapsed = false,
  onToggleCollapse
}) => {
  const [showPromo, setShowPromo] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [researchMode, setResearchMode] = useState('Fast Research');
  const [sourceType, setSourceType] = useState('Web');
  const [isWebDropdownOpen, setIsWebDropdownOpen] = useState(false);
  const [isResearchDropdownOpen, setIsResearchDropdownOpen] = useState(false);

  const formatSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  const handleWebSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!searchQuery.trim()) return;
    alert(`Web search for "${searchQuery}" (${researchMode}). Use '+ Add sources' to upload documents or research URLs locally.`);
    setSearchQuery('');
  };

  if (isCollapsed) {
    return (
      <div className="w-12 bg-[#ffffff] dark:bg-[#13151f] border-r border-[#e0e0e0] dark:border-[#262837] flex flex-col items-center py-4 space-y-4 transition-colors">
        <button
          onClick={onToggleCollapse}
          title="Expand Sources"
          className="p-2 rounded-full hover:bg-[#f1f3f4] dark:hover:bg-[#1e2130] text-[#5f6368] dark:text-[#94a3b8] transition"
        >
          <PanelLeft className="w-5 h-5" />
        </button>
        <button
          onClick={onAddSourcesClick}
          title="Add sources"
          className="p-2 rounded-full bg-[#e8f0fe] dark:bg-[#25324d] text-[#1a73e8] dark:text-[#60a5fa] hover:bg-[#d2e3fc] dark:hover:bg-[#2e3e60] transition"
        >
          <Plus className="w-4 h-4" />
        </button>
      </div>
    );
  }

  return (
    <aside className="w-[320px] bg-[#ffffff] dark:bg-[#13151f] border-r border-[#e0e0e0] dark:border-[#262837] flex flex-col h-[calc(100vh-56px)] select-none overflow-hidden transition-colors">
      {/* Top Header */}
      <div className="px-5 pt-4 pb-3 flex items-center justify-between">
        <h2 className="text-[15px] font-semibold text-[#1f1f1f] dark:text-[#f1f3f4] tracking-tight">
          Sources
        </h2>
        {onToggleCollapse && (
          <button
            onClick={onToggleCollapse}
            title="Collapse sources panel"
            className="p-1 rounded-md text-[#5f6368] dark:text-[#94a3b8] hover:bg-[#f1f3f4] dark:hover:bg-[#1e2130] hover:text-[#1f1f1f] dark:hover:text-white transition"
          >
            <PanelLeftClose className="w-4 h-4" />
          </button>
        )}
      </div>

      <div className="flex-1 overflow-y-auto px-4 space-y-3.5 pb-4">
        {/* Meet the new notes! Promo Card */}
        {showPromo && (
          <div className="relative bg-[#edf2fc] dark:bg-[#1a2238] rounded-2xl p-3.5 text-xs text-[#1f1f1f] dark:text-[#e2e8f0] border border-[#d2e3fc]/60 dark:border-[#2a3a60] shadow-sm transition-all">
            <button
              onClick={() => setShowPromo(false)}
              className="absolute right-2.5 top-2.5 p-1 rounded-full text-[#5f6368] dark:text-[#94a3b8] hover:bg-black/5 dark:hover:bg-white/10 hover:text-[#1f1f1f] dark:hover:text-white"
              title="Dismiss"
            >
              <X className="w-3.5 h-3.5" />
            </button>
            <div className="flex items-start gap-2.5 pr-4">
              <span className="text-base select-none mt-0.5">📝</span>
              <div>
                <p className="font-semibold text-[#1f1f1f] dark:text-white text-[13px] leading-tight">
                  Meet the new notes!
                </p>
                <p className="text-[#444746] dark:text-[#94a3b8] text-[11px] leading-relaxed mt-1">
                  Notes now live with your sources. You can chat, cite, and generate from them
                </p>
              </div>
            </div>
          </div>
        )}

        {/* Action Buttons: Add sources & Create note */}
        <div className="flex items-center gap-2">
          <button
            onClick={onAddSourcesClick}
            className="flex-1 flex items-center justify-center gap-1.5 py-2 px-3 rounded-full bg-[#ffffff] dark:bg-[#1a1c29] hover:bg-[#f8f9fa] dark:hover:bg-[#222538] border border-[#dadce0] dark:border-[#2e3247] text-xs font-medium text-[#1f1f1f] dark:text-[#e2e8f0] shadow-sm active:scale-[0.99] transition-all"
          >
            <Plus className="w-3.5 h-3.5 text-[#1a73e8]" />
            <span>Add sources</span>
          </button>
          <button
            onClick={onCreateNoteClick || onAddSourcesClick}
            className="flex-1 flex items-center justify-center gap-1.5 py-2 px-3 rounded-full bg-[#ffffff] dark:bg-[#1a1c29] hover:bg-[#f8f9fa] dark:hover:bg-[#222538] border border-[#dadce0] dark:border-[#2e3247] text-xs font-medium text-[#1f1f1f] dark:text-[#e2e8f0] shadow-sm active:scale-[0.99] transition-all"
          >
            <Plus className="w-3.5 h-3.5 text-[#1a73e8]" />
            <span>Create note</span>
          </button>
        </div>

        {/* Search the web for new sources section */}
        <div className="bg-[#f0f4f9] dark:bg-[#181a26] rounded-2xl p-3 space-y-2 border border-[#e0e3e7] dark:border-[#2e3247]">
          <p className="text-[11px] font-medium text-[#444746] dark:text-[#94a3b8]">
            Search the web for new sources
          </p>
          <form onSubmit={handleWebSearchSubmit} className="flex items-center gap-1.5">
            {/* Web dropdown pill */}
            <div className="relative">
              <button
                type="button"
                onClick={() => { setIsWebDropdownOpen(!isWebDropdownOpen); setIsResearchDropdownOpen(false); }}
                className="flex items-center gap-1 px-2.5 py-1 rounded-full bg-white dark:bg-[#222538] text-[11px] font-medium text-[#3c4043] dark:text-[#e2e8f0] border border-[#dadce0] dark:border-[#383d57] hover:bg-[#f8f9fa] dark:hover:bg-[#282b40] shadow-2xs"
              >
                <Globe className="w-3 h-3 text-[#1a73e8]" />
                <span>{sourceType}</span>
                <ChevronDown className="w-2.5 h-2.5 text-[#5f6368] dark:text-[#94a3b8]" />
              </button>
              {isWebDropdownOpen && (
                <div className="absolute left-0 top-8 z-30 w-28 bg-white dark:bg-[#222538] border border-[#dadce0] dark:border-[#383d57] rounded-xl shadow-lg py-1 text-xs">
                  <button
                    type="button"
                    onClick={() => { setSourceType('Web'); setIsWebDropdownOpen(false); }}
                    className="w-full text-left px-3 py-1.5 hover:bg-[#f1f3f4] dark:hover:bg-[#2c3048] text-[#1f1f1f] dark:text-[#e2e8f0]"
                  >
                    Web
                  </button>
                  <button
                    type="button"
                    onClick={() => { setSourceType('Local'); setIsWebDropdownOpen(false); }}
                    className="w-full text-left px-3 py-1.5 hover:bg-[#f1f3f4] dark:hover:bg-[#2c3048] text-[#1f1f1f] dark:text-[#e2e8f0]"
                  >
                    Local Files
                  </button>
                </div>
              )}
            </div>

            {/* Fast Research dropdown pill */}
            <div className="relative">
              <button
                type="button"
                onClick={() => { setIsResearchDropdownOpen(!isResearchDropdownOpen); setIsWebDropdownOpen(false); }}
                className="flex items-center gap-1 px-2.5 py-1 rounded-full bg-white dark:bg-[#222538] text-[11px] font-medium text-[#3c4043] dark:text-[#e2e8f0] border border-[#dadce0] dark:border-[#383d57] hover:bg-[#f8f9fa] dark:hover:bg-[#282b40] shadow-2xs"
              >
                <Zap className="w-3 h-3 text-amber-500" />
                <span>{researchMode}</span>
                <ChevronDown className="w-2.5 h-2.5 text-[#5f6368] dark:text-[#94a3b8]" />
              </button>
              {isResearchDropdownOpen && (
                <div className="absolute left-0 top-8 z-30 w-32 bg-white dark:bg-[#222538] border border-[#dadce0] dark:border-[#383d57] rounded-xl shadow-lg py-1 text-xs">
                  <button
                    type="button"
                    onClick={() => { setResearchMode('Fast Research'); setIsResearchDropdownOpen(false); }}
                    className="w-full text-left px-3 py-1.5 hover:bg-[#f1f3f4] dark:hover:bg-[#2c3048] text-[#1f1f1f] dark:text-[#e2e8f0]"
                  >
                    Fast Research
                  </button>
                  <button
                    type="button"
                    onClick={() => { setResearchMode('Deep Research'); setIsResearchDropdownOpen(false); }}
                    className="w-full text-left px-3 py-1.5 hover:bg-[#f1f3f4] dark:hover:bg-[#2c3048] text-[#1f1f1f] dark:text-[#e2e8f0]"
                  >
                    Deep Research
                  </button>
                </div>
              )}
            </div>

            {/* Submit Arrow */}
            <button
              type="submit"
              className="ml-auto w-7 h-7 rounded-full bg-[#1a73e8] text-white flex items-center justify-center hover:bg-[#1557b0] transition shadow-xs"
              title="Search"
            >
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </form>
        </div>

        {/* Selected Citation Banner if clicked from conversation */}
        {selectedCitation && (
          <div className="p-3 bg-[#e8f0fe] dark:bg-[#1e293b] rounded-xl border border-[#c2e7ff] dark:border-[#334155] text-xs">
            <div className="flex items-center justify-between mb-1">
              <span className="font-semibold text-[#1a73e8] dark:text-[#60a5fa] flex items-center gap-1">
                <span className="w-4 h-4 rounded-full bg-[#1a73e8] text-white text-[10px] flex items-center justify-center font-bold">
                  {selectedCitation.citation_index}
                </span>
                Active Citation
              </span>
              <button
                onClick={() => onSelectCitation(null)}
                className="text-[10px] text-[#5f6368] dark:text-[#94a3b8] hover:text-[#1f1f1f] dark:hover:text-white"
              >
                Clear
              </button>
            </div>
            <p className="font-medium text-[#1f1f1f] dark:text-white truncate">{selectedCitation.filename}</p>
            <p className="text-[11px] text-[#1a73e8] dark:text-[#60a5fa] font-medium">Page {selectedCitation.page_number}</p>
            <p className="text-[11px] text-[#444746] dark:text-[#cbd5e1] italic line-clamp-2 mt-1 bg-white/70 dark:bg-[#0e1017]/70 p-1.5 rounded border border-[#dadce0] dark:border-[#334155]">
              "{selectedCitation.snippet}"
            </p>
            <button
              onClick={() => onOpenPageViewer(selectedCitation.document_id, selectedCitation.page_number)}
              className="w-full mt-2 py-1 px-2 rounded-lg bg-[#1a73e8] hover:bg-[#1557b0] text-white text-[11px] font-medium flex items-center justify-center gap-1 transition"
            >
              <span>Inspect Page {selectedCitation.page_number}</span>
              <ExternalLink className="w-3 h-3" />
            </button>
          </div>
        )}

        {/* Sources List / Empty State */}
        {documents.length === 0 ? (
          <div className="py-12 flex flex-col items-center justify-center text-center space-y-2.5 px-3">
            <div className="w-10 h-10 rounded-full bg-[#f1f3f4] dark:bg-[#1a1c29] flex items-center justify-center text-[#5f6368] dark:text-[#94a3b8]">
              <FileText className="w-5 h-5 text-[#70757a] dark:text-[#64748b]" />
            </div>
            <p className="text-xs font-medium text-[#1f1f1f] dark:text-[#f1f3f4]">
              Saved sources will appear here
            </p>
            <p className="text-[11px] text-[#5f6368] dark:text-[#94a3b8] leading-relaxed max-w-[210px]">
              Add files, websites, or more. Then ask questions or create things based on these sources.
            </p>
            <p className="text-[11px] text-[#5f6368] dark:text-[#94a3b8] pt-1">
              Drop files here or{' '}
              <button
                onClick={onAddSourcesClick}
                className="text-[#1a73e8] dark:text-[#60a5fa] underline hover:text-[#1557b0] font-medium"
              >
                add a source
              </button>
            </p>
          </div>
        ) : (
          <div className="space-y-2 pt-1">
            <p className="text-[11px] font-semibold text-[#5f6368] dark:text-[#94a3b8] uppercase tracking-wider px-1">
              Documents ({documents.length})
            </p>
            {documents.map((doc) => {
              const isProcessing = doc.processing_status === 'processing' || doc.processing_status === 'pending';
              const isFailed = doc.processing_status === 'failed';

              return (
                <div
                  key={doc.id}
                  className="group p-2.5 rounded-xl bg-[#f8f9fa] dark:bg-[#181a26] hover:bg-[#f1f3f4] dark:hover:bg-[#1f2233] border border-[#e0e3e7] dark:border-[#2e3247] hover:border-[#dadce0] dark:hover:border-[#383d57] transition-all text-xs"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-start gap-2.5 truncate">
                      <div className="p-1.5 rounded-lg bg-white dark:bg-[#222538] border border-[#dadce0] dark:border-[#383d57] text-[#1a73e8] dark:text-[#60a5fa] flex-shrink-0 mt-0.5">
                        <FileText className="w-4 h-4 text-[#1a73e8] dark:text-[#60a5fa]" />
                      </div>
                      <div className="truncate">
                        <p className="font-medium text-[#1f1f1f] dark:text-[#f1f3f4] truncate text-xs" title={doc.filename}>
                          {doc.filename}
                        </p>
                        <p className="text-[10px] text-[#5f6368] dark:text-[#94a3b8] mt-0.5">
                          {formatSize(doc.file_size)} • {doc.page_count} page{doc.page_count === 1 ? '' : 's'}
                        </p>
                      </div>
                    </div>

                    {/* Status Badge */}
                    <div>
                      {isProcessing && (
                        <span className="flex items-center text-[10px] text-amber-700 dark:text-amber-300 bg-amber-50 dark:bg-amber-950/40 px-1.5 py-0.5 rounded border border-amber-200 dark:border-amber-800/40">
                          <Clock className="w-3 h-3 mr-1 animate-pulse" />
                          Indexing
                        </span>
                      )}
                      {isFailed && (
                        <span className="flex items-center text-[10px] text-rose-700 dark:text-rose-300 bg-rose-50 dark:bg-rose-950/40 px-1.5 py-0.5 rounded border border-rose-200 dark:border-rose-800/40">
                          <AlertCircle className="w-3 h-3 mr-1" />
                          Failed
                        </span>
                      )}
                      {doc.processing_status === 'completed' && (
                        <span className="flex items-center text-[10px] text-emerald-700 dark:text-emerald-300 bg-emerald-50 dark:bg-emerald-950/40 px-1.5 py-0.5 rounded border border-emerald-200 dark:border-emerald-800/40 font-medium">
                          <CheckCircle className="w-3 h-3 mr-1" />
                          Ready
                        </span>
                      )}
                    </div>
                  </div>

                  {/* Actions */}
                  <div className="mt-2 pt-1.5 border-t border-[#e0e0e0]/70 dark:border-[#2e3247] flex items-center justify-between text-[11px] text-[#5f6368] dark:text-[#94a3b8]">
                    <button
                      onClick={() => onOpenPageViewer(doc.id, 1)}
                      className="hover:text-[#1a73e8] dark:hover:text-[#60a5fa] flex items-center gap-1 font-medium transition"
                    >
                      <span>Preview</span>
                      <ExternalLink className="w-3 h-3" />
                    </button>
                    <div className="flex items-center gap-1.5">
                      <button
                        onClick={() => onReprocessDocument(doc.id)}
                        title="Reprocess with local OCR"
                        className="p-1 rounded hover:bg-white dark:hover:bg-[#222538] hover:text-[#1a73e8] dark:hover:text-[#60a5fa] transition"
                      >
                        <RefreshCw className="w-3 h-3" />
                      </button>
                      <button
                        onClick={() => onDeleteDocument(doc.id)}
                        title="Delete document"
                        className="p-1 rounded hover:bg-white dark:hover:bg-[#222538] hover:text-rose-600 dark:hover:text-rose-400 transition"
                      >
                        <Trash2 className="w-3 h-3" />
                      </button>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </aside>
  );
};