export type Side = 'before' | 'after'
export type ReviewStatus = 'pending' | 'confirmed' | 'rejected' | 'needs_review'
export type Category = 'REMOVED_FUNCTION' | 'DUPLICATED_FUNCTION' | 'TRANSFERRED_FUNCTION' | 'ADDED_FUNCTION' | 'RENAMED_ROLE' | 'STRUCTURAL_CHANGE' | 'POTENTIAL_CONFLICT' | 'INSUFFICIENT_EVIDENCE'
export interface SourceBlock { id: string; document_id: string; document_name: string; location: string; text: string }
export interface SourceReference { block_id: string; document_id: string; document_name: string; location: string; quote: string }
export interface Department { id: string; name: string; parent_department_id: string | null; description: string; source_references: SourceReference[] }
export interface Position { id: string; title: string; department_id: string; reports_to_position_id: string | null; responsibility_ids: string[]; source_references: SourceReference[] }
export interface Responsibility { id: string; title: string; description: string; assigned_position_ids: string[]; ownership: 'unspecified' | 'shared' | 'exclusive'; source_references: SourceReference[] }
export interface Snapshot { side: Side; departments: Department[]; positions: Position[]; responsibilities: Responsibility[]; reporting_relationships: Record<string, unknown>[]; coverage: 'partial' | 'complete'; extraction_method: string; warnings: string[] }
export interface Finding { id: string; category: Category; title: string; department: string; before: string; after: string; explanation: string; evidence: SourceReference[]; confidence: 'supported' | 'tentative' | 'insufficient'; risk: 'low' | 'medium' | 'high'; next_step: string; review_status: ReviewStatus; review_note?: string; before_responsibility_ids: string[]; after_responsibility_ids: string[]; matching_method: string; similarity: number | null }
export interface Job { id: string; project_id: string; kind: 'extract' | 'analyze'; side: Side | null; method: string; status: 'queued' | 'running' | 'completed' | 'failed'; stage: string; progress: number; error: string | null; created_at: string; updated_at: string }
export interface Project { id: string; name: string; description: string; created_at: string; updated_at: string; document_count: number; finding_count: number; latest_job: Job | null }
export interface Document { id: string; project_id: string; side: Side; filename: string; format: string; size_bytes: number; created_at: string; blocks: SourceBlock[]; warnings: string[] }
export interface LLMHealth { available: boolean; model_available?: boolean; model: string; provider: string; detail: string; message?: string; latency_ms: number | null }
export interface Snapshots { before: Snapshot | null; after: Snapshot | null }
export interface DemoFile { filename: string; side: Side; url: string }
