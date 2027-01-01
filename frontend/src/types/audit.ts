export type DocRole = "itemized_bill" | "discharge_summary" | "pharmacy_receipt" | "unreadable";

export type CityTier = "X" | "Y" | "Z";
export type WardCategory = "general" | "semi_private" | "private";

export type JobStatus =
  | "queued"
  | "preprocessing"
  | "extracting"
  | "reconciling"
  | "completed"
  | "failed"
  | "purged";

export type FindingCategory =
  | "arithmetic_mismatch"
  | "total_mismatch"
  | "exact_duplicate"
  | "temporal_ward_mismatch"
  | "temporal_device_mismatch"
  | "lab_unbundling"
  | "nppa_statutory_check"
  | "cghs_advisory_reference";

export interface BoundingBox2D {
  ymin: number;
  xmin: number;
  ymax: number;
  xmax: number;
}

export interface FacilityContext {
  city_tier: CityTier;
  is_nabh: boolean;
  ward_category: WardCategory;
}

export interface QueuedPage {
  id: string;
  file: File;
  previewUrl: string;
  docRole: Exclude<DocRole, "unreadable">;
  originalBytes: number;
  compressedBytes: number;
  maskTopHeader: boolean;
}

export interface PageProgressItem {
  page_index: number;
  doc_role: DocRole;
  status: string;
  quality_ok: boolean;
  blur_score: number;
  width_px: number;
  height_px: number;
  user_notice: string | null;
}

export interface EvidenceRef {
  doc_role: DocRole;
  page_index: number;
  line_index: number | null;
  bbox: BoundingBox2D;
  excerpt: string;
}

export interface AuditFinding {
  id: string;
  category: FindingCategory;
  title: string;
  polite_question: string;
  explanation: string;
  impact_inr: string;
  confidence: number;
  is_statutory_nppa: boolean;
  is_advisory_cghs: boolean;
  evidence: EvidenceRef[];
}

export interface QuestionSheetItem {
  rank: number;
  finding_id: string;
  heading: string;
  question_text: string;
  citation_label: string;
  amount_in_question_inr: string;
  is_statutory_nppa: boolean;
  is_advisory_cghs: boolean;
}

export interface QuestionSheetResponse {
  job_id: string;
  generated_at: string;
  bill_total_inr: string;
  flagged_total_inr: string;
  top_questions: QuestionSheetItem[];
  clean_bill_summary: string | null;
  disclaimer: string;
}

export interface AuditLineSummary {
  page_index: number;
  line_index: number;
  description: string;
  service_date: string | null;
  category: string;
  qty: string | null;
  unit_rate: string | null;
  line_total: string | null;
  bbox: BoundingBox2D;
  confidence: number;
}

export interface AuditJobCreated {
  job_id: string;
  status: JobStatus;
  stage_label: string;
  total_pages: number;
  expires_at: string;
}

export interface AuditStatusResponse {
  job_id: string;
  status: JobStatus;
  stage_label: string;
  progress_pct: number;
  processed_pages: number;
  total_pages: number;
  pages: PageProgressItem[];
  ttl_seconds_remaining: number;
  error_message: string | null;
}

export interface AuditReportResponse {
  job_id: string;
  status: JobStatus;
  facility_context: FacilityContext;
  bill_total_inr: string;
  flagged_amount_inr: string;
  suppressed_low_confidence_count: number;
  pages: PageProgressItem[];
  findings: AuditFinding[];
  line_items: AuditLineSummary[];
  question_sheet: QuestionSheetResponse;
  ttl_seconds_remaining: number;
}
