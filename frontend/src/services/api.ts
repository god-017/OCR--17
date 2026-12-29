import {
  Notebook, DocumentItem, Conversation,
  OCREngineInfo, OCRSettings, OCRUsage, ModelsOverview, CitationItem
} from '../types';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/$/, '');
const TOKEN_STORAGE_KEY = 'opennotebook_access_token';

export interface AuthUser {
  user_id: string;
  username: string;
  full_name: string;
  role: 'admin' | 'analyst' | 'viewer' | string;
  is_active: boolean;
}

export function getAuthToken(): string | null {
  try {
    return sessionStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setAuthToken(token: string | null): void {
  try {
    if (token) {
      sessionStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      sessionStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    // ignore storage errors
  }
}

let unauthorizedHandler: (() => void) | null = null;
export function onUnauthorized(cb: () => void): void {
  unauthorizedHandler = cb;
}

function authHeaders(extra?: HeadersInit): HeadersInit {
  const token = getAuthToken();
  const base: Record<string, string> = {};
  if (token) {
    base['Authorization'] = `Bearer ${token}`;
  }
  if (extra && typeof extra === 'object' && !Array.isArray(extra)) {
    return { ...base, ...(extra as Record<string, string>) };
  }
  return base;
}

async function apiFetch(url: string, options: RequestInit = {}): Promise<Response> {
  const res = await fetch(url, {
    ...options,
    headers: authHeaders(options.headers),
  });
  if (res.status === 401 && unauthorizedHandler && !url.includes('/api/auth/login')) {
    setAuthToken(null);
    unauthorizedHandler();
  }
  return res;
}

async function fetchJson<T>(url: string, options: RequestInit = {}): Promise<T> {
  const res = await apiFetch(url, options);
  if (!res.ok) {
    let errMessage = `Error ${res.status}: ${res.statusText}`;
    try {
      const data = await res.json();
      if (data.detail) errMessage = data.detail;
    } catch {}
    throw new Error(errMessage);
  }
  return res.json();
}

export const api = {
  // Authentication & Session
  async getAuthStatus(): Promise<{ auth_enabled: boolean; bootstrap_required: boolean }> {
    return fetchJson(`${API_BASE}/auth/status`);
  },
  async login(username: string, password: string): Promise<{ access_token: string; token_type: string; user: AuthUser }> {
    const res = await fetchJson<{ access_token: string; token_type: string; user: AuthUser }>(
      `${API_BASE}/auth/login`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password }),
      }
    );
    setAuthToken(res.access_token);
    return res;
  },
  async getMe(): Promise<AuthUser> {
    return fetchJson(`${API_BASE}/auth/me`);
  },
  logout(): void {
    setAuthToken(null);
  },

  // Notebooks
  async getNotebooks(): Promise<Notebook[]> {
    return fetchJson(`${API_BASE}/notebooks`);
  },
  async createNotebook(name: string, description?: string): Promise<Notebook> {
    return fetchJson(`${API_BASE}/notebooks`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, description })
    });
  },
  async updateNotebook(id: string, name: string, description?: string): Promise<Notebook> {
    return fetchJson(`${API_BASE}/notebooks/${id}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, description })
    });
  },
  async deleteNotebook(id: string): Promise<void> {
    const res = await apiFetch(`${API_BASE}/notebooks/${id}`, { method: 'DELETE' });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Delete failed');
    }
  },

  // Documents
  async getDocuments(notebookId?: string): Promise<DocumentItem[]> {
    const url = notebookId ? `${API_BASE}/documents?notebook_id=${notebookId}` : `${API_BASE}/documents`;
    return fetchJson(url);
  },
  async getDocument(id: string): Promise<DocumentItem> {
    return fetchJson(`${API_BASE}/documents/${id}`);
  },
  async uploadDocuments(files: File[], notebookId?: string, ocrEngine?: string): Promise<DocumentItem[]> {
    const formData = new FormData();
    files.forEach(f => formData.append('files', f));
    if (notebookId) formData.append('notebook_id', notebookId);
    if (ocrEngine) formData.append('ocr_engine', ocrEngine);

    const res = await apiFetch(`${API_BASE}/documents/upload`, {
      method: 'POST',
      body: formData
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Upload failed');
    }
    return res.json();
  },
  async deleteDocument(id: string): Promise<void> {
    const res = await apiFetch(`${API_BASE}/documents/${id}`, { method: 'DELETE' });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Delete failed');
    }
  },
  async reprocessDocument(id: string, ocrEngine?: string): Promise<DocumentItem> {
    const url = ocrEngine
      ? `${API_BASE}/documents/${id}/reprocess?ocr_engine=${ocrEngine}`
      : `${API_BASE}/documents/${id}/reprocess`;
    return fetchJson(url, { method: 'POST' });
  },
  async getPagePreview(docId: string, pageNumber: number): Promise<{
    page_number: number;
    extracted_text: string;
    is_scanned: boolean;
    ocr_applied: boolean;
    ocr_engine?: string;
    thumbnail_available: boolean;
  }> {
    return fetchJson(`${API_BASE}/documents/${docId}/pages/${pageNumber}`);
  },
  getThumbnailUrl(docId: string, pageNumber: number): string {
    const token = getAuthToken();
    const base = `${API_BASE}/documents/${docId}/pages/${pageNumber}/thumbnail`;
    return token ? `${base}?token=${encodeURIComponent(token)}` : base;
  },

  // OCR
  async getOcrEngines(): Promise<OCREngineInfo[]> {
    return fetchJson(`${API_BASE}/ocr/engines`);
  },
  async getOcrSettings(): Promise<OCRSettings> {
    return fetchJson(`${API_BASE}/ocr/settings`);
  },
  async updateOcrSettings(settings: {
    engine?: string;
    baidu_monthly_limit?: number;
    cloud_consent_given?: boolean;
  }): Promise<OCRSettings> {
    return fetchJson(`${API_BASE}/ocr/settings`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(settings)
    });
  },
  async saveBaiduCredentials(apiKey: string, secretKey: string): Promise<void> {
    await fetchJson(`${API_BASE}/ocr/baidu/credentials`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ api_key: apiKey, secret_key: secretKey })
    });
  },
  async removeBaiduCredentials(): Promise<void> {
    await fetchJson(`${API_BASE}/ocr/baidu/credentials`, { method: 'DELETE' });
  },
  async validateBaiduCredentials(apiKey?: string, secretKey?: string): Promise<{
    is_valid: boolean;
    message: string;
    access_token_obtained: boolean;
    sample_ocr_tested: boolean;
  }> {
    const body = (apiKey && secretKey) ? JSON.stringify({ api_key: apiKey, secret_key: secretKey }) : undefined;
    return fetchJson(`${API_BASE}/ocr/baidu/validate`, {
      method: 'POST',
      headers: body ? { 'Content-Type': 'application/json' } : {},
      body
    });
  },
  async getOcrUsage(): Promise<OCRUsage> {
    return fetchJson(`${API_BASE}/ocr/usage`);
  },

  // Models (Local LLM)
  async getModels(refresh: boolean = false): Promise<ModelsOverview> {
    return fetchJson(`${API_BASE}/models?refresh=${refresh}`);
  },
  async getModelStatus(refresh: boolean = true): Promise<any> {
    return fetchJson(`${API_BASE}/models/status?refresh=${refresh}`);
  },
  async selectModel(modelName: string): Promise<void> {
    await fetchJson(`${API_BASE}/models/select`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ model_name: modelName })
    });
  },

  // Chat & Conversations
  async chat(params: {
    question: string;
    notebook_id?: string;
    conversation_id?: string;
    model_name?: string;
    rag_enabled?: boolean;
  }): Promise<{
    conversation_id: string;
    message_id: string;
    answer: string;
    citations: CitationItem[];
    grounded: boolean;
    rag_enabled?: boolean;
  }> {
    return fetchJson(`${API_BASE}/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(params)
    });
  },
  async updateConversationMode(conversationId: string, ragEnabled: boolean): Promise<Conversation> {
    return fetchJson(`${API_BASE}/chat/conversations/${conversationId}/mode`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ rag_enabled: ragEnabled })
    });
  },
  async getConversations(notebookId?: string): Promise<Conversation[]> {
    const url = notebookId ? `${API_BASE}/chat/conversations?notebook_id=${notebookId}` : `${API_BASE}/chat/conversations`;
    return fetchJson(url);
  },
  async getConversation(id: string): Promise<Conversation> {
    return fetchJson(`${API_BASE}/chat/conversations/${id}`);
  },
  async deleteConversation(id: string): Promise<void> {
    await apiFetch(`${API_BASE}/chat/conversations/${id}`, { method: 'DELETE' });
  },

  // Purchase Order Comparison
  async comparePOFiles(reqFile: File, poFile: File): Promise<any> {
    const formData = new FormData();
    formData.append('requirement_file', reqFile);
    formData.append('po_file', poFile);

    const res = await apiFetch(`${API_BASE}/po-comparison/compare-files`, {
      method: 'POST',
      body: formData
    });
    if (!res.ok) {
      let msg = `Comparison failed: ${res.statusText}`;
      try {
        const err = await res.json();
        if (err.detail) msg = err.detail;
      } catch {}
      throw new Error(msg);
    }
    return res.json();
  },
  async getPOPrivacyStatus(): Promise<any> {
    return fetchJson(`${API_BASE}/po-comparison/privacy-status`);
  },
  getPOExportUrl(comparisonId: string, format: 'pdf' | 'csv' | 'json'): string {
    const token = getAuthToken();
    const base = `${API_BASE}/po-comparison/reports/${comparisonId}/export/${format}`;
    return token ? `${base}?token=${encodeURIComponent(token)}` : base;
  },
  async chatPOComparison(params: {
    message: string;
    comparison_id?: string;
    history?: { role: string; content: string }[];
    report_context?: any;
  }): Promise<{
    answer: string;
    grounded_in_report: boolean;
    comparison_id?: string;
    model_name: string;
  }> {
    return fetchJson(`${API_BASE}/po-comparison/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(params)
    });
  }
};
