import React, { useState, useRef } from 'react';
import { Upload, FileUp, X, CheckCircle, AlertTriangle, Loader2, FileText } from 'lucide-react';

interface DocumentUploaderProps {
  onUpload: (files: File[]) => Promise<void>;
  isUploading: boolean;
  ocrEngine: string;
}

export const DocumentUploader: React.FC<DocumentUploaderProps> = ({
  onUpload,
  isUploading,
  ocrEngine
}) => {
  const [isDragOver, setIsDragOver] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleDrop = async (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragOver(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      await onUpload(Array.from(e.dataTransfer.files));
    }
  };

  const handleFileInput = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      await onUpload(Array.from(e.target.files));
    }
  };

  return (
    <div
      onDragOver={(e) => { e.preventDefault(); setIsDragOver(true); }}
      onDragLeave={() => setIsDragOver(false)}
      onDrop={handleDrop}
      className={`relative border-2 border-dashed rounded-2xl p-8 text-center transition-all ${
        isDragOver
          ? 'border-[#1a73e8] bg-[#e8f0fe]/40'
          : 'border-[#dadce0] hover:border-[#1a73e8] bg-[#f8f9fa]'
      }`}
    >
      <input
        ref={fileInputRef}
        type="file"
        multiple
        accept=".pdf,.png,.jpg,.jpeg,.tiff,.tif,.docx,.pptx,.xlsx,.txt,.md"
        onChange={handleFileInput}
        className="hidden"
      />

      <div className="flex flex-col items-center justify-center space-y-3">
        <div className="w-12 h-12 rounded-full bg-[#e8f0fe] flex items-center justify-center text-[#1a73e8] shadow-2xs">
          {isUploading ? (
            <Loader2 className="w-6 h-6 animate-spin text-[#1a73e8]" />
          ) : (
            <FileUp className="w-6 h-6 text-[#1a73e8]" />
          )}
        </div>

        <div>
          <p className="text-sm font-semibold text-[#1f1f1f]">
            {isUploading ? 'Uploading and indexing document...' : 'Upload Sources to Notebook'}
          </p>
          <p className="text-xs text-[#5f6368] mt-1">
            Drag and drop files here, or click to browse
          </p>
          <p className="text-[11px] text-[#70757a] mt-0.5">
            Supported: PDF, Scanned Images, DOCX, PPTX, XLSX, TXT, Markdown
          </p>
        </div>

        <div className="pt-2 flex flex-wrap items-center justify-center gap-2">
          <button
            type="button"
            disabled={isUploading}
            onClick={() => fileInputRef.current?.click()}
            className="px-4 py-2 rounded-full bg-[#1a73e8] hover:bg-[#1557b0] text-white text-xs font-medium transition shadow-sm active:scale-[0.98] disabled:opacity-50"
          >
            Choose Files
          </button>
          <span className="text-[11px] text-[#444746] bg-white border border-[#dadce0] px-3 py-1.5 rounded-full font-medium">
            Active OCR: <strong className="text-[#1a73e8] uppercase">{ocrEngine}</strong>
          </span>
        </div>
      </div>
    </div>
  );
};