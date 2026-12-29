import React, { useState, useEffect } from 'react';
import { TopBar } from './components/TopBar';
import { SourcesPanel } from './components/SourcesPanel';
import { ChatView } from './components/ChatView';
import { DocumentUploader } from './components/DocumentUploader';
import { SettingsModal } from './components/SettingsModal';
import { PageViewerModal } from './components/PageViewerModal';
import { POComparisonView } from './components/POComparisonView';
import { LoginView } from './components/LoginView';
import {
  Notebook, DocumentItem, ChatMessage, CitationItem, OCRSettings, ModelsOverview
} from './types';
import { api, AuthUser, getAuthToken, onUnauthorized } from './services/api';
import { X } from 'lucide-react';

export const App: React.FC = () => {
  const [notebooks, setNotebooks] = useState<Notebook[]>([]);
  const [activeNotebook, setActiveNotebook] = useState<Notebook | null>(null);
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [allDocsCount, setAllDocsCount] = useState(0);

  // Theme State (Dark / Light Mode)
  const [isDarkMode, setIsDarkMode] = useState<boolean>(() => {
    const saved = localStorage.getItem('opennotebook_theme');
    if (saved) return saved === 'dark';
    return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
  });

  useEffect(() => {
    if (isDarkMode) {
      document.documentElement.classList.add('dark');
      localStorage.setItem('opennotebook_theme', 'dark');
    } else {
      document.documentElement.classList.remove('dark');
      localStorage.setItem('opennotebook_theme', 'light');
    }
  }, [isDarkMode]);

  // Chat State
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [activeConversationId, setActiveConversationId] = useState<string | undefined>(undefined);
  const [ragEnabled, setRagEnabled] = useState<boolean>(true);
  const [isChatLoading, setIsChatLoading] = useState(false);
  const [selectedCitation, setSelectedCitation] = useState<CitationItem | null>(null);

  // Layout State
  const [isSourcesCollapsed, setIsSourcesCollapsed] = useState(false);
  const [activeView, setActiveView] = useState<'notebook' | 'po_comparison'>('notebook');

  // Auth State
  const [authReady, setAuthReady] = useState(false);
  const [authRequired, setAuthRequired] = useState(false);
  const [bootstrapRequired, setBootstrapRequired] = useState(false);
  const [currentUser, setCurrentUser] = useState<AuthUser | null>(null);

  // Settings & Models State
  const [ocrSettings, setOcrSettings] = useState<OCRSettings | null>(null);
  const [modelsData, setModelsData] = useState<ModelsOverview | null>(null);
  const [isSettingsOpen, setIsSettingsOpen] = useState(false);

  // Upload & Viewer Modals
  const [isUploadModalOpen, setIsUploadModalOpen] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [viewerState, setViewerState] = useState<{
    isOpen: boolean;
    docId: string;
    pageNumber: number;
    filename?: string;
  }>({
    isOpen: false,
    docId: '',
    pageNumber: 1
  });

  useEffect(() => {
    onUnauthorized(() => {
      setCurrentUser(null);
      setAuthRequired(true);
    });
    checkSessionAndInit();
  }, []);

  const checkSessionAndInit = async () => {
    try {
      const st = await api.getAuthStatus();
      setBootstrapRequired(st.bootstrap_required);
      if (st.auth_enabled) {
        const token = getAuthToken();
        if (!token) {
          setAuthRequired(true);
          setAuthReady(true);
          return;
        }
        try {
          const me = await api.getMe();
          setCurrentUser(me);
          setAuthRequired(false);
        } catch {
          api.logout();
          setAuthRequired(true);
          setAuthReady(true);
          return;
        }
      }
      setAuthReady(true);
      await initApp();
    } catch {
      setAuthReady(true);
      await initApp();
    }
  };

  useEffect(() => {
    if (!authReady || authRequired) return;
    loadDocuments();
    loadConversations();
  }, [activeNotebook, authReady, authRequired]);

  // Auto-poll document status while any document is indexing
  useEffect(() => {
    const hasIndexing = documents.some(
      d => d.processing_status === 'pending' || d.processing_status === 'processing'
    );
    if (!hasIndexing) return;

    const interval = setInterval(() => {
      loadDocuments();
    }, 2500);

    return () => clearInterval(interval);
  }, [documents, activeNotebook]);

  const initApp = async () => {
    try {
      const [nbs, docs, ocr, models] = await Promise.all([
        api.getNotebooks(),
        api.getDocuments(),
        api.getOcrSettings(),
        api.getModels()
      ]);
      setNotebooks(nbs);
      setAllDocsCount(docs.length);
      setDocuments(docs);
      setOcrSettings(ocr);
      setModelsData(models);

      // Select first notebook if available
      if (nbs.length > 0) {
        setActiveNotebook(nbs[0]);
      }
    } catch (err) {
      console.error('App init error:', err);
    }
  };

  const loadDocuments = async () => {
    try {
      const docs = await api.getDocuments(activeNotebook ? activeNotebook.id : undefined);
      setDocuments(docs);
      if (!activeNotebook) setAllDocsCount(docs.length);
    } catch (err) {
      console.error('Failed to load documents:', err);
    }
  };

  const loadConversations = async () => {
    try {
      const convs = await api.getConversations(activeNotebook ? activeNotebook.id : undefined);
      if (convs.length > 0) {
        setActiveConversationId(convs[0].id);
        setMessages(convs[0].messages || []);
        setRagEnabled(convs[0].rag_enabled ?? true);
      } else {
        setActiveConversationId(undefined);
        setMessages([]);
        setRagEnabled(true);
      }
    } catch (err) {
      console.error('Failed to load conversations:', err);
    }
  };

  const handleRefreshModel = async () => {
    try {
      const m = await api.getModels(true);
      setModelsData(m);
    } catch (err) {
      console.error('Failed to refresh model status:', err);
    }
  };

  const handleCreateNotebook = async () => {
    const name = prompt('Enter a name for the new notebook:');
    if (!name || !name.trim()) return;
    try {
      const created = await api.createNotebook(name.trim());
      setNotebooks(prev => [created, ...prev]);
      setActiveNotebook(created);
    } catch (err: any) {
      alert(`Error creating notebook: ${err.message}`);
    }
  };

  const handleRenameNotebook = async (id: string, newName: string) => {
    try {
      const updated = await api.updateNotebook(id, newName);
      setNotebooks(prev => prev.map(n => n.id === id ? updated : n));
      if (activeNotebook?.id === id) {
        setActiveNotebook(updated);
      }
    } catch (err: any) {
      alert(`Error renaming notebook: ${err.message}`);
    }
  };

  const handleDeleteNotebook = async (id: string) => {
    try {
      await api.deleteNotebook(id);
      const remaining = notebooks.filter(n => n.id !== id);
      setNotebooks(remaining);
      if (activeNotebook?.id === id) {
        setActiveNotebook(remaining.length > 0 ? remaining[0] : null);
      }
    } catch (err: any) {
      alert(`Error deleting notebook: ${err.message}`);
    }
  };

  const handleUploadFiles = async (files: File[]) => {
    setIsUploading(true);
    try {
      await api.uploadDocuments(
        files,
        activeNotebook?.id,
        ocrSettings?.current_engine || 'local'
      );
      await loadDocuments();
      setIsUploadModalOpen(false);
    } catch (err: any) {
      alert(`Upload error: ${err.message}`);
    } finally {
      setIsUploading(false);
    }
  };

  const handleCreateNote = async () => {
    const title = prompt('Enter a title for your note:');
    if (!title || !title.trim()) return;
    const content = prompt('Enter text for your note:');
    if (!content) return;
    const blob = new Blob([content], { type: 'text/plain' });
    const file = new File([blob], `${title.trim()}.txt`, { type: 'text/plain' });
    await handleUploadFiles([file]);
  };

  const handleDeleteDocument = async (id: string) => {
    try {
      await api.deleteDocument(id);
      await loadDocuments();
    } catch (err: any) {
      alert(`Delete error: ${err.message}`);
    }
  };

  const handleReprocessDocument = async (id: string) => {
    try {
      await api.reprocessDocument(id, ocrSettings?.current_engine);
      await loadDocuments();
    } catch (err: any) {
      alert(`Reprocess error: ${err.message}`);
    }
  };

  const handleToggleRag = async (enabled: boolean) => {
    setRagEnabled(enabled);
    if (activeConversationId) {
      try {
        await api.updateConversationMode(activeConversationId, enabled);
      } catch (e) {
        console.warn('Could not update conversation mode on server:', e);
      }
    }
  };

  const handleSendMessage = async (question: string) => {
    setIsChatLoading(true);
    // Optimistic user message
    setMessages(prev => [...prev, { role: 'user', content: question }]);

    try {
      const res = await api.chat({
        question,
        notebook_id: activeNotebook?.id,
        conversation_id: activeConversationId,
        model_name: modelsData?.current_model,
        rag_enabled: ragEnabled
      });

      setActiveConversationId(res.conversation_id);
      setMessages(prev => [
        ...prev,
        {
          role: 'assistant',
          content: res.answer,
          citations: res.citations
        }
      ]);
    } catch (err: any) {
      setMessages(prev => [
        ...prev,
        {
          role: 'assistant',
          content: `⚠️ Failed to get answer: ${err.message}. Please check if the local AI model or document retrieval is accessible.`
        }
      ]);
    } finally {
      setIsChatLoading(false);
    }
  };

  const handleOpenPageViewer = (docId: string, pageNumber: number) => {
    const doc = documents.find(d => d.id === docId);
    setViewerState({
      isOpen: true,
      docId,
      pageNumber,
      filename: doc?.filename
    });
  };

  const handleLogout = () => {
    api.logout();
    setCurrentUser(null);
    setAuthRequired(true);
  };

  if (!authReady) {
    return (
      <div className="min-h-screen w-screen flex items-center justify-center bg-[#f8f9fa] dark:bg-[#0e1017] text-xs text-[#5f6368]">
        Connecting to OpenNotebook AI server...
      </div>
    );
  }

  if (authRequired) {
    return (
      <LoginView
        bootstrapRequired={bootstrapRequired}
        onLoginSuccess={async (user) => {
          setCurrentUser(user);
          setAuthRequired(false);
          await initApp();
        }}
      />
    );
  }

  return (
    <div className={`flex flex-col h-screen w-screen overflow-hidden transition-colors ${
      isDarkMode ? 'dark bg-[#0e1017] text-[#f1f3f4]' : 'bg-[#ffffff] text-[#1f1f1f]'
    }`}>
      {/* 1. Top Navigation Bar (Full Width) */}
      <TopBar
        notebooks={notebooks}
        activeNotebook={activeNotebook}
        onSelectNotebook={setActiveNotebook}
        onCreateNotebook={handleCreateNotebook}
        onDeleteNotebook={handleDeleteNotebook}
        onRenameNotebook={handleRenameNotebook}
        onOpenSettings={() => setIsSettingsOpen(true)}
        currentModel={modelsData?.current_model || 'llama3.2:3b'}
        isDarkMode={isDarkMode}
        onToggleTheme={() => setIsDarkMode(prev => !prev)}
        activeView={activeView}
        onSelectView={setActiveView}
        currentUser={currentUser}
        onLogout={handleLogout}
      />

      {/* 2. Main Body: Switch between Notebook Intelligence and PO Comparison */}
      {activeView === 'po_comparison' ? (
        <POComparisonView />
      ) : (
        <div className="flex flex-1 overflow-hidden">
          {/* Left: Sources Panel */}
          <SourcesPanel
            documents={documents}
            selectedCitation={selectedCitation}
            onSelectCitation={setSelectedCitation}
            onOpenPageViewer={handleOpenPageViewer}
            onDeleteDocument={handleDeleteDocument}
            onReprocessDocument={handleReprocessDocument}
            onAddSourcesClick={() => setIsUploadModalOpen(true)}
            onCreateNoteClick={handleCreateNote}
            isCollapsed={isSourcesCollapsed}
            onToggleCollapse={() => setIsSourcesCollapsed(!isSourcesCollapsed)}
          />

          {/* Center: Main Notebook Canvas / Chat */}
          <ChatView
            messages={messages}
            onSendMessage={handleSendMessage}
            isLoading={isChatLoading}
            onSelectCitation={setSelectedCitation}
            onOpenPageViewer={handleOpenPageViewer}
            documentsCount={documents.length}
            currentModel={modelsData?.current_model || 'llama3.2:3b'}
            isOllamaRunning={modelsData?.runtime_installed ?? false}
            onRefreshModel={handleRefreshModel}
            ragEnabled={ragEnabled}
            onToggleRag={handleToggleRag}
          />
        </div>
      )}

      {/* Upload Sources Modal */}
      {isUploadModalOpen && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white dark:bg-[#1a1c29] border border-[#dadce0] dark:border-[#2e3247] rounded-2xl w-full max-w-lg p-6 space-y-4 shadow-2xl relative animate-in fade-in zoom-in-95 duration-150">
            <button
              onClick={() => setIsUploadModalOpen(false)}
              className="absolute right-4 top-4 p-1.5 rounded-full text-[#5f6368] dark:text-[#94a3b8] hover:text-[#1f1f1f] dark:hover:text-white hover:bg-[#f1f3f4] dark:hover:bg-[#25283b] transition"
            >
              <X className="w-4 h-4" />
            </button>
            <div>
              <h3 className="text-base font-semibold text-[#1f1f1f] dark:text-white">
                Add Sources to {activeNotebook ? `"${activeNotebook.name}"` : 'Notebook'}
              </h3>
              <p className="text-xs text-[#5f6368] dark:text-[#94a3b8] mt-0.5">
                Upload files to index text, run local OCR, and generate neural vector citations.
              </p>
            </div>
            <DocumentUploader
              onUpload={handleUploadFiles}
              isUploading={isUploading}
              ocrEngine={ocrSettings?.current_engine || 'local'}
            />
          </div>
        </div>
      )}

      {/* Settings Modal */}
      <SettingsModal
        isOpen={isSettingsOpen}
        onClose={() => setIsSettingsOpen(false)}
        onSettingsChanged={initApp}
      />

      {/* Page-Level Document Viewer Modal */}
      <PageViewerModal
        isOpen={viewerState.isOpen}
        onClose={() => setViewerState(prev => ({ ...prev, isOpen: false }))}
        documentId={viewerState.docId}
        initialPageNumber={viewerState.pageNumber}
        documentFilename={viewerState.filename}
      />
    </div>
  );
};

export default App;