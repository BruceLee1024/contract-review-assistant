export type Severity = 'red' | 'orange' | 'yellow' | 'blue'

export type ReviewTask = {
  id: string
  project_name: string
  contract_type: string
  review_stance: string
  created_by: string
  status: string
}

export type ReviewTaskCreate = {
  project_name: string
  contract_type: string
  review_stance: string
  created_by: string
}

export type ReviewDocument = {
  id: string
  task_id: string
  document_type: string
  filename: string
  content_type: string
  version: string
  parse_status: 'uploaded' | 'parsed' | 'failed'
  error_message: string
  chunk_count: number
  quality_summary: ChunkQualitySummary
  preview_text: string
  created_at: string
}

export type ChunkQualitySummary = {
  chunk_count: number
  clause_chunk_count: number
  numbered_chunk_count: number
  numbered_ratio: number
  short_fragment_count: number
  possible_split_count: number
  missing_key_topics: string[]
}

export type Finding = {
  id: string
  rule_id: string
  title: string
  category: '合规问题' | '经营风险' | '创效机会'
  risk_type: string
  severity: Severity
  contract_excerpt: string
  location: string
  basis: string
  risk_explanation: string
  recommendation: string
  citations?: KnowledgeCitation[]
  evidence?: DocumentChunk | null
  requires_human_review?: boolean
  review_status: string
  reviewer_comment?: string
}

export type Report = {
  id: string
  title: string
  content: string
}

export type DocumentChunk = {
  id: string
  document_id: string
  sequence: number
  page?: number | null
  start_page?: number | null
  end_page?: number | null
  clause_no?: string | null
  parent_clause_no?: string | null
  chunk_type: string
  heading_path: string[]
  text: string
  quality_flags: string[]
}

export type KnowledgeCitation = {
  source_id: string
  source_title: string
  category: string
  version: string
  snippet: string
  score: number
}

export type KnowledgeSource = {
  id: string
  category: string
  title: string
  version: string
  effective: boolean
  contract_types: string[]
  review_stances: string[]
  text: string
}

export type ReviewRule = {
  id: string
  name: string
  category: string
  contract_types: string[]
  review_stances: string[]
  severity: Severity
  risk_type: string
  basis_query: string
  suggestion_template: string
  enabled: boolean
  rule_type: string
  runtime_parameters: Record<string, string | number | boolean | null>
  status: string
  version: string
  updated_by: string
}

export type ReviewRuleUpdate = Partial<Pick<
  ReviewRule,
  | 'name'
  | 'category'
  | 'contract_types'
  | 'review_stances'
  | 'severity'
  | 'risk_type'
  | 'basis_query'
  | 'suggestion_template'
  | 'enabled'
  | 'rule_type'
  | 'runtime_parameters'
  | 'status'
  | 'version'
  | 'updated_by'
>>
