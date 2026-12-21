export interface Notebook {
  id: string;
  name: string;
  description?: string;
  document_count: number;
  created_at: string;
  updated_at: string;
}

export interface DocumentPage {
  id: string;
  document_id: string;
  page_number: number;
  extracted_text: string;
  is_scanned: boolean;
  ocr_applied: boolean;
  ocr_engine?: string;
  thumbnail_path?: string;
}

export interface DocumentItem {
  id: string;
  notebook_id?: string;
  filename: string;
  file_type: string;
  file_size: number;
  sha256: string;
  page_count: number;
  ocr_engine: string;
  processing_status: 'pending' | 'processing' | 'completed' | 'failed';
  error_message?: string;
  created_at: string;
  updated_at: string;
  pages?: DocumentPage[];
}

export interface CitationItem {
  citation_index: number;
  document_id: string;
  filename: string;
  page_number: number;
  snippet: string;
}

export interface ChatMessage {
  id?: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  citations?: CitationItem[];
  created_at?: string;
}

export interface Conversation {
  id: string;
  notebook_id?: string;
  title: string;
  rag_enabled?: boolean;
  created_at: string;
  updated_at: string;
  messages: ChatMessage[];
}

export interface OCREngineInfo {
  id: string;
  name: string;
  description: string;
  is_available: boolean;
  requires_cloud: boolean;
  notes?: string;
}

export interface OCRSettings {
  current_engine: 'local' | 'baidu';
  has_baidu_credentials: boolean;
  baidu_monthly_limit: number;
  baidu_current_month_used: number;
  baidu_remaining_pages: number;
  baidu_free_quota: number;
  cloud_consent_given: boolean;
}

export interface OCRUsage {
  current_month: string;
  baidu_used: number;
  baidu_limit: number;
  local_used: number;
  disclaimer: string;
}

export interface ModelInfo {
  name: string;
  size?: string;
  modified_at?: string;
  is_installed: boolean;
  is_recommended: boolean;
  description?: string;
}

export interface ModelsOverview {
  runtime_installed: boolean;
  runtime_version?: string;
  current_model: string;
  available_models: ModelInfo[];
  error?: string;
}

export interface ItemFieldComparison {
  field_name: string;
  req_value: string;
  po_value: string;
  status: string;
  difference_summary: string;
  req_evidence?: string;
  req_page?: number;
  po_evidence?: string;
  po_page?: number;
}

export interface ItemComparisonResult {
  item_id: string;
  item_name: string;
  matched_item_name: string;
  overall_status: string;
  field_comparisons: Record<string, ItemFieldComparison>;
  manual_review_required: boolean;
  review_reason?: string;
}

export interface DocumentClassification {
  upload_label: string;
  detected_type: string;
  confidence: number;
  requires_confirmation: boolean;
  evidence_signals: string[];
  detection_method: string;
}

export interface AdaptiveFinding {
  finding_id: string;
  category: string;
  aspect: string;
  status: string;
  req_or_offer_value: string;
  po_value: string;
  req_source_doc: string;
  req_page?: number | null;
  req_source_text: string;
  po_source_doc: string;
  po_page?: number | null;
  po_source_text: string;
  normalized_interpretation: string;
  comparison_explanation: string;
  relationship_type?: string | null;
  confidence: number;
  needs_review: boolean;
}

export interface DocumentMetadataSummary {
  source_doc_id: string;
  document_name: string;
  upload_label: string;
  detected_type: string;
  classification_confidence: number;
  requires_confirmation: boolean;
  document_number: string;
  document_date: string;
  page_count?: number | null;
  vendor_name: string;
  buyer_name: string;
}

export interface StructuredComparisonRow {
  row_id: string;
  comparison_field: string;
  category: string;
  doc_a_value: string;
  doc_b_value: string;
  status: string;
  explanation: string;
  doc_a_source_doc: string;
  doc_a_page?: number | null;
  doc_a_source_text: string;
  doc_a_normalized: string;
  doc_b_source_doc: string;
  doc_b_page?: number | null;
  doc_b_source_text: string;
  doc_b_normalized: string;
  confidence: number;
}

export interface ContractualDifferenceEntry {
  clause_id: string;
  clause_title: string;
  doc_a_summary: string;
  doc_b_summary: string;
  finding: string;
  explanation: string;
  doc_a_source_doc: string;
  doc_a_page?: number | null;
  doc_a_source_text: string;
  doc_b_source_doc: string;
  doc_b_page?: number | null;
  doc_b_source_text: string;
  confidence: number;
}

export interface PendingVerificationItem {
  item_id: string;
  topic: string;
  status: string;
  affected_document: string;
  page_number?: number | null;
  source_text: string;
  reason: string;
}

export interface OverallInitialStatus {
  technical_scope_assessment: string;
  commercial_terms_assessment: string;
  pending_verification_assessment: string;
  overall_conclusion: string;
}

export interface HumanComparisonReport {
  title: string;
  status_banner: string;
  document_a: DocumentMetadataSummary;
  document_b: DocumentMetadataSummary;
  technical_comparison: StructuredComparisonRow[];
  commercial_differences: StructuredComparisonRow[];
  contractual_differences: ContractualDifferenceEntry[];
  unverified_information: PendingVerificationItem[];
  overall_initial_status: OverallInitialStatus;
}

export interface POComparisonReport {
  comparison_id: string;
  created_at: string;
  requirement_doc_name: string;
  po_doc_name: string;
  overall_status: string;
  total_matched: number;
  total_mismatched: number;
  total_missing_in_po: number;
  total_extra_in_po: number;
  total_needs_review: number;
  items: ItemComparisonResult[];
  doc1_classification?: DocumentClassification | null;
  doc2_classification?: DocumentClassification | null;
  executive_summary?: Record<string, any>;
  findings?: AdaptiveFinding[];
  structured_report?: HumanComparisonReport | null;
  category_counts?: Record<string, Record<string, number>>;
  status_counts?: Record<string, number>;
  disclaimer: string;
  privacy_notice: string;
}
