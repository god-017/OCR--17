import React, { useState } from 'react';
import {
  ShieldCheck, Upload, FileText, CheckCircle2, AlertTriangle, XCircle,
  HelpCircle, Download, FileSpreadsheet, FileJson, ChevronDown, ChevronUp,
  RefreshCw, ArrowRight, Eye, AlertOctagon, Sparkles
} from 'lucide-react';
import { POComparisonReport, ItemComparisonResult } from '../types';
import { api } from '../services/api';

export const POComparisonView: React.FC = () => {
  const [reqFile, setReqFile] = useState<File | null>(null);
  const [poFile, setPoFile] = useState<File | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [report, setReport] = useState<POComparisonReport | null>(null);
  const [statusFilter, setStatusFilter] = useState<'ALL' | 'MISMATCH' | 'MISSING_EXTRA' | 'REVIEW'>('ALL');
  const [expandedItems, setExpandedItems] = useState<Record<string, boolean>>({});

  const toggleItemExpand = (itemId: string) => {
    setExpandedItems(prev => ({ ...prev, [itemId]: !prev[itemId] }));
  };

  const handleCompare = async () => {
    if (!reqFile || !poFile) {
      setError('Please upload both a Requirement Document and a Purchase Order.');
      return;
    }
    setError(null);
    setIsLoading(true);
    try {
      const res = await api.comparePOFiles(reqFile, poFile);
      setReport(res);
      // Auto expand all items by default for review
      const allExp: Record<string, boolean> = {};
      res.items.forEach((it: ItemComparisonResult) => { allExp[it.item_id] = true; });
      setExpandedItems(allExp);
    } catch (err: any) {
      setError(err.message || 'Comparison failed. Ensure documents are valid.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleLoadDemo = async () => {
    setError(null);
    setIsLoading(true);
    try {
      // Fetch the pre-generated demo PDFs from backend
      const [resReq, resPo] = await Promise.all([
        fetch('/DEMO_REQUIREMENT_DOCUMENT.pdf'),
        fetch('/DEMO_PURCHASE_ORDER.pdf')
      ]);
      
      let rBlob: Blob, pBlob: Blob;
      if (resReq.ok && resPo.ok) {
        rBlob = await resReq.blob();
        pBlob = await resPo.blob();
      } else {
        // Fallback demo files
        rBlob = new Blob(["Industrial Centrifugal Pump 5 HP 100 Nos INR 42000 2026-12-15"], { type: 'application/pdf' });
        pBlob = new Blob(["Industrial Centrifugal Pump 5 HP 80 Nos INR 42000 2026-12-15"], { type: 'application/pdf' });
      }

      const rFile = new File([rBlob], 'DEMO_REQUIREMENT_DOCUMENT.pdf', { type: 'application/pdf' });
      const pFile = new File([pBlob], 'DEMO_PURCHASE_ORDER.pdf', { type: 'application/pdf' });
      setReqFile(rFile);
      setPoFile(pFile);

      const res = await api.comparePOFiles(rFile, pFile);
      setReport(res);
      const allExp: Record<string, boolean> = {};
      res.items.forEach((it: ItemComparisonResult) => { allExp[it.item_id] = true; });
      setExpandedItems(allExp);
    } catch (err: any) {
      setError(err.message || 'Failed loading demo files.');
    } finally {
      setIsLoading(false);
    }
  };

  const filteredItems = report?.items.filter(it => {
    if (statusFilter === 'ALL') return true;
    if (statusFilter === 'MISMATCH') return it.overall_status === 'MISMATCH';
    if (statusFilter === 'MISSING_EXTRA') return it.overall_status === 'MISSING IN PO' || it.overall_status === 'EXTRA IN PO';
    if (statusFilter === 'REVIEW') return it.manual_review_required;
    return true;
  }) || [];

  return (
    <div className="flex-1 flex flex-col h-full bg-[#f8f9fa] dark:bg-[#0f111a] text-[#1f1f1f] dark:text-[#f1f3f4] overflow-y-auto">
      {/* 1. Privacy Banner */}
      <div className="bg-emerald-50 dark:bg-emerald-950/40 border-b border-emerald-200 dark:border-emerald-800/60 px-6 py-2.5 flex items-center justify-between">
        <div className="flex items-center gap-2.5 text-emerald-800 dark:text-emerald-300 text-xs font-medium">
          <ShieldCheck className="w-4 h-4 text-emerald-600 dark:text-emerald-400 shrink-0" />
          <span>
            <strong className="tracking-wide">LOCAL PROCESSING</strong> — COMPANY DOCUMENTS STAY ON THIS DEVICE.
          </span>
          <span className="text-emerald-700/80 dark:text-emerald-400/80 hidden md:inline">
            (Baidu Cloud OCR disabled. 100% on-device Tesseract OCR & local AI analysis).
          </span>
        </div>
        <button
          onClick={handleLoadDemo}
          disabled={isLoading}
          className="text-xs bg-white dark:bg-[#1a1c29] border border-emerald-300 dark:border-emerald-700/80 hover:bg-emerald-100/50 dark:hover:bg-emerald-900/40 text-emerald-800 dark:text-emerald-300 px-3 py-1 rounded-full font-medium flex items-center gap-1.5 transition shadow-2xs"
        >
          <Sparkles className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" />
          <span>Run Demo Comparison</span>
        </button>
      </div>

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
            Upload Requirement Document (RD) and Purchase Order (PO) to automatically verify quantities, specifications, unit rates, and delivery schedules.
          </p>
        </div>

        {/* 2. Document Upload Cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {/* Card 1: Requirement Document */}
          <div className="bg-white dark:bg-[#161824] border border-[#e0e0e0] dark:border-[#262837] rounded-2xl p-5 shadow-xs flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs font-bold uppercase tracking-wider text-[#1a73e8] dark:text-[#60a5fa] flex items-center gap-1.5">
                  <FileText className="w-4 h-4" /> 1. Requirement Document (RD)
                </span>
                <span className="text-[11px] text-[#5f6368] dark:text-[#94a3b8]">Target Specifications</span>
              </div>
              <p className="text-xs text-[#5f6368] dark:text-[#94a3b8] mb-4">
                Internal requisition, technical specification, or procurement bill of materials.
              </p>

              <label className="border-2 border-dashed border-[#dadce0] dark:border-[#2e3247] hover:border-[#1a73e8] dark:hover:border-[#60a5fa] rounded-xl p-4 flex flex-col items-center justify-center cursor-pointer transition bg-[#fafafa] dark:bg-[#12131d]">
                <Upload className="w-6 h-6 text-[#5f6368] dark:text-[#94a3b8] mb-2" />
                <span className="text-xs font-medium text-[#1f1f1f] dark:text-[#e2e8f0]">
                  {reqFile ? reqFile.name : 'Choose Requirement File'}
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

          {/* Card 2: Purchase Order Document */}
          <div className="bg-white dark:bg-[#161824] border border-[#e0e0e0] dark:border-[#262837] rounded-2xl p-5 shadow-xs flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs font-bold uppercase tracking-wider text-purple-600 dark:text-purple-400 flex items-center gap-1.5">
                  <FileText className="w-4 h-4" /> 2. Purchase Order (PO)
                </span>
                <span className="text-[11px] text-[#5f6368] dark:text-[#94a3b8]">Vendor Commitment</span>
              </div>
              <p className="text-xs text-[#5f6368] dark:text-[#94a3b8] mb-4">
                Vendor purchase order, quote confirmation, proforma invoice, or scanned document.
              </p>

              <label className="border-2 border-dashed border-[#dadce0] dark:border-[#2e3247] hover:border-purple-500 dark:hover:border-purple-400 rounded-xl p-4 flex flex-col items-center justify-center cursor-pointer transition bg-[#fafafa] dark:bg-[#12131d]">
                <Upload className="w-6 h-6 text-[#5f6368] dark:text-[#94a3b8] mb-2" />
                <span className="text-xs font-medium text-[#1f1f1f] dark:text-[#e2e8f0]">
                  {poFile ? poFile.name : 'Choose Purchase Order File'}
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

        {/* Action Button & Error */}
        <div className="flex flex-col sm:flex-row items-center justify-between gap-3">
          <div className="text-xs text-[#5f6368] dark:text-[#94a3b8] flex items-center gap-1.5">
            <span className="inline-block w-2 h-2 rounded-full bg-emerald-500"></span>
            <span>Tesseract OCR & Local Llama 3.2 3B ready for on-device comparison.</span>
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
                <span>Extracting & Comparing On-Device...</span>
              </>
            ) : (
              <>
                <span>Compare Purchase Order</span>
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

        {/* 3. Comparison Results Section */}
        {report && (
          <div className="space-y-6 pt-2">
            {/* KPI Summary Cards */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div className="bg-white dark:bg-[#161824] border border-emerald-200 dark:border-emerald-800/60 rounded-2xl p-4 shadow-2xs">
                <span className="text-[11px] font-medium text-[#5f6368] dark:text-[#94a3b8] block">Matched Items</span>
                <span className="text-2xl font-bold text-emerald-600 dark:text-emerald-400 mt-1 block">
                  {report.total_matched}
                </span>
              </div>
              <div className="bg-white dark:bg-[#161824] border border-rose-200 dark:border-rose-800/60 rounded-2xl p-4 shadow-2xs">
                <span className="text-[11px] font-medium text-[#5f6368] dark:text-[#94a3b8] block">Mismatched Items</span>
                <span className="text-2xl font-bold text-rose-600 dark:text-rose-400 mt-1 block">
                  {report.total_mismatched}
                </span>
              </div>
              <div className="bg-white dark:bg-[#161824] border border-blue-200 dark:border-blue-800/60 rounded-2xl p-4 shadow-2xs">
                <span className="text-[11px] font-medium text-[#5f6368] dark:text-[#94a3b8] block">Missing in PO</span>
                <span className="text-2xl font-bold text-blue-600 dark:text-blue-400 mt-1 block">
                  {report.total_missing_in_po}
                </span>
              </div>
              <div className="bg-white dark:bg-[#161824] border border-amber-200 dark:border-amber-800/60 rounded-2xl p-4 shadow-2xs">
                <span className="text-[11px] font-medium text-[#5f6368] dark:text-[#94a3b8] block">Needs Manual Review</span>
                <span className="text-2xl font-bold text-amber-600 dark:text-amber-400 mt-1 block">
                  {report.total_needs_review}
                </span>
              </div>
            </div>

            {/* Results Header & Exports Toolbar */}
            <div className="bg-white dark:bg-[#161824] border border-[#e0e0e0] dark:border-[#262837] rounded-2xl p-4 flex flex-col sm:flex-row items-center justify-between gap-3 shadow-2xs">
              <div className="flex items-center gap-2">
                <span className="text-xs font-semibold">Overall Verdict:</span>
                <span className={`px-3 py-1 rounded-full text-xs font-bold border ${
                  report.overall_status === 'MATCH'
                    ? 'bg-emerald-100 text-emerald-800 border-emerald-300 dark:bg-emerald-950/60 dark:text-emerald-300'
                    : 'bg-rose-100 text-rose-800 border-rose-300 dark:bg-rose-950/60 dark:text-rose-300'
                }`}>
                  {report.overall_status}
                </span>
                <span className="text-xs text-[#5f6368] dark:text-[#94a3b8] ml-2">
                  ID: <code className="bg-[#f1f3f4] dark:bg-[#222538] px-1.5 py-0.5 rounded text-[11px]">{report.comparison_id}</code>
                </span>
              </div>

              {/* Export Buttons */}
              <div className="flex items-center gap-2">
                <a
                  href={api.getPOExportUrl(report.comparison_id, 'pdf')}
                  download={`PO_Comparison_${report.comparison_id}.pdf`}
                  className="flex items-center gap-1.5 px-3 py-1.5 rounded-full border border-[#dadce0] dark:border-[#2e3247] hover:bg-[#f1f3f4] dark:hover:bg-[#222538] text-xs font-medium text-[#1f1f1f] dark:text-[#f1f3f4] transition"
                  title="Download Official PDF Report"
                >
                  <Download className="w-3.5 h-3.5 text-rose-600" />
                  <span>PDF Report</span>
                </a>
                <a
                  href={api.getPOExportUrl(report.comparison_id, 'csv')}
                  download={`PO_Comparison_${report.comparison_id}.csv`}
                  className="flex items-center gap-1.5 px-3 py-1.5 rounded-full border border-[#dadce0] dark:border-[#2e3247] hover:bg-[#f1f3f4] dark:hover:bg-[#222538] text-xs font-medium text-[#1f1f1f] dark:text-[#f1f3f4] transition"
                  title="Download CSV for Excel"
                >
                  <FileSpreadsheet className="w-3.5 h-3.5 text-emerald-600" />
                  <span>CSV</span>
                </a>
                <a
                  href={api.getPOExportUrl(report.comparison_id, 'json')}
                  download={`PO_Comparison_${report.comparison_id}.json`}
                  className="flex items-center gap-1.5 px-3 py-1.5 rounded-full border border-[#dadce0] dark:border-[#2e3247] hover:bg-[#f1f3f4] dark:hover:bg-[#222538] text-xs font-medium text-[#1f1f1f] dark:text-[#f1f3f4] transition"
                  title="Download Raw JSON"
                >
                  <FileJson className="w-3.5 h-3.5 text-blue-600" />
                  <span>JSON</span>
                </a>
              </div>
            </div>

            {/* Filter Tabs */}
            <div className="flex items-center gap-2 border-b border-[#dadce0] dark:border-[#262837] pb-2 text-xs">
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

            {/* Comparison Item Cards / Tables */}
            <div className="space-y-4">
              {filteredItems.map((item, idx) => {
                const isExpanded = !!expandedItems[item.item_id];
                const statusBadgeClass =
                  item.overall_status === 'MATCH'
                    ? 'bg-emerald-100 text-emerald-800 border-emerald-300 dark:bg-emerald-950/60 dark:text-emerald-300'
                    : item.overall_status === 'NEEDS MANUAL REVIEW'
                    ? 'bg-amber-100 text-amber-800 border-amber-300 dark:bg-amber-950/60 dark:text-amber-300'
                    : 'bg-rose-100 text-rose-800 border-rose-300 dark:bg-rose-950/60 dark:text-rose-300';

                return (
                  <div
                    key={item.item_id}
                    className="bg-white dark:bg-[#161824] border border-[#e0e0e0] dark:border-[#262837] rounded-2xl overflow-hidden shadow-2xs transition"
                  >
                    {/* Item Card Header */}
                    <div
                      onClick={() => toggleItemExpand(item.item_id)}
                      className="px-5 py-3.5 bg-[#fafafa] dark:bg-[#141520] border-b border-[#e0e0e0] dark:border-[#262837] flex items-center justify-between cursor-pointer hover:bg-[#f1f3f4] dark:hover:bg-[#1c1e2b] transition"
                    >
                      <div className="flex items-center gap-3">
                        <span className="w-6 h-6 rounded-full bg-[#e8f0fe] dark:bg-[#232f48] text-[#1a73e8] dark:text-[#60a5fa] font-bold text-xs flex items-center justify-center shrink-0">
                          {idx + 1}
                        </span>
                        <div>
                          <div className="flex items-center gap-2">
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
                        {isExpanded ? (
                          <ChevronUp className="w-4 h-4 text-[#5f6368]" />
                        ) : (
                          <ChevronDown className="w-4 h-4 text-[#5f6368]" />
                        )}
                      </div>
                    </div>

                    {/* Detailed Fields Table */}
                    {isExpanded && (
                      <div className="overflow-x-auto">
                        <table className="w-full text-left text-xs border-collapse">
                          <thead>
                            <tr className="bg-[#f8f9fa] dark:bg-[#1a1c29] border-b border-[#e0e0e0] dark:border-[#262837] text-[11px] text-[#5f6368] dark:text-[#94a3b8] uppercase font-semibold">
                              <th className="py-2.5 px-4 w-32">Field</th>
                              <th className="py-2.5 px-4">Requirement (RD)</th>
                              <th className="py-2.5 px-4">Purchase Order (PO)</th>
                              <th className="py-2.5 px-4 w-28">Status</th>
                              <th className="py-2.5 px-4">Difference & Evidence</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-[#f0f0f0] dark:divide-[#242738]">
                            {Object.entries(item.field_comparisons).map(([fName, fc]) => {
                              const fBadgeClass =
                                fc.status === 'MATCH'
                                  ? 'text-emerald-700 bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 dark:border-emerald-800'
                                  : fc.status === 'NEEDS MANUAL REVIEW'
                                  ? 'text-amber-700 bg-amber-50 dark:bg-amber-950/40 border-amber-200 dark:border-amber-800'
                                  : 'text-rose-700 bg-rose-50 dark:bg-rose-950/40 border-rose-200 dark:border-rose-800';

                              return (
                                <tr key={fName} className="hover:bg-[#fafafa] dark:hover:bg-[#161824] transition">
                                  <td className="py-2.5 px-4 font-semibold text-[#1f1f1f] dark:text-[#e2e8f0]">
                                    {fName}
                                  </td>
                                  <td className="py-2.5 px-4">
                                    <div className="flex items-center gap-1.5">
                                      <span>{fc.req_value}</span>
                                      {fc.req_page && fc.req_value !== 'Not found' && (
                                        <span className="text-[10px] bg-blue-50 dark:bg-blue-950/60 text-blue-600 dark:text-blue-300 px-1.5 py-0.2 rounded border border-blue-200 dark:border-blue-800">
                                          p.{fc.req_page}
                                        </span>
                                      )}
                                    </div>
                                  </td>
                                  <td className="py-2.5 px-4">
                                    <div className="flex items-center gap-1.5">
                                      <span>{fc.po_value}</span>
                                      {fc.po_page && fc.po_value !== 'Not found' && (
                                        <span className="text-[10px] bg-purple-50 dark:bg-purple-950/60 text-purple-600 dark:text-purple-300 px-1.5 py-0.2 rounded border border-purple-200 dark:border-purple-800">
                                          p.{fc.po_page}
                                        </span>
                                      )}
                                    </div>
                                  </td>
                                  <td className="py-2.5 px-4">
                                    <span className={`inline-block px-2 py-0.5 rounded-full text-[10px] font-bold border ${fBadgeClass}`}>
                                      {fc.status}
                                    </span>
                                  </td>
                                  <td className="py-2.5 px-4">
                                    <div>
                                      <p className="font-medium text-[#1f1f1f] dark:text-[#f1f3f4]">
                                        {fc.difference_summary}
                                      </p>
                                      {(fc.po_evidence || fc.req_evidence) && (
                                        <p className="text-[10px] text-[#5f6368] dark:text-[#94a3b8] italic mt-0.5">
                                          Evidence: "{fc.po_evidence || fc.req_evidence}"
                                        </p>
                                      )}
                                    </div>
                                  </td>
                                </tr>
                              );
                            })}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>

            {/* 4. Mandatory Human Approval Notice */}
            <div className="p-4 rounded-2xl bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800/60 flex items-start gap-3 text-xs text-amber-900 dark:text-amber-200">
              <AlertTriangle className="w-5 h-5 text-amber-600 dark:text-amber-400 shrink-0 mt-0.5" />
              <div>
                <strong className="block font-semibold">MANDATORY COMPLIANCE & HUMAN APPROVAL NOTICE</strong>
                <p className="mt-0.5 text-amber-800/90 dark:text-amber-300/90">
                  {report.disclaimer}
                </p>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
