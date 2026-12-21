import React, { useState, useRef, useEffect } from 'react';
import {
  ArrowUp, Sparkles, SlidersHorizontal, BookOpen, ExternalLink,
  Copy, Check, AlertCircle, RefreshCw, User, Bot, CornerDownLeft
} from 'lucide-react';
import { ChatMessage, CitationItem } from '../types';

interface ChatViewProps {
  messages: ChatMessage[];
  onSendMessage: (question: string) => Promise<void>;
  isLoading: boolean;
  onSelectCitation: (citation: CitationItem) => void;
  onOpenPageViewer: (docId: string, pageNumber: number) => void;
  documentsCount: number;
  currentModel: string;
  isOllamaRunning?: boolean;
  onRefreshModel?: () => void;
  ragEnabled: boolean;
  onToggleRag: (enabled: boolean) => void;
}

export const ChatView: React.FC<ChatViewProps> = ({
  messages,
  onSendMessage,
  isLoading,
  onSelectCitation,
  onOpenPageViewer,
  documentsCount,
  currentModel,
  isOllamaRunning = false,
  onRefreshModel,
  ragEnabled,
  onToggleRag
}) => {
  const [input, setInput] = useState('');
  const [copiedIndex, setCopiedIndex] = useState<number | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isLoading]);

  const handleSubmit = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!input.trim() || isLoading) return;
    const text = input.trim();
    setInput('');
    await onSendMessage(text);
  };

  const handleCardClick = (promptText: string) => {
    setInput(promptText);
  };

  const handleCopy = (content: string, idx: number) => {
    navigator.clipboard.writeText(content);
    setCopiedIndex(idx);
    setTimeout(() => setCopiedIndex(null), 2000);
  };

  // Helper to render citation tags like [1], [2] as interactive clickable badges
  const renderMessageContent = (msg: ChatMessage) => {
    const parts = msg.content.split(/(\[\d+\])/g);
    return (
      <div className="space-y-2 leading-relaxed text-[14px] text-[#1f1f1f] dark:text-[#f1f3f4]">
        {parts.map((part, pIdx) => {
          const match = part.match(/\[(\d+)\]/);
          if (match && msg.citations && msg.citations.length > 0) {
            const citIndex = parseInt(match[1], 10);
            const foundCitation = msg.citations.find(c => c.citation_index === citIndex);
            if (foundCitation) {
              return (
                <button
                  key={pIdx}
                  onClick={() => {
                    onSelectCitation(foundCitation);
                    onOpenPageViewer(foundCitation.document_id, foundCitation.page_number);
                  }}
                  title={`Source: ${foundCitation.filename} (Page ${foundCitation.page_number}) - Click to preview`}
                  className="inline-flex items-center mx-1 px-1.5 py-0.5 rounded-md bg-[#e8f0fe] dark:bg-[#1e293b] hover:bg-[#d2e3fc] dark:hover:bg-[#334155] text-[#1a73e8] dark:text-[#60a5fa] font-semibold text-xs transition border border-[#c2e7ff] dark:border-[#38bdf8]/30 align-baseline"
                >
                  [{citIndex}]
                </button>
              );
            }
          }
          return <span key={pIdx} className="whitespace-pre-wrap">{part}</span>;
        })}
      </div>
    );
  };

  return (
    <div className="flex-1 flex flex-col h-[calc(100vh-56px)] bg-[#ffffff] dark:bg-[#0e1017] relative overflow-hidden transition-colors">
      {/* Scrollable Canvas */}
      <div className="flex-1 overflow-y-auto px-6 py-8 pb-32">
        <div className="max-w-3xl mx-auto">
          {messages.length === 0 ? (
            /* Blank Canvas Hero State */
            <div className="pt-6 pb-12 animate-in fade-in duration-300">
              {/* Emoji Icon */}
              <div className="text-4xl mb-4 select-none">
                {ragEnabled ? '👋' : '💬'}
              </div>

              {/* Headline */}
              <h1 className="text-3xl sm:text-4xl font-normal text-[#1f1f1f] dark:text-white tracking-tight leading-tight mb-3">
                <span className="font-light text-[#1f1f1f] dark:text-white">|</span>
                {ragEnabled ? "Let's start your notebook..." : "General AI Chat..."}
              </h1>

              {/* Subtitle */}
              <p className="text-[15px] text-[#444746] dark:text-[#94a3b8] leading-relaxed max-w-2xl mb-8">
                {ragEnabled
                  ? "This is your blank canvas to understand, create, or make progress on something new. I can help you get started or you can go ahead and add your own sources."
                  : "Direct chat with your local AI model. Ask general questions, brainstorm ideas, request explanations, write code, or have an open conversation — no documents required."}
              </p>

              {/* Quick-Start Section */}
              <div className="space-y-3">
                <p className="text-sm font-semibold text-[#1f1f1f] dark:text-[#e2e8f0]">
                  {ragEnabled
                    ? "What would you like this notebook to help you do?"
                    : "Try asking a general question:"}
                </p>

                {/* 3 Suggestion Cards */}
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-1">
                  {/* Card 1 */}
                  <div
                    onClick={() =>
                      handleCardClick(
                        ragEnabled
                          ? "Explain the fundamental concepts and key principles from these notes."
                          : "What is artificial intelligence and how do modern neural networks work?"
                      )
                    }
                    className="p-4 rounded-2xl bg-[#f8f9fa] dark:bg-[#161824] hover:bg-[#f1f3f4] dark:hover:bg-[#1e2133] border border-[#e0e3e7] dark:border-[#282b3d] hover:border-[#dadce0] dark:hover:border-[#383d57] transition-all cursor-pointer flex flex-col justify-between min-h-[96px] shadow-2xs group"
                  >
                    <p className="text-sm font-medium text-[#1f1f1f] dark:text-[#e2e8f0] group-hover:text-[#0b57d0] dark:group-hover:text-[#60a5fa] transition-colors">
                      {ragEnabled ? "Learn about a new topic" : "Explain Artificial Intelligence"}
                    </p>
                    <div className="text-[#70757a] dark:text-[#64748b] text-sm font-mono tracking-widest mt-3">
                      ‹ ›
                    </div>
                  </div>

                  {/* Card 2 */}
                  <div
                    onClick={() =>
                      handleCardClick(
                        ragEnabled
                          ? "Create a comprehensive study guide and key summary from the uploaded documents."
                          : "Write a clean Python script demonstrating object-oriented principles."
                      )
                    }
                    className="p-4 rounded-2xl bg-[#f8f9fa] dark:bg-[#161824] hover:bg-[#f1f3f4] dark:hover:bg-[#1e2133] border border-[#e0e3e7] dark:border-[#282b3d] hover:border-[#dadce0] dark:hover:border-[#383d57] transition-all cursor-pointer flex flex-col justify-between min-h-[96px] shadow-2xs group"
                  >
                    <p className="text-sm font-medium text-[#1f1f1f] dark:text-[#e2e8f0] group-hover:text-[#0b57d0] dark:group-hover:text-[#60a5fa] transition-colors">
                      {ragEnabled ? "Create something new" : "Write a Python Program"}
                    </p>
                    <div className="text-[#70757a] dark:text-[#64748b] text-sm font-mono tracking-widest mt-3">
                      ‹ ›
                    </div>
                  </div>

                  {/* Card 3 */}
                  <div
                    onClick={() =>
                      handleCardClick(
                        ragEnabled
                          ? "Summarize the main findings, methodologies, and actionable conclusions."
                          : "Give me 5 creative ideas for a productive daily routine."
                      )
                    }
                    className="p-4 rounded-2xl bg-[#f8f9fa] dark:bg-[#161824] hover:bg-[#f1f3f4] dark:hover:bg-[#1e2133] border border-[#e0e3e7] dark:border-[#282b3d] hover:border-[#dadce0] dark:hover:border-[#383d57] transition-all cursor-pointer flex flex-col justify-between min-h-[96px] shadow-2xs group"
                  >
                    <p className="text-sm font-medium text-[#1f1f1f] dark:text-[#e2e8f0] group-hover:text-[#0b57d0] dark:group-hover:text-[#60a5fa] transition-colors">
                      {ragEnabled ? "Make progress on a project" : "Brainstorm Creative Ideas"}
                    </p>
                    <div className="text-[#70757a] dark:text-[#64748b] text-sm font-mono tracking-widest mt-3">
                      ‹ ›
                    </div>
                  </div>
                </div>
              </div>
            </div>
          ) : (
            /* Active Conversation Messages */
            <div className="space-y-6 pt-2">
              {messages.map((msg, idx) => (
                <div
                  key={idx}
                  className={`flex flex-col ${msg.role === 'user' ? 'items-end' : 'items-start'} transition-all`}
                >
                  {msg.role === 'user' ? (
                    <div className="max-w-xl bg-[#e8f0fe] dark:bg-[#1e293b] text-[#1f1f1f] dark:text-[#f1f3f4] px-5 py-3 rounded-2xl rounded-br-sm text-[14px] leading-relaxed shadow-2xs border border-[#d2e3fc] dark:border-[#334155]">
                      {msg.content}
                    </div>
                  ) : (
                    <div className="w-full max-w-2xl bg-[#ffffff] dark:bg-[#161824] p-4 sm:p-5 rounded-2xl border border-[#e0e3e7] dark:border-[#282b3d] shadow-xs">
                      {/* Assistant Header */}
                      <div className="flex items-center justify-between pb-2 mb-2 border-b border-[#f1f3f4] dark:border-[#202436]">
                        <div className="flex items-center gap-2">
                          <div className="w-6 h-6 rounded-full bg-[#1a73e8] text-white flex items-center justify-center">
                            <Sparkles className="w-3.5 h-3.5" />
                          </div>
                          <span className="text-xs font-semibold text-[#1f1f1f] dark:text-white">
                            OpenNotebook AI
                          </span>
                          <span className="text-[10px] text-[#5f6368] dark:text-[#94a3b8] font-mono bg-[#f1f3f4] dark:bg-[#1e2133] px-1.5 py-0.5 rounded">
                            {currentModel}
                          </span>
                          {msg.citations && msg.citations.length > 0 ? (
                            <span className="text-[10px] text-emerald-700 dark:text-emerald-400 font-medium bg-emerald-50 dark:bg-emerald-950/40 px-1.5 py-0.5 rounded border border-emerald-200 dark:border-emerald-800">
                              Document Mode
                            </span>
                          ) : (
                            <span className="text-[10px] text-purple-700 dark:text-purple-400 font-medium bg-purple-50 dark:bg-purple-950/40 px-1.5 py-0.5 rounded border border-purple-200 dark:border-purple-800">
                              General Chat
                            </span>
                          )}
                        </div>
                        <button
                          onClick={() => handleCopy(msg.content, idx)}
                          title="Copy answer"
                          className="flex items-center gap-1 text-[11px] text-[#5f6368] dark:text-[#94a3b8] hover:text-[#1f1f1f] dark:hover:text-white px-2 py-1 rounded hover:bg-[#f1f3f4] dark:hover:bg-[#1e2133] transition"
                        >
                          {copiedIndex === idx ? (
                            <>
                              <Check className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" />
                              <span className="text-emerald-600 dark:text-emerald-400 font-medium">Copied</span>
                            </>
                          ) : (
                            <>
                              <Copy className="w-3.5 h-3.5" />
                              <span>Copy</span>
                            </>
                          )}
                        </button>
                      </div>

                      {/* Content with interactive citations */}
                      <div className="text-[14px] text-[#1f1f1f] dark:text-[#e2e8f0]">
                        {renderMessageContent(msg)}
                      </div>

                      {/* Citations footer pills */}
                      {msg.citations && msg.citations.length > 0 && (
                        <div className="mt-4 pt-3 border-t border-[#f1f3f4] dark:border-[#202436] flex flex-wrap items-center gap-1.5">
                          <span className="text-[11px] font-medium text-[#5f6368] dark:text-[#94a3b8] mr-1">
                            Sources:
                          </span>
                          {msg.citations.map((c, cIdx) => (
                            <button
                              key={cIdx}
                              onClick={() => {
                                onSelectCitation(c);
                                onOpenPageViewer(c.document_id, c.page_number);
                              }}
                              className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-[#f1f3f4] dark:bg-[#1e2133] hover:bg-[#e8f0fe] dark:hover:bg-[#25324d] text-[#3c4043] dark:text-[#cbd5e1] hover:text-[#1a73e8] dark:hover:text-[#60a5fa] text-[11px] transition border border-[#dadce0] dark:border-[#2e3247]"
                            >
                              <span className="font-semibold">[{c.citation_index}]</span>
                              <span className="truncate max-w-[120px]">{c.filename}</span>
                              <span className="text-[#70757a] dark:text-[#64748b]">p.{c.page_number}</span>
                            </button>
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              ))}

              {/* Loading Indicator */}
              {isLoading && (
                <div className="flex items-center gap-2.5 text-xs text-[#5f6368] dark:text-[#94a3b8] p-4 bg-[#f8f9fa] dark:bg-[#161824] rounded-2xl border border-[#e0e3e7] dark:border-[#282b3d] max-w-md animate-pulse">
                  <Sparkles className="w-4 h-4 text-[#1a73e8] animate-spin" />
                  <span>
                    {ragEnabled
                      ? `Synthesizing answer from your documents with ${currentModel}...`
                      : `Thinking with ${currentModel} (General Chat)...`}
                  </span>
                </div>
              )}

              <div ref={messagesEndRef} />
            </div>
          )}
        </div>
      </div>

      {/* Floating Bottom Input Bar */}
      <div className="absolute bottom-0 left-0 right-0 p-4 bg-gradient-to-t from-white dark:from-[#0e1017] via-white/95 dark:via-[#0e1017]/95 to-transparent flex flex-col items-center pointer-events-auto">
        {/* RAG Mode ON/OFF Toggle Bar */}
        <div className="w-full max-w-2xl flex items-center justify-between mb-2.5 px-1 select-none">
          <div className="inline-flex p-0.5 rounded-full bg-[#f1f3f4] dark:bg-[#1a1d2d] border border-[#dadce0] dark:border-[#2e3247] shadow-2xs">
            <button
              type="button"
              onClick={() => onToggleRag(true)}
              className={`flex items-center gap-1.5 px-3 py-1 rounded-full text-xs transition-all ${
                ragEnabled
                  ? 'bg-white dark:bg-[#1e293b] text-[#1a73e8] dark:text-[#60a5fa] font-semibold shadow-xs'
                  : 'text-[#5f6368] dark:text-[#94a3b8] hover:text-[#1f1f1f] dark:hover:text-white font-medium'
              }`}
              title="Answers grounded in uploaded documents"
            >
              <span className={`w-2 h-2 rounded-full ${ragEnabled ? 'bg-emerald-500 animate-pulse' : 'bg-gray-400'}`} />
              <span>Document Mode</span>
              <span className="text-[10px] px-1.5 py-0.2 rounded-full bg-[#e8f0fe] dark:bg-[#1e293b] text-[#1a73e8] dark:text-[#60a5fa] font-semibold">
                RAG ON
              </span>
            </button>
            <button
              type="button"
              onClick={() => onToggleRag(false)}
              className={`flex items-center gap-1.5 px-3 py-1 rounded-full text-xs transition-all ${
                !ragEnabled
                  ? 'bg-white dark:bg-[#2e1065] text-[#7c3aed] dark:text-[#c084fc] font-semibold shadow-xs'
                  : 'text-[#5f6368] dark:text-[#94a3b8] hover:text-[#1f1f1f] dark:hover:text-white font-medium'
              }`}
              title="Chat directly with your local AI model without documents"
            >
              <span className={`w-2 h-2 rounded-full ${!ragEnabled ? 'bg-purple-500 animate-pulse' : 'bg-gray-400'}`} />
              <span>General Chat</span>
              <span className="text-[10px] px-1.5 py-0.2 rounded-full bg-[#f3e8ff] dark:bg-[#3b0764] text-[#7c3aed] dark:text-[#d8b4fe] font-semibold">
                RAG OFF
              </span>
            </button>
          </div>

          <span className="text-[11px] text-[#5f6368] dark:text-[#94a3b8] hidden sm:inline font-medium">
            {ragEnabled
              ? '📄 Answers grounded in uploaded documents'
              : '💬 Chat directly with your local AI model'}
          </span>
        </div>

        <form
          onSubmit={handleSubmit}
          className="w-full max-w-2xl bg-[#f0f4f9] dark:bg-[#181a26] hover:bg-white dark:hover:bg-[#1e2133] focus-within:bg-white dark:focus-within:bg-[#1e2133] rounded-full border border-[#dadce0] dark:border-[#2e3247] focus-within:border-[#1a73e8] dark:focus-within:border-[#60a5fa] focus-within:shadow-md transition-all px-4 py-2 flex items-center gap-3 shadow-xs"
        >
          {/* Left tuning slider icon */}
          <button
            type="button"
            title="Model Tuning"
            className="text-[#5f6368] dark:text-[#94a3b8] hover:text-[#1f1f1f] dark:hover:text-white p-1 rounded-full transition"
          >
            <SlidersHorizontal className="w-4 h-4" />
          </button>

          {/* Input Field */}
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={ragEnabled ? "Ask a question about your documents..." : "Ask anything (general knowledge, coding, brainstorming)..."}
            className="flex-1 bg-transparent border-none text-[14px] text-[#1f1f1f] dark:text-white placeholder-[#5f6368] dark:placeholder-[#64748b] focus:outline-none"
          />

          {/* Source Count or General Chat Pill */}
          {ragEnabled ? (
            <span className="text-xs text-[#70757a] dark:text-[#64748b] font-medium whitespace-nowrap select-none">
              {documentsCount} {documentsCount === 1 ? 'source' : 'sources'}
            </span>
          ) : (
            <span className="text-xs text-[#7c3aed] dark:text-[#c084fc] font-medium whitespace-nowrap select-none bg-[#f3e8ff] dark:bg-[#3b0764]/50 px-2 py-0.5 rounded-full">
              Direct AI
            </span>
          )}

          {/* Send Button */}
          <button
            type="submit"
            disabled={!input.trim() || isLoading}
            className={`w-8 h-8 rounded-full flex items-center justify-center transition-all ${
              input.trim() && !isLoading
                ? 'bg-[#1a73e8] text-white hover:bg-[#1557b0] shadow-sm'
                : 'bg-[#dadce0] dark:bg-[#2e3247] text-[#70757a] dark:text-[#64748b] cursor-not-allowed'
            }`}
          >
            <ArrowUp className="w-4 h-4" />
          </button>
        </form>
      </div>
    </div>
  );
};