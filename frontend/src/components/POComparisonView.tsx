import React, { useState, useRef, useEffect } from 'react';
import {
  Upload, FileText, AlertTriangle,
  Download, FileSpreadsheet, FileJson, ChevronDown, ChevronUp,
  RefreshCw, ArrowRight, Eye, AlertOctagon, Sparkles, ArrowUp, Copy, Check, MessageSquare, Trash2,
  ClipboardCheck, ShieldAlert, Scale, Layers
} from 'lucide-react';
import {
  POComparisonReport,
  ItemComparisonResult,
  StructuredComparisonRow,
  ContractualDifferenceEntry,
} from '../types';
import { api } from '../services/api';

type ReportSectionTab =
  | 'FULL_REPORT'
  | 'SEC1_TECH'
  | 'SEC2_COMM'
  | 'SEC3_CONTRACT'
  | 'SEC4_UNVERIFIED'
  | 'SEC5_STATUS'
  | 'ITEM_MATRIX';

interface POChatMessage {
  role: 'user' | 'assistant';
  content: string;
  groundedInReport?: boolean;
  modelName?: string;
}

export const POComparisonView: React.FC = () => {
  const [reqFile, setReqFile] = useState<File | null>(null);
  const [poFile, setPoFile] = useState<File | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [report, setReport] = useState<POComparisonReport | null>(null);
  const [activeTab, setActiveTab] = useState<ReportSectionTab>('FULL_REPORT');
  const [statusFilter, setStatusFilter] = useState<'ALL' | 'MISMATCH' | 'MISSING_EXTRA' | 'REVIEW'>('ALL');
  const [expandedItems, setExpandedItems] = useState<Record<string, boolean>>({});
  const [expandedEvidence, setExpandedEvidence] = useState<Record<string, boolean>>({});

  // PO Comparison Chat state
  const [chatMessages, setChatMessages] = useState<POChatMessage[]>([]);
  const [chatInput, setChatInput] = useState('');
  const [isChatLoading, setIsChatLoading] = useState(false);
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null);
  const chatEndRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (chatMessages.length > 0) {
      chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [chatMessages, isChatLoading]);

  const toggleItemExpand = (itemId: string) => {
    setExpandedItems(prev => ({ ...prev, [itemId]: !prev[itemId] }));
  };

  const handleCompare = async () => {
    if (!reqFile || !poFile) {
      setError('Please upload both a Reference / Requirement / Offer document and a Purchase Order.');
      return;
    }
    setError(null);
    setIsLoading(true);
    try {
      const res = await api.comparePOFiles(reqFile, poFile);
      setReport(res);
      setActiveTab('FULL_REPORT');
      const allExp: Record<string, boolean> = {};
      res.items.forEach((it: ItemComparisonResult) => { allExp[it.item_id] = true; });
      setExpandedItems(allExp);
    } catch (err: any) {
      setError(err.message || 'Comparison failed. Ensure documents are valid.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleSendPOChat = async (questionOverride?: string) => {
    const text = (questionOverride ?? chatInput).trim();
    if (!text || isChatLoading) return;

    const userMsg: POChatMessage = { role: 'user', content: text };
    setChatMessages(prev => [...prev, userMsg]);
    if (!questionOverride) setChatInput('');
    setIsChatLoading(true);

    try {
      const res = await api.chatPOComparison({
        message: text,
        comparison_id: report?.comparison_id,
        history: chatMessages.slice(-8).map(m => ({ role: m.role, content: m.content })),
        report_context: report || undefined,
      });
      setChatMessages(prev => [
        ...prev,
        {
          role: 'assistant',
          content: res.answer,
          groundedInReport: res.grounded_in_report,
          modelName: res.model_name,
        },
      ]);
    } catch (err: any) {
      setChatMessages(prev => [
        ...prev,
        {
          role: 'assistant',
          content: `Error: ${err.message || 'Failed to get response from local AI.'}`,
          groundedInReport: false,
        },
      ]);
    } finally {
      setIsChatLoading(false);
    }
  };

  const handleCopyChat = (text: string, idx: number) => {
    navigator.clipboard.writeText(text);
    setCopiedIdx(idx);
    setTimeout(() => setCopiedIdx(null), 1500);
  };

  const toggleEvidence = (rowKey: string) => {
    setExpandedEvidence(prev => ({ ...prev, [rowKey]: !prev[rowKey] }));
  };

  const getStatusBadgeStyle = (status: string) => {
    const st = (status || '').toUpperCase();
    if (st === 'MATCH' || st === 'RELATED') {
      return 'bg-emerald-100 text-emerald-800 border-emerald-300 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800';
    }
    if (st === 'MISMATCH' || st === 'MISSING' || st === 'EXTRA' || st === 'MISSING IN PO' || st === 'EXTRA IN PO') {
      return 'bg-rose-100 text-rose-800 border-rose-300 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800';
    }
    if (st === 'REVIEW' || st === 'NEEDS REVIEW' || st === 'NEEDS_REVIEW' || st === 'NEEDS MANUAL REVIEW' || st === 'NOT AVAILABLE') {
      return 'bg-amber-100 text-amber-800 border-amber-300 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800';
    }
    if (st === 'NOT_SPECIFIED' || st === 'NOT SPECIFIED') {
      return 'bg-blue-100 text-blue-800 border-blue-300 dark:bg-blue-950/60 dark:text-blue-300 dark:border-blue-800';
    }
    return 'bg-slate-100 text-slate-700 border-slate-300 dark:bg-slate-800/70 dark:text-slate-300 dark:border-slate-700';
  };

  const filteredItems = report?.items.filter(it => {
    if (statusFilter === 'ALL') return true;
    if (statusFilter === 'MISMATCH') return it.overall_status === 'MISMATCH';
    if (statusFilter === 'MISSING_EXTRA') return it.overall_status === 'MISSING IN PO' || it.overall_status === 'EXTRA IN PO';
    if (statusFilter === 'REVIEW') return it.manual_review_required;
    return true;
  }) || [];

  const quickPrompts = report
    ? [
        'Summarize commercial and technical mismatches',
        'Which items or documents require verification?',
        'Explain contractual clause differences',
      ]
    : [
        'What fields are compared between Quotation/RD and PO?',
        'How does local on-device verification work?',
      ];

  const sr = report?.structured_report;

  const renderComparisonTable = (
    sectionNumber: string,
    sectionTitle: string,
    sectionSubtitle: string,
    rows: StructuredComparisonRow[],
    resultHeaderLabel: 'Result' | 'Finding',
    docALabel: string,
    docBLabel: string,
  ) => (
    <section className="bg-white dark:bg-[#161824] border border-[#e0e0e0] dark:border-[#262837] rounded-2xl overflow-hidden shadow-2xs">
      <div className="px-5 py-3.5 bg-[#f8f9fa] dark:bg-[#131522] border-b border-[#e0e0e0] dark:border-[#262837] flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold text-[#1f1f1f] dark:text-[#f1f3f4]">
            Section {sectionNumber} — {sectionTitle}
          </h2>
          <p className="text-[11px] text-[#5f6368] dark:text-[#94a3b8] mt-0.5">{sectionSubtitle}</p>
        </div>
        <span className="text-[11px] font-medium px-2.5 py-0.5 rounded-full bg-[#e8f0fe] dark:bg-[#1f293d] text-[#1a73e8] dark:text-[#60a5fa] self-start sm:self-auto">
          {rows.length} {rows.length === 1 ? 'item' : 'items'}
        </span>
      </div>

      {rows.length === 0 ? (
        <div className="p-6 text-center text-xs text-[#5f6368] dark:text-[#94a3b8]">
          No structured comparison items discovered in this section.
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="bg-[#fafafa] dark:bg-[#181a28] border-b border-[#e0e0e0] dark:border-[#262837] text-[11px] text-[#5f6368] dark:text-[#94a3b8] uppercase font-semibold">
                <th className="py-2.5 px-4 w-48">{resultHeaderLabel === 'Result' ? 'Comparison Field' : 'Field'}</th>
                <th className="py-2.5 px-4 min-w-[200px]">Document A ({docALabel})</th>
                <th className="py-2.5 px-4 min-w-[200px]">Document B ({docBLabel})</th>
                <th className="py-2.5 px-4 w-32">{resultHeaderLabel}</th>
                <th className="py-2.5 px-4 min-w-[240px]">Explanation &amp; Evidence</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#f0f0f0] dark:divide-[#242738]">
              {rows.map((row) => {
                const showEv = !!expandedEvidence[row.row_id];
                return (
                  <React.Fragment key={row.row_id}>
                    <tr className="hover:bg-[#fafafa] dark:hover:bg-[#191b2a] align-top transition">
                      <td className="py-3 px-4 font-semibold text-[#1f1f1f] dark:text-[#f1f3f4]">
                        <div>{row.comparison_field}</div>
                        {row.category && (
                          <span className="inline-block mt-1 text-[10px] font-normal px-1.5 py-0.5 rounded bg-[#f1f3f4] dark:bg-[#222538] text-[#5f6368] dark:text-[#94a3b8]">
                            {row.category}
                          </span>
                        )}
                      </td>
                      <td className="py-3 px-4 text-[#1f1f1f] dark:text-[#e2e8f0] leading-relaxed">
                        <div className="flex items-start justify-between gap-2">
                          <span className="whitespace-pre-wrap">{row.doc_a_value}</span>
                          {row.doc_a_page != null && (
                            <span className="shrink-0 text-[10px] bg-blue-50 dark:bg-blue-950/60 text-blue-600 dark:text-blue-300 px-1.5 py-0.5 rounded border border-blue-200 dark:border-blue-800">
                              p.{row.doc_a_page}
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="py-3 px-4 text-[#1f1f1f] dark:text-[#e2e8f0] leading-relaxed">
                        <div className="flex items-start justify-between gap-2">
                          <span className="whitespace-pre-wrap">{row.doc_b_value}</span>
                          {row.doc_b_page != null && (
                            <span className="shrink-0 text-[10px] bg-purple-50 dark:bg-purple-950/60 text-purple-600 dark:text-purple-300 px-1.5 py-0.5 rounded border border-purple-200 dark:border-purple-800">
                              p.{row.doc_b_page}
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="py-3 px-4">
                        <span className={`inline-block px-2.5 py-0.5 rounded-full text-[10px] font-bold border ${getStatusBadgeStyle(row.status)}`}>
                          {row.status}
                        </span>
                        <div className="text-[10px] text-[#5f6368] dark:text-[#94a3b8] mt-1">
                          {Math.round((row.confidence || 0.9) * 100)}% conf
                        </div>
                      </td>
                      <td className="py-3 px-4 text-[#3c4043] dark:text-[#cbd5e1] leading-relaxed">
                        <p>{row.explanation}</p>
                        {(row.doc_a_source_text || row.doc_b_source_text) && (
                          <button
                            type="button"
                            onClick={() => toggleEvidence(row.row_id)}
                            className="mt-1.5 text-[11px] text-[#1a73e8] dark:text-[#60a5fa] hover:underline inline-flex items-center gap-1"
                          >
                            <Eye className="w-3 h-3" />
                            <span>{showEv ? 'Hide source evidence' : 'Inspect source evidence'}</span>
                          </button>
                        )}
                      </td>
                    </tr>
                    {showEv && (
                      <tr className="bg-[#f8f9fa] dark:bg-[#10121c]">
                        <td colSpan={5} className="px-4 py-3 text-[11px] text-[#5f6368] dark:text-[#94a3b8] space-y-1.5 border-t border-dashed border-[#dadce0] dark:border-[#2e3247]">
                          {row.doc_a_source_text && (
                            <p>
                              <strong className="text-[#1a73e8] dark:text-[#60a5fa]">
                                Document A ({row.doc_a_source_doc}, p.{row.doc_a_page || '-'}):
                              </strong>{' '}
                              "{row.doc_a_source_text}"
                            </p>
                          )}
                          {row.doc_b_source_text && (
                            <p>
                              <strong className="text-purple-600 dark:text-purple-400">
                                Document B ({row.doc_b_source_doc}, p.{row.doc_b_page || '-'}):
                              </strong>{' '}
                              "{row.doc_b_source_text}"
                            </p>
                          )}
                        </td>
                      </tr>
                    )}
                  </React.Fragment>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );

  const renderContractualSection = (clauses: ContractualDifferenceEntry[]) => (
    <section className="bg-white dark:bg-[#161824] border border-[#e0e0e0] dark:border-[#262837] rounded-2xl overflow-hidden shadow-2xs">
      <div className="px-5 py-3.5 bg-[#f8f9fa] dark:bg-[#131522] border-b border-[#e0e0e0] dark:border-[#262837] flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold text-[#1f1f1f] dark:text-[#f1f3f4] flex items-center gap-1.5">
            <Scale className="w-4 h-4 text-[#1a73e8] dark:text-[#60a5fa]" />
            <span>Section 3 — Additional Contractual Differences</span>
          </h2>
          <p className="text-[11px] text-[#5f6368] dark:text-[#94a3b8] mt-0.5">
            Legal, risk, liquidated damages, warranty exclusions, compliance, and termination clauses compared separately from line items.
          </p>
        </div>
        <span className="text-[11px] font-medium px-2.5 py-0.5 rounded-full bg-[#e8f0fe] dark:bg-[#1f293d] text-[#1a73e8] dark:text-[#60a5fa] self-start sm:self-auto">
          {clauses.length} clauses
        </span>
      </div>

      {clauses.length === 0 ? (
        <div className="p-6 text-center text-xs text-[#5f6368] dark:text-[#94a3b8]">
          No material contractual clause differences identified.
        </div>
      ) : (
        <div className="divide-y divide-[#f0f0f0] dark:divide-[#242738]">
          {clauses.map((cl, idx) => {
            const letter = idx < 26 ? String.fromCharCode(65 + idx) : String(idx + 1);
            const showEv = !!expandedEvidence[cl.clause_id];
            return (
              <div key={cl.clause_id} className="p-4 sm:p-5 space-y-3">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <h3 className="text-xs sm:text-sm font-semibold text-[#1f1f1f] dark:text-[#f1f3f4]">
                    {letter}. {cl.clause_title}
                  </h3>
                  <div className="flex items-center gap-2 shrink-0">
                    <span className="text-[10px] text-[#5f6368] dark:text-[#94a3b8]">
                      {Math.round((cl.confidence || 0.9) * 100)}% conf
                    </span>
                    <span className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold border ${getStatusBadgeStyle(cl.finding)}`}>
                      {cl.finding}
                    </span>
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                  <div className="p-3 rounded-xl bg-[#f8f9fa] dark:bg-[#12141e] border border-[#e0e3e7] dark:border-[#262837]">
                    <div className="flex items-center justify-between mb-1">
                      <span className="text-[10px] font-semibold uppercase text-[#1a73e8] dark:text-[#60a5fa]">
                        Document A
                      </span>
                      {cl.doc_a_page != null && (
                        <span className="text-[10px] bg-blue-50 dark:bg-blue-950/60 text-blue-600 dark:text-blue-300 px-1.5 rounded border border-blue-200 dark:border-blue-800">
                          p.{cl.doc_a_page}
                        </span>
                      )}
                    </div>
                    <p className="text-[#1f1f1f] dark:text-[#e2e8f0] leading-relaxed">{cl.doc_a_summary}</p>
                  </div>

                  <div className="p-3 rounded-xl bg-[#f8f9fa] dark:bg-[#12141e] border border-[#e0e3e7] dark:border-[#262837]">
                    <div className="flex items-center justify-between mb-1">
                      <span className="text-[10px] font-semibold uppercase text-purple-600 dark:text-purple-400">
                        Document B
                      </span>
                      {cl.doc_b_page != null && (
                        <span className="text-[10px] bg-purple-50 dark:bg-purple-950/60 text-purple-600 dark:text-purple-300 px-1.5 rounded border border-purple-200 dark:border-purple-800">
                          p.{cl.doc_b_page}
                        </span>
                      )}
                    </div>
                    <p className="text-[#1f1f1f] dark:text-[#e2e8f0] leading-relaxed">{cl.doc_b_summary}</p>
                  </div>
                </div>

                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs">
                  <p className="text-[#3c4043] dark:text-[#cbd5e1]">
                    <strong className="text-[#1f1f1f] dark:text-white">Practical Difference:</strong> {cl.explanation}
                  </p>
                  {(cl.doc_a_source_text || cl.doc_b_source_text) && (
                    <button
                      type="button"
                      onClick={() => toggleEvidence(cl.clause_id)}
                      className="text-[11px] text-[#1a73e8] dark:text-[#60a5fa] hover:underline inline-flex items-center gap-1 shrink-0"
                    >
                      <Eye className="w-3 h-3" />
                      <span>{showEv ? 'Hide verbatim clause' : 'View verbatim clause'}</span>
                    </button>
                  )}
                </div>

                {showEv && (
                  <div className="p-3 rounded-xl bg-[#fafafa] dark:bg-[#0f111a] border border-dashed border-[#dadce0] dark:border-[#2e3247] text-[11px] space-y-1.5 text-[#5f6368] dark:text-[#94a3b8]">
                    {cl.doc_a_source_text && (
                      <p>
                        <strong className="text-[#1a73e8] dark:text-[#60a5fa]">Doc A ({cl.doc_a_source_doc}, p.{cl.doc_a_page || '-'}):</strong>{' '}
                        "{cl.doc_a_source_text}"
                      </p>
                    )}
                    {cl.doc_b_source_text && (
                      <p>
                        <strong className="text-purple-600 dark:text-purple-400">Doc B ({cl.doc_b_source_doc}, p.{cl.doc_b_page || '-'}):</strong>{' '}
                        "{cl.doc_b_source_text}"
                      </p>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </section>
  );

  return (
    <div className="flex-1 flex flex-col h-full bg-[#f8f9fa] dark:bg-[#0f111a] text-[#1f1f1f] dark:text-[#f1f3f4] overflow-hidden">
      {/* Main Scrollable Content */}
      <div className="flex-1 overflow-y-auto">
        <div className="max-w-6xl w-full mx-auto p-4 sm:p-6 space-y-6">
          {/* Module Title Header */}
          <div>
            <h1 className="text-2xl font-normal tracking-tight text-[#1f1f1f] dark:text-[#f1f3f4] flex items-center gap-2">
              <span>Purchase Order Comparison</span>
              <span className="text-xs font-semibold px-2 py-0.5 rounded-full bg-blue-100 dark:bg-blue-950/60 text-blue-700 dark:text-blue-300 border border-blue-200 dark:border-blue-800">
                Procurement Intelligence
              </span>
            </h1>
            <p className="text-xs text-[#5f6368] dark:text-[#94a3b8] mt-1">
              Upload any Quotation / Offer / Requirement Document alongside a Purchase Order for local, evidence-backed technical, commercial, and contractual verification.
            </p>
          </div>

          {/* 1. Document Upload Cards */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="bg-white dark:bg-[#161824] border border-[#e0e0e0] dark:border-[#262837] rounded-2xl p-5 shadow-xs flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between mb-3">
                  <span className="text-xs font-bold uppercase tracking-wider text-[#1a73e8] dark:text-[#60a5fa] flex items-center gap-1.5">
                    <FileText className="w-4 h-4" /> Document A — Offer / Requirement
                  </span>
                  <span className="text-[11px] text-[#5f6368] dark:text-[#94a3b8]">Baseline Document</span>
                </div>
                <p className="text-xs text-[#5f6368] dark:text-[#94a3b8] mb-4">
                  Vendor quotation, final offer, internal requirement document, tender spec, or bill of materials.
                </p>

                <label className="border-2 border-dashed border-[#dadce0] dark:border-[#2e3247] hover:border-[#1a73e8] dark:hover:border-[#60a5fa] rounded-xl p-4 flex flex-col items-center justify-center cursor-pointer transition bg-[#fafafa] dark:bg-[#12131d]">
                  <Upload className="w-6 h-6 text-[#5f6368] dark:text-[#94a3b8] mb-2" />
                  <span className="text-xs font-medium text-[#1f1f1f] dark:text-[#e2e8f0]">
                    {reqFile ? reqFile.name : 'Choose Document A'}
                  </span>
                  <span className="text-[10px] text-[#5f6368] dark:text-[#94a3b8] mt-1">
                    PDF (Scanned/Text), DOCX, PNG, JPG, TIFF
                  </span>
                  <input
                    type="file"
                    accept=".pdf,.docx,.png,.jpg,.jpeg,.tiff,.tif"
                    onChange={(e) => e.target.files && setReqFile(e.target.files[0])}
                    className="hidden"
                  />
                </label>
              </div>
              {reqFile && (
                <div className="mt-3 flex items-center justify-between text-xs text-emerald-700 dark:text-emerald-400 bg-emerald-50 dark:bg-emerald-950/30 px-3 py-1.5 rounded-lg border border-emerald-200 dark:border-emerald-800/40">
                  <span className="truncate">✓ {reqFile.name} ({(reqFile.size / 1024).toFixed(1)} KB)</span>
                  <button onClick={() => setReqFile(null)} className="hover:underline font-bold ml-2">✕</button>
                </div>
              )}
            </div>

            <div className="bg-white dark:bg-[#161824] border border-[#e0e0e0] dark:border-[#262837] rounded-2xl p-5 shadow-xs flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between mb-3">
                  <span className="text-xs font-bold uppercase tracking-wider text-purple-600 dark:text-purple-400 flex items-center gap-1.5">
                    <FileText className="w-4 h-4" /> Document B — Purchase Order
                  </span>
                  <span className="text-[11px] text-[#5f6368] dark:text-[#94a3b8]">Target Document</span>
                </div>
                <p className="text-xs text-[#5f6368] dark:text-[#94a3b8] mb-4">
                  Purchase order, order confirmation, proforma invoice, contract, or scanned document.
                </p>

                <label className="border-2 border-dashed border-[#dadce0] dark:border-[#2e3247] hover:border-purple-500 dark:hover:border-purple-400 rounded-xl p-4 flex flex-col items-center justify-center cursor-pointer transition bg-[#fafafa] dark:bg-[#12131d]">
                  <Upload className="w-6 h-6 text-[#5f6368] dark:text-[#94a3b8] mb-2" />
                  <span className="text-xs font-medium text-[#1f1f1f] dark:text-[#e2e8f0]">
                    {poFile ? poFile.name : 'Choose Document B'}
                  </span>
                  <span className="text-[10px] text-[#5f6368] dark:text-[#94a3b8] mt-1">
                    PDF (Scanned/Text), DOCX, Mobile Photo, JPG, PNG
                  </span>
                  <input
                    type="file"
                    accept=".pdf,.docx,.png,.jpg,.jpeg,.tiff,.tif"
                    onChange={(e) => e.target.files && setPoFile(e.target.files[0])}
                    className="hidden"
                  />
                </label>
              </div>
              {poFile && (
                <div className="mt-3 flex items-center justify-between text-xs text-purple-700 dark:text-purple-400 bg-purple-50 dark:bg-purple-950/30 px-3 py-1.5 rounded-lg border border-purple-200 dark:border-purple-800/40">
                  <span className="truncate">✓ {poFile.name} ({(poFile.size / 1024).toFixed(1)} KB)</span>
                  <button onClick={() => setPoFile(null)} className="hover:underline font-bold ml-2">✕</button>
                </div>
              )}
            </div>
          </div>

          {/* Action Row */}
          <div className="flex flex-col sm:flex-row items-center justify-between gap-3">
            <div className="text-xs text-[#5f6368] dark:text-[#94a3b8] flex items-center gap-1.5">
              <span className="inline-block w-2 h-2 rounded-full bg-emerald-500"></span>
              <span>LOCAL PROCESSING — PaddleOCR &amp; Llama 3.2 3B stay strictly on-device.</span>
            </div>

            <button
              onClick={handleCompare}
              disabled={isLoading || !reqFile || !poFile}
              className={`px-6 py-2.5 rounded-full text-xs font-semibold flex items-center gap-2 shadow-sm transition active:scale-[0.98] ${
                isLoading || !reqFile || !poFile
                  ? 'bg-[#e0e0e0] dark:bg-[#262837] text-[#9aa0a6] cursor-not-allowed'
                  : 'bg-[#1a73e8] hover:bg-[#1557b0] text-white'
              }`}
            >
              {isLoading ? (
                <>
                  <RefreshCw className="w-4 h-4 animate-spin" />
                  <span>Analyzing Documents On-Device...</span>
                </>
              ) : (
                <>
                  <span>Compare Documents</span>
                  <ArrowRight className="w-4 h-4" />
                </>
              )}
            </button>
          </div>

          {error && (
            <div className="p-4 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-300 text-xs flex items-center gap-2">
              <AlertOctagon className="w-4 h-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {/* 2. Executive Comparison Report */}
          {report && (
            <div className="space-y-5 pt-2">
              {/* Report Header Banner & Document Metadata */}
              <div className="bg-white dark:bg-[#161824] border border-[#e0e0e0] dark:border-[#262837] rounded-2xl p-5 shadow-2xs space-y-4">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-[#f1f3f4] dark:border-[#222538] pb-3">
                  <div>
                    <div className="flex items-center gap-2 text-[11px] font-semibold text-emerald-700 dark:text-emerald-400">
                      <ClipboardCheck className="w-3.5 h-3.5" />
                      <span>{sr?.status_banner || 'Documents received — Initial comparison completed'}</span>
                    </div>
                    <h2 className="text-base sm:text-lg font-semibold text-[#1f1f1f] dark:text-[#f1f3f4] mt-0.5">
                      {sr?.title || 'Purchase Order Comparison Report'}
                    </h2>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <span className={`px-3 py-1 rounded-full text-xs font-bold border ${getStatusBadgeStyle(report.overall_status)}`}>
                      {report.overall_status}
                    </span>
                    <code className="bg-[#f1f3f4] dark:bg-[#222538] px-2 py-0.5 rounded text-[11px]">
                      {report.comparison_id}
                    </code>
                  </div>
                </div>

                {/* Metadata Grid: Document A & Document B */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                  <div className="p-3.5 rounded-xl bg-[#f8f9fa] dark:bg-[#12141e] border border-[#e0e3e7] dark:border-[#262837] space-y-1.5">
                    <div className="flex items-center justify-between">
                      <span className="text-[10px] font-bold uppercase tracking-wider text-[#1a73e8] dark:text-[#60a5fa]">
                        Document A ({sr?.document_a.upload_label || report.doc1_classification?.upload_label || 'Upload A'})
                      </span>
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-blue-100 dark:bg-blue-950/60 text-blue-700 dark:text-blue-300 border border-blue-200 dark:border-blue-800">
                        {sr?.document_a.detected_type || report.doc1_classification?.detected_type || 'Reference Document'} · {Math.round(((sr?.document_a.classification_confidence ?? report.doc1_classification?.confidence) || 0.9) * 100)}%
                      </span>
                    </div>
                    <p className="font-semibold text-[#1f1f1f] dark:text-[#f1f3f4] truncate">
                      {sr?.document_a.document_name || report.requirement_doc_name}
                    </p>
                    <div className="grid grid-cols-3 gap-2 text-[11px] text-[#5f6368] dark:text-[#94a3b8] pt-1 border-t border-[#e8eaed] dark:border-[#222538]">
                      <div><span className="block text-[10px] opacity-75">Doc No</span><strong className="text-[#1f1f1f] dark:text-[#e2e8f0]">{sr?.document_a.document_number || 'Not available'}</strong></div>
                      <div><span className="block text-[10px] opacity-75">Date</span><strong className="text-[#1f1f1f] dark:text-[#e2e8f0]">{sr?.document_a.document_date || 'Not available'}</strong></div>
                      <div><span className="block text-[10px] opacity-75">Pages</span><strong className="text-[#1f1f1f] dark:text-[#e2e8f0]">{sr?.document_a.page_count ?? 'N/A'}</strong></div>
                    </div>
                    {sr?.document_a.requires_confirmation && (
                      <p className="text-[11px] text-amber-600 dark:text-amber-400 flex items-center gap-1 pt-0.5">
                        <AlertTriangle className="w-3 h-3" /> Low role confidence — confirm document type.
                      </p>
                    )}
                  </div>

                  <div className="p-3.5 rounded-xl bg-[#f8f9fa] dark:bg-[#12141e] border border-[#e0e3e7] dark:border-[#262837] space-y-1.5">
                    <div className="flex items-center justify-between">
                      <span className="text-[10px] font-bold uppercase tracking-wider text-purple-600 dark:text-purple-400">
                        Document B ({sr?.document_b.upload_label || report.doc2_classification?.upload_label || 'Upload B'})
                      </span>
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-purple-100 dark:bg-purple-950/60 text-purple-700 dark:text-purple-300 border border-purple-200 dark:border-purple-800">
                        {sr?.document_b.detected_type || report.doc2_classification?.detected_type || 'Purchase Order'} · {Math.round(((sr?.document_b.classification_confidence ?? report.doc2_classification?.confidence) || 0.9) * 100)}%
                      </span>
                    </div>
                    <p className="font-semibold text-[#1f1f1f] dark:text-[#f1f3f4] truncate">
                      {sr?.document_b.document_name || report.po_doc_name}
                    </p>
                    <div className="grid grid-cols-3 gap-2 text-[11px] text-[#5f6368] dark:text-[#94a3b8] pt-1 border-t border-[#e8eaed] dark:border-[#222538]">
                      <div><span className="block text-[10px] opacity-75">Doc No</span><strong className="text-[#1f1f1f] dark:text-[#e2e8f0]">{sr?.document_b.document_number || 'Not available'}</strong></div>
                      <div><span className="block text-[10px] opacity-75">Date</span><strong className="text-[#1f1f1f] dark:text-[#e2e8f0]">{sr?.document_b.document_date || 'Not available'}</strong></div>
                      <div><span className="block text-[10px] opacity-75">Pages</span><strong className="text-[#1f1f1f] dark:text-[#e2e8f0]">{sr?.document_b.page_count ?? 'N/A'}</strong></div>
                    </div>
                    {sr?.document_b.requires_confirmation && (
                      <p className="text-[11px] text-amber-600 dark:text-amber-400 flex items-center gap-1 pt-0.5">
                        <AlertTriangle className="w-3 h-3" /> Low role confidence — confirm document type.
                      </p>
                    )}
                  </div>
                </div>
              </div>

              {/* KPI Summary Strip */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div className="bg-white dark:bg-[#161824] border border-emerald-200 dark:border-emerald-800/60 rounded-2xl p-4 shadow-2xs">
                  <span className="text-[11px] font-medium text-[#5f6368] dark:text-[#94a3b8] block">Matched / Related</span>
                  <span className="text-2xl font-bold text-emerald-600 dark:text-emerald-400 mt-1 block">
                    {(report.status_counts?.MATCH || 0) + (report.status_counts?.RELATED || 0)}
                  </span>
                </div>
                <div className="bg-white dark:bg-[#161824] border border-rose-200 dark:border-rose-800/60 rounded-2xl p-4 shadow-2xs">
                  <span className="text-[11px] font-medium text-[#5f6368] dark:text-[#94a3b8] block">Discrepancies</span>
                  <span className="text-2xl font-bold text-rose-600 dark:text-rose-400 mt-1 block">
                    {(report.status_counts?.MISMATCH || 0) + (report.status_counts?.MISSING || 0)}
                  </span>
                </div>
                <div className="bg-white dark:bg-[#161824] border border-blue-200 dark:border-blue-800/60 rounded-2xl p-4 shadow-2xs">
                  <span className="text-[11px] font-medium text-[#5f6368] dark:text-[#94a3b8] block">Not Specified / Context</span>
                  <span className="text-2xl font-bold text-blue-600 dark:text-blue-400 mt-1 block">
                    {(report.status_counts?.NOT_SPECIFIED || 0) + (report.status_counts?.NOT_COMPARABLE || 0)}
                  </span>
                </div>
                <div className="bg-white dark:bg-[#161824] border border-amber-200 dark:border-amber-800/60 rounded-2xl p-4 shadow-2xs">
                  <span className="text-[11px] font-medium text-[#5f6368] dark:text-[#94a3b8] block">Pending Verification</span>
                  <span className="text-2xl font-bold text-amber-600 dark:text-amber-400 mt-1 block">
                    {sr ? sr.unverified_information.length : report.total_needs_review}
                  </span>
                </div>
              </div>

              {/* Navigation & Export Toolbar */}
              <div className="bg-white dark:bg-[#161824] border border-[#e0e0e0] dark:border-[#262837] rounded-2xl p-3 flex flex-col lg:flex-row lg:items-center justify-between gap-3 shadow-2xs">
                <div className="flex flex-wrap items-center gap-1.5 text-xs">
                  {([
                    ['FULL_REPORT', 'Full 5-Section Report'],
                    ['SEC1_TECH', `1. Technical (${sr?.technical_comparison.length ?? 0})`],
                    ['SEC2_COMM', `2. Commercial (${sr?.commercial_differences.length ?? 0})`],
                    ['SEC3_CONTRACT', `3. Contractual (${sr?.contractual_differences.length ?? 0})`],
                    ['SEC4_UNVERIFIED', `4. Unverified (${sr?.unverified_information.length ?? 0})`],
                    ['SEC5_STATUS', '5. Overall Status'],
                    ['ITEM_MATRIX', `Line Items (${report.items.length})`],
                  ] as [ReportSectionTab, string][]).map(([tabKey, tabLabel]) => (
                    <button
                      key={tabKey}
                      onClick={() => setActiveTab(tabKey)}
                      className={`px-3 py-1.5 rounded-full font-medium transition ${
                        activeTab === tabKey
                          ? 'bg-[#1a73e8] text-white shadow-2xs'
                          : 'text-[#5f6368] dark:text-[#94a3b8] hover:bg-[#f1f3f4] dark:hover:bg-[#222538]'
                      }`}
                    >
                      {tabLabel}
                    </button>
                  ))}
                </div>

                {/* Export Actions */}
                <div className="flex items-center gap-2 shrink-0">
                  <a
                    href={api.getPOExportUrl(report.comparison_id, 'pdf')}
                    download={`PO_Comparison_${report.comparison_id}.pdf`}
                    className="flex items-center gap-1.5 px-3 py-1.5 rounded-full border border-[#dadce0] dark:border-[#2e3247] hover:bg-[#f1f3f4] dark:hover:bg-[#222538] text-xs font-medium text-[#1f1f1f] dark:text-[#f1f3f4] transition"
                    title="Download PDF Report"
                  >
                    <Download className="w-3.5 h-3.5 text-rose-600" />
                    <span>PDF</span>
                  </a>
                  <a
                    href={api.getPOExportUrl(report.comparison_id, 'csv')}
                    download={`PO_Comparison_${report.comparison_id}.csv`}
                    className="flex items-center gap-1.5 px-3 py-1.5 rounded-full border border-[#dadce0] dark:border-[#2e3247] hover:bg-[#f1f3f4] dark:hover:bg-[#222538] text-xs font-medium text-[#1f1f1f] dark:text-[#f1f3f4] transition"
                    title="Download CSV"
                  >
                    <FileSpreadsheet className="w-3.5 h-3.5 text-emerald-600" />
                    <span>CSV</span>
                  </a>
                  <a
                    href={api.getPOExportUrl(report.comparison_id, 'json')}
                    download={`PO_Comparison_${report.comparison_id}.json`}
                    className="flex items-center gap-1.5 px-3 py-1.5 rounded-full border border-[#dadce0] dark:border-[#2e3247] hover:bg-[#f1f3f4] dark:hover:bg-[#222538] text-xs font-medium text-[#1f1f1f] dark:text-[#f1f3f4] transition"
                    title="Download JSON"
                  >
                    <FileJson className="w-3.5 h-3.5 text-blue-600" />
                    <span>JSON</span>
                  </a>
                </div>
              </div>

              {/* Dynamic 5-Section Structured Report */}
              {sr && activeTab !== 'ITEM_MATRIX' && (
                <div className="space-y-5">
                  {(activeTab === 'FULL_REPORT' || activeTab === 'SEC1_TECH') &&
                    renderComparisonTable(
                      '1',
                      'Technical and Item Comparison',
                      'Semantic alignment across primary equipment, bundled components, engineering drawings, manuals, training, installation, and exclusions.',
                      sr.technical_comparison,
                      'Result',
                      sr.document_a.detected_type,
                      sr.document_b.detected_type,
                    )}

                  {(activeTab === 'FULL_REPORT' || activeTab === 'SEC2_COMM') &&
                    renderComparisonTable(
                      '2',
                      'Important Commercial Differences',
                      'Dynamic evaluation of payment milestones, advance/retention terms, delivery basis, freight, packing, escalation, warranty period, and pricing.',
                      sr.commercial_differences,
                      'Finding',
                      sr.document_a.detected_type,
                      sr.document_b.detected_type,
                    )}

                  {(activeTab === 'FULL_REPORT' || activeTab === 'SEC3_CONTRACT') &&
                    renderContractualSection(sr.contractual_differences)}

                  {(activeTab === 'FULL_REPORT' || activeTab === 'SEC4_UNVERIFIED') && (
                    <section className="bg-white dark:bg-[#161824] border border-amber-200 dark:border-amber-800/60 rounded-2xl overflow-hidden shadow-2xs">
                      <div className="px-5 py-3.5 bg-amber-50/70 dark:bg-amber-950/30 border-b border-amber-200 dark:border-amber-800/50 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                        <div>
                          <h2 className="text-sm font-semibold text-amber-900 dark:text-amber-200 flex items-center gap-1.5">
                            <ShieldAlert className="w-4 h-4 text-amber-600 dark:text-amber-400" />
                            <span>Section 4 — Information That Cannot Yet Be Verified</span>
                          </h2>
                          <p className="text-[11px] text-amber-800/80 dark:text-amber-300/80 mt-0.5">
                            Blank prices, missing referenced documents/drawings, and ambiguous scope or delivery terms requiring confirmation.
                          </p>
                        </div>
                        <span className="text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-amber-100 dark:bg-amber-900/50 text-amber-800 dark:text-amber-200 self-start sm:self-auto">
                          {sr.unverified_information.length} items
                        </span>
                      </div>

                      {sr.unverified_information.length === 0 ? (
                        <div className="p-6 text-center text-xs text-[#5f6368] dark:text-[#94a3b8]">
                          All key items and referenced documents were verified in the uploaded files.
                        </div>
                      ) : (
                        <div className="divide-y divide-[#f0f0f0] dark:divide-[#242738]">
                          {sr.unverified_information.map((item) => (
                            <div key={item.item_id} className="p-4 flex flex-col sm:flex-row sm:items-start justify-between gap-3 text-xs">
                              <div className="space-y-1">
                                <div className="flex flex-wrap items-center gap-2">
                                  <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${getStatusBadgeStyle(item.status)}`}>
                                    {item.status}
                                  </span>
                                  <span className="font-semibold text-[#1f1f1f] dark:text-[#f1f3f4]">{item.topic}</span>
                                  <span className="text-[11px] text-[#5f6368] dark:text-[#94a3b8]">
                                    ({item.affected_document}{item.page_number != null ? `, p.${item.page_number}` : ''})
                                  </span>
                                </div>
                                <p className="text-[#3c4043] dark:text-[#cbd5e1]">{item.reason}</p>
                                {item.source_text && (
                                  <p className="text-[11px] italic text-[#5f6368] dark:text-[#94a3b8]">
                                    Evidence: "{item.source_text}"
                                  </p>
                                )}
                              </div>
                            </div>
                          ))}
                        </div>
                      )}
                    </section>
                  )}

                  {(activeTab === 'FULL_REPORT' || activeTab === 'SEC5_STATUS') && (
                    <section className="bg-white dark:bg-[#161824] border border-[#e0e0e0] dark:border-[#262837] rounded-2xl p-5 shadow-2xs space-y-4">
                      <div className="border-b border-[#f1f3f4] dark:border-[#222538] pb-2.5 flex items-center gap-2">
                        <Layers className="w-4 h-4 text-[#1a73e8] dark:text-[#60a5fa]" />
                        <h2 className="text-sm font-semibold text-[#1f1f1f] dark:text-[#f1f3f4]">
                          Section 5 — Overall Initial Status
                        </h2>
                      </div>

                      <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
                        <div className="p-3.5 rounded-xl bg-[#f8f9fa] dark:bg-[#12141e] border border-[#e0e3e7] dark:border-[#262837] space-y-1">
                          <h3 className="font-semibold text-[#1a73e8] dark:text-[#60a5fa]">Technical scope</h3>
                          <p className="text-[#3c4043] dark:text-[#cbd5e1] leading-relaxed">
                            {sr.overall_initial_status.technical_scope_assessment}
                          </p>
                        </div>
                        <div className="p-3.5 rounded-xl bg-[#f8f9fa] dark:bg-[#12141e] border border-[#e0e3e7] dark:border-[#262837] space-y-1">
                          <h3 className="font-semibold text-purple-600 dark:text-purple-400">Commercial terms</h3>
                          <p className="text-[#3c4043] dark:text-[#cbd5e1] leading-relaxed">
                            {sr.overall_initial_status.commercial_terms_assessment}
                          </p>
                        </div>
                        <div className="p-3.5 rounded-xl bg-amber-50/70 dark:bg-amber-950/20 border border-amber-200 dark:border-amber-800/50 space-y-1">
                          <h3 className="font-semibold text-amber-800 dark:text-amber-300">Pending verification</h3>
                          <p className="text-amber-900/90 dark:text-amber-200/90 leading-relaxed">
                            {sr.overall_initial_status.pending_verification_assessment}
                          </p>
                        </div>
                      </div>

                      <div className="p-4 rounded-xl bg-[#e8f0fe]/60 dark:bg-[#182238] border border-[#d2e3fc] dark:border-[#2b3b5e] text-xs">
                        <strong className="block text-[#174ea6] dark:text-[#93c5fd] mb-1">Overall Conclusion</strong>
                        <p className="text-[#1f1f1f] dark:text-[#e2e8f0] leading-relaxed">
                          {sr.overall_initial_status.overall_conclusion}
                        </p>
                      </div>
                    </section>
                  )}
                </div>
              )}

              {/* Legacy Line-Item Matrix View */}
              {(activeTab === 'ITEM_MATRIX' || !sr) && (
                <>
                  <div className="flex flex-wrap items-center gap-2 border-b border-[#dadce0] dark:border-[#262837] pb-2 text-xs">
                    <button
                      onClick={() => setStatusFilter('ALL')}
                      className={`px-3 py-1 rounded-full font-medium transition ${
                        statusFilter === 'ALL'
                          ? 'bg-[#1a73e8] text-white'
                          : 'text-[#5f6368] dark:text-[#94a3b8] hover:bg-[#e0e0e0] dark:hover:bg-[#222538]'
                      }`}
                    >
                      All Items ({report.items.length})
                    </button>
                    <button
                      onClick={() => setStatusFilter('MISMATCH')}
                      className={`px-3 py-1 rounded-full font-medium transition ${
                        statusFilter === 'MISMATCH'
                          ? 'bg-rose-600 text-white'
                          : 'text-[#5f6368] dark:text-[#94a3b8] hover:bg-[#e0e0e0] dark:hover:bg-[#222538]'
                      }`}
                    >
                      Mismatches Only ({report.total_mismatched})
                    </button>
                    <button
                      onClick={() => setStatusFilter('MISSING_EXTRA')}
                      className={`px-3 py-1 rounded-full font-medium transition ${
                        statusFilter === 'MISSING_EXTRA'
                          ? 'bg-purple-600 text-white'
                          : 'text-[#5f6368] dark:text-[#94a3b8] hover:bg-[#e0e0e0] dark:hover:bg-[#222538]'
                      }`}
                    >
                      Missing / Extra ({report.total_missing_in_po + report.total_extra_in_po})
                    </button>
                    <button
                      onClick={() => setStatusFilter('REVIEW')}
                      className={`px-3 py-1 rounded-full font-medium transition ${
                        statusFilter === 'REVIEW'
                          ? 'bg-amber-600 text-white'
                          : 'text-[#5f6368] dark:text-[#94a3b8] hover:bg-[#e0e0e0] dark:hover:bg-[#222538]'
                      }`}
                    >
                      Needs Review ({report.total_needs_review})
                    </button>
                  </div>

                  <div className="space-y-4">
                    {filteredItems.map((item, idx) => {
                      const isExpanded = !!expandedItems[item.item_id];
                      const statusBadgeClass = getStatusBadgeStyle(item.overall_status);
                      return (
                        <div
                          key={item.item_id}
                          className="bg-white dark:bg-[#161824] border border-[#e0e0e0] dark:border-[#262837] rounded-2xl overflow-hidden shadow-2xs transition"
                        >
                          <div
                            onClick={() => toggleItemExpand(item.item_id)}
                            className="px-5 py-3.5 bg-[#fafafa] dark:bg-[#141520] border-b border-[#e0e0e0] dark:border-[#262837] flex items-center justify-between cursor-pointer hover:bg-[#f1f3f4] dark:hover:bg-[#1c1e2b] transition"
                          >
                            <div className="flex items-center gap-3">
                              <span className="w-6 h-6 rounded-full bg-[#e8f0fe] dark:bg-[#232f48] text-[#1a73e8] dark:text-[#60a5fa] font-bold text-xs flex items-center justify-center shrink-0">
                                {idx + 1}
                              </span>
                              <div>
                                <div className="flex flex-wrap items-center gap-2">
                                  <h3 className="text-sm font-semibold text-[#1f1f1f] dark:text-[#f1f3f4]">
                                    {item.item_name}
                                  </h3>
                                  <span className="text-xs text-[#5f6368] dark:text-[#94a3b8]">
                                    ⇄ Matched with: <strong className="text-[#1f1f1f] dark:text-[#e2e8f0]">{item.matched_item_name}</strong>
                                  </span>
                                </div>
                                {item.review_reason && (
                                  <p className="text-[11px] text-amber-600 dark:text-amber-400 flex items-center gap-1 mt-0.5">
                                    <AlertTriangle className="w-3 h-3 shrink-0" />
                                    <span>{item.review_reason}</span>
                                  </p>
                                )}
                              </div>
                            </div>
                            <div className="flex items-center gap-3">
                              <span className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${statusBadgeClass}`}>
                                {item.overall_status}
                              </span>
                              {isExpanded ? <ChevronUp className="w-4 h-4 text-[#5f6368]" /> : <ChevronDown className="w-4 h-4 text-[#5f6368]" />}
                            </div>
                          </div>

                          {isExpanded && (
                            <div className="overflow-x-auto">
                              <table className="w-full text-left text-xs border-collapse">
                                <thead>
                                  <tr className="bg-[#f8f9fa] dark:bg-[#1a1c29] border-b border-[#e0e0e0] dark:border-[#262837] text-[11px] text-[#5f6368] dark:text-[#94a3b8] uppercase font-semibold">
                                    <th className="py-2.5 px-4 w-32">Field</th>
                                    <th className="py-2.5 px-4">Document A</th>
                                    <th className="py-2.5 px-4">Document B</th>
                                    <th className="py-2.5 px-4 w-28">Status</th>
                                    <th className="py-2.5 px-4">Difference &amp; Evidence</th>
                                  </tr>
                                </thead>
                                <tbody className="divide-y divide-[#f0f0f0] dark:divide-[#242738]">
                                  {Object.entries(item.field_comparisons).map(([fName, fc]) => (
                                    <tr key={fName} className="hover:bg-[#fafafa] dark:hover:bg-[#161824] transition">
                                      <td className="py-2.5 px-4 font-semibold text-[#1f1f1f] dark:text-[#e2e8f0]">{fName}</td>
                                      <td className="py-2.5 px-4">
                                        <div className="flex items-center gap-1.5">
                                          <span>{fc.req_value}</span>
                                          {fc.req_page && fc.req_value !== 'Not found' && (
                                            <span className="text-[10px] bg-blue-50 dark:bg-blue-950/60 text-blue-600 dark:text-blue-300 px-1.5 rounded border border-blue-200 dark:border-blue-800">
                                              p.{fc.req_page}
                                            </span>
                                          )}
                                        </div>
                                      </td>
                                      <td className="py-2.5 px-4">
                                        <div className="flex items-center gap-1.5">
                                          <span>{fc.po_value}</span>
                                          {fc.po_page && fc.po_value !== 'Not found' && (
                                            <span className="text-[10px] bg-purple-50 dark:bg-purple-950/60 text-purple-600 dark:text-purple-300 px-1.5 rounded border border-purple-200 dark:border-purple-800">
                                              p.{fc.po_page}
                                            </span>
                                          )}
                                        </div>
                                      </td>
                                      <td className="py-2.5 px-4">
                                        <span className={`inline-block px-2 py-0.5 rounded-full text-[10px] font-bold border ${getStatusBadgeStyle(fc.status)}`}>
                                          {fc.status}
                                        </span>
                                      </td>
                                      <td className="py-2.5 px-4">
                                        <p className="font-medium text-[#1f1f1f] dark:text-[#f1f3f4]">{fc.difference_summary}</p>
                                        {(fc.po_evidence || fc.req_evidence) && (
                                          <p className="text-[10px] text-[#5f6368] dark:text-[#94a3b8] italic mt-0.5">
                                            Evidence: "{fc.po_evidence || fc.req_evidence}"
                                          </p>
                                        )}
                                      </td>
                                    </tr>
                                  ))}
                                </tbody>
                              </table>
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                </>
              )}

              {/* Mandatory Human Approval Notice */}
              <div className="p-4 rounded-2xl bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800/60 flex items-start gap-3 text-xs text-amber-900 dark:text-amber-200">
                <AlertTriangle className="w-5 h-5 text-amber-600 dark:text-amber-400 shrink-0 mt-0.5" />
                <div>
                  <strong className="block font-semibold">MANDATORY COMPLIANCE &amp; HUMAN APPROVAL NOTICE</strong>
                  <p className="mt-0.5 text-amber-800/90 dark:text-amber-300/90">{report.disclaimer}</p>
                </div>
              </div>
            </div>
          )}

          {/* 3. PO Comparison Chat Conversation Thread */}
          {(chatMessages.length > 0 || isChatLoading) && (
            <div className="pt-2 space-y-4">
              <div className="flex items-center justify-between border-t border-[#e0e0e0] dark:border-[#262837] pt-5">
                <div className="flex items-center gap-2 text-xs font-semibold text-[#1f1f1f] dark:text-[#e2e8f0]">
                  <MessageSquare className="w-4 h-4 text-[#1a73e8] dark:text-[#60a5fa]" />
                  <span>PO Comparison Assistant</span>
                </div>
                <button
                  onClick={() => setChatMessages([])}
                  className="text-[11px] text-[#5f6368] dark:text-[#94a3b8] hover:text-rose-600 dark:hover:text-rose-400 flex items-center gap-1 transition"
                >
                  <Trash2 className="w-3 h-3" />
                  <span>Clear chat</span>
                </button>
              </div>

              <div className="space-y-4">
                {chatMessages.map((msg, idx) => (
                  <div
                    key={idx}
                    className={`flex flex-col ${msg.role === 'user' ? 'items-end' : 'items-start'}`}
                  >
                    {msg.role === 'user' ? (
                      <div className="max-w-xl bg-[#e8f0fe] dark:bg-[#1e293b] text-[#1f1f1f] dark:text-[#f1f3f4] px-4 py-2.5 rounded-2xl rounded-br-sm text-sm leading-relaxed border border-[#d2e3fc] dark:border-[#334155]">
                        {msg.content}
                      </div>
                    ) : (
                      <div className="w-full max-w-3xl bg-white dark:bg-[#161824] p-4 rounded-2xl border border-[#e0e3e7] dark:border-[#282b3d] shadow-xs">
                        <div className="flex items-center justify-between pb-2 mb-2 border-b border-[#f1f3f4] dark:border-[#202436]">
                          <div className="flex items-center gap-2">
                            <div className="w-5 h-5 rounded-full bg-[#1a73e8] text-white flex items-center justify-center">
                              <Sparkles className="w-3 h-3" />
                            </div>
                            <span className="text-xs font-semibold text-[#1f1f1f] dark:text-white">
                              OpenNotebook AI
                            </span>
                            <span className="text-[10px] text-[#5f6368] dark:text-[#94a3b8] font-mono bg-[#f1f3f4] dark:bg-[#1e2133] px-1.5 py-0.5 rounded">
                              {msg.modelName || 'llama3.2:3b'}
                            </span>
                            {msg.groundedInReport ? (
                              <span className="text-[10px] text-emerald-700 dark:text-emerald-400 font-medium bg-emerald-50 dark:bg-emerald-950/40 px-1.5 py-0.5 rounded border border-emerald-200 dark:border-emerald-800">
                                Comparison Grounded
                              </span>
                            ) : (
                              <span className="text-[10px] text-purple-700 dark:text-purple-400 font-medium bg-purple-50 dark:bg-purple-950/40 px-1.5 py-0.5 rounded border border-purple-200 dark:border-purple-800">
                                Procurement Chat
                              </span>
                            )}
                          </div>
                          <button
                            onClick={() => handleCopyChat(msg.content, idx)}
                            className="flex items-center gap-1 text-[11px] text-[#5f6368] dark:text-[#94a3b8] hover:text-[#1f1f1f] dark:hover:text-white px-2 py-0.5 rounded hover:bg-[#f1f3f4] dark:hover:bg-[#1e2133] transition"
                          >
                            {copiedIdx === idx ? (
                              <>
                                <Check className="w-3.5 h-3.5 text-emerald-500" />
                                <span className="text-emerald-500">Copied</span>
                              </>
                            ) : (
                              <>
                                <Copy className="w-3.5 h-3.5" />
                                <span>Copy</span>
                              </>
                            )}
                          </button>
                        </div>
                        <div className="text-[13px] leading-relaxed whitespace-pre-wrap text-[#1f1f1f] dark:text-[#e2e8f0]">
                          {msg.content}
                        </div>
                      </div>
                    )}
                  </div>
                ))}

                {isChatLoading && (
                  <div className="flex items-center gap-2 text-xs text-[#5f6368] dark:text-[#94a3b8] pl-1">
                    <RefreshCw className="w-3.5 h-3.5 animate-spin text-[#1a73e8]" />
                    <span>Analyzing with local Llama 3.2 3B...</span>
                  </div>
                )}
                <div ref={chatEndRef} />
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Bottom Sticky Chat Option Bar */}
      <div className="bg-[#ffffff] dark:bg-[#13151f] border-t border-[#e0e0e0] dark:border-[#262837] px-4 sm:px-6 py-3 shrink-0">
        <div className="max-w-5xl mx-auto space-y-2">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-[11px] font-medium text-[#5f6368] dark:text-[#94a3b8] mr-1 flex items-center gap-1">
              <MessageSquare className="w-3 h-3 text-[#1a73e8] dark:text-[#60a5fa]" />
              {report ? 'Ask about this comparison:' : 'PO Chat:'}
            </span>
            {quickPrompts.map((qp, idx) => (
              <button
                key={idx}
                type="button"
                disabled={isChatLoading}
                onClick={() => handleSendPOChat(qp)}
                className="text-[11px] px-2.5 py-1 rounded-full bg-[#f1f3f4] dark:bg-[#1c1f2e] hover:bg-[#e8f0fe] dark:hover:bg-[#252b42] text-[#3c4043] dark:text-[#cbd5e1] border border-[#dadce0] dark:border-[#2e3247] transition disabled:opacity-50"
              >
                {qp}
              </button>
            ))}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleSendPOChat();
            }}
            className="flex items-center gap-2 bg-[#f8f9fa] dark:bg-[#1a1c29] border border-[#dadce0] dark:border-[#2e3247] focus-within:border-[#1a73e8] dark:focus-within:border-[#60a5fa] rounded-full pl-4 pr-2 py-1.5 shadow-2xs transition"
          >
            <input
              type="text"
              value={chatInput}
              onChange={(e) => setChatInput(e.target.value)}
              disabled={isChatLoading}
              placeholder={
                report
                  ? `Ask AI about mismatches in ${report.po_doc_name} vs ${report.requirement_doc_name}...`
                  : 'Ask AI about Purchase Order comparison, fields, or procurement checks...'
              }
              className="flex-1 bg-transparent text-sm text-[#1f1f1f] dark:text-[#f1f3f4] placeholder-[#5f6368] dark:placeholder-[#64748b] focus:outline-none"
            />
            <button
              type="submit"
              disabled={isChatLoading || !chatInput.trim()}
              className={`w-8 h-8 rounded-full flex items-center justify-center transition ${
                isChatLoading || !chatInput.trim()
                  ? 'bg-[#e0e0e0] dark:bg-[#262837] text-[#9aa0a6] cursor-not-allowed'
                  : 'bg-[#1a73e8] hover:bg-[#1557b0] text-white'
              }`}
              title="Send message"
            >
              <ArrowUp className="w-4 h-4" />
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};
