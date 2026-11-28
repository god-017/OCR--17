import React, { useState, useEffect } from 'react';
import {
  X, ChevronLeft, ChevronRight, FileText, ZoomIn,
  ShieldCheck, Cloud, AlertCircle, Copy, Check
} from 'lucide-react';
import { api } from '../services/api';

interface PageViewerModalProps {
  isOpen: boolean;
  onClose: () => void;
  documentId: string;
  initialPageNumber: number;
  documentFilename?: string;
}

export const PageViewerModal: React.FC<PageViewerModalProps> = ({
  isOpen,
  onClose,
  documentId,
  initialPageNumber,
  documentFilename
}) => {
  const [currentPage, setCurrentPage] = useState(initialPageNumber);
  const [pageData, setPageData] = useState<{
    page_number: number;
    extracted_text: string;
    is_scanned: boolean;
    ocr_applied: boolean;
    ocr_engine?: string;
    thumbnail_available: boolean;
  } | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    setCurrentPage(initialPageNumber);
  }, [initialPageNumber]);

  useEffect(() => {
    if (isOpen && documentId) {
      loadPage(currentPage);
    }
  }, [isOpen, documentId, currentPage]);

  const loadPage = async (page: number) => {
    setIsLoading(true);
    try {
      const data = await api.getPagePreview(documentId, page);
      setPageData(data);
    } catch (err) {
      console.error(err);
    } finally {
      setIsLoading(false);
    }
  };

  if (!isOpen) return null;

  const handleCopyText = () => {
    if (pageData?.extracted_text) {
      navigator.clipboard.writeText(pageData.extracted_text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  const thumbnailUrl = `/api/documents/${documentId}/pages/${currentPage}/thumbnail`;

  return (
    <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-white border border-[#dadce0] rounded-2xl w-full max-w-4xl h-[85vh] flex flex-col shadow-2xl overflow-hidden animate-in fade-in zoom-in-95 duration-150">
        {/* Header */}
        <div className="px-5 py-3.5 border-b border-[#e0e0e0] flex items-center justify-between bg-[#f8f9fa]">
          <div className="flex items-center space-x-3">
            <div className="p-1.5 rounded-lg bg-[#e8f0fe] text-[#1a73e8]">
              <FileText className="w-4 h-4" />
            </div>
            <div>
              <h2 className="text-xs font-semibold text-[#1f1f1f] truncate max-w-md">
                {documentFilename || 'Source Inspection'}
              </h2>
              <div className="flex items-center space-x-2 text-[10px] text-[#5f6368] mt-0.5">
                <span className="font-semibold text-[#1a73e8]">Page {currentPage}</span>
                <span>•</span>
                {pageData?.ocr_applied ? (
                  <span className="text-amber-700 bg-amber-50 px-1.5 py-0.2 rounded border border-amber-200">
                    OCR Recognized ({pageData.ocr_engine || 'Local'})
                  </span>
                ) : (
                  <span className="text-emerald-700 bg-emerald-50 px-1.5 py-0.2 rounded border border-emerald-200">
                    Digital Text
                  </span>
                )}
              </div>
            </div>
          </div>

          {/* Page Controls & Close */}
          <div className="flex items-center space-x-2">
            <div className="flex items-center bg-white border border-[#dadce0] rounded-lg p-0.5 shadow-2xs">
              <button
                disabled={currentPage <= 1 || isLoading}
                onClick={() => setCurrentPage(p => Math.max(1, p - 1))}
                className="p-1 rounded text-[#5f6368] hover:bg-[#f1f3f4] disabled:opacity-40 transition"
                title="Previous page"
              >
                <ChevronLeft className="w-4 h-4" />
              </button>
              <span className="px-2 text-xs font-medium text-[#1f1f1f]">
                {currentPage}
              </span>
              <button
                disabled={isLoading}
                onClick={() => setCurrentPage(p => p + 1)}
                className="p-1 rounded text-[#5f6368] hover:bg-[#f1f3f4] disabled:opacity-40 transition"
                title="Next page"
              >
                <ChevronRight className="w-4 h-4" />
              </button>
            </div>

            <button
              onClick={onClose}
              className="p-1.5 rounded-full text-[#5f6368] hover:bg-[#f1f3f4] hover:text-[#1f1f1f] transition"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Modal Body: Split View (Thumbnail Left, Text Right) */}
        <div className="flex-1 flex overflow-hidden bg-[#ffffff]">
          {/* Left: High-Res Render / Thumbnail */}
          <div className="w-1/2 p-4 border-r border-[#e0e0e0] flex flex-col items-center justify-center bg-[#f0f4f9] overflow-auto">
            {pageData?.thumbnail_available ? (
              <img
                src={thumbnailUrl}
                alt={`Page ${currentPage}`}
                className="max-h-full max-w-full object-contain rounded-lg shadow-md border border-[#dadce0] bg-white"
                onError={(e) => {
                  (e.target as HTMLElement).style.display = 'none';
                }}
              />
            ) : (
              <div className="text-center text-[#70757a] text-xs">
                <FileText className="w-12 h-12 mx-auto mb-2 text-[#dadce0]" />
                <p>Thumbnail preview rendering</p>
              </div>
            )}
          </div>

          {/* Right: Extracted OCR / Digital Text */}
          <div className="w-1/2 p-5 flex flex-col overflow-hidden bg-white">
            <div className="flex items-center justify-between pb-3 border-b border-[#e0e0e0]">
              <span className="text-xs font-semibold text-[#1f1f1f]">
                Extracted Text & Passage Chunks
              </span>
              <button
                onClick={handleCopyText}
                className="flex items-center space-x-1 px-2.5 py-1 rounded-full text-xs font-medium text-[#1a73e8] bg-[#e8f0fe] hover:bg-[#d2e3fc] transition border border-[#c2e7ff]"
              >
                {copied ? (
                  <>
                    <Check className="w-3.5 h-3.5 text-emerald-600" />
                    <span className="text-emerald-600">Copied</span>
                  </>
                ) : (
                  <>
                    <Copy className="w-3.5 h-3.5" />
                    <span>Copy Page Text</span>
                  </>
                )}
              </button>
            </div>

            <div className="flex-1 overflow-y-auto mt-3 pr-2">
              {isLoading ? (
                <div className="h-full flex items-center justify-center text-xs text-[#5f6368]">
                  Loading page data...
                </div>
              ) : pageData?.extracted_text ? (
                <pre className="text-xs text-[#1f1f1f] whitespace-pre-wrap font-sans leading-relaxed selection:bg-[#d2e3fc]">
                  {pageData.extracted_text}
                </pre>
              ) : (
                <div className="h-full flex items-center justify-center text-xs text-[#70757a] italic">
                  No text extracted for this page.
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};