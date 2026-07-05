export type Severity = 'red' | 'orange' | 'yellow' | 'blue'

export type ReviewTask = {
  id: string
  project_name: string
  contract_type: string
  review_stance: string
  created_by: string
  status: string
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
  review_status: string
}

export type Report = {
  id: string
  title: string
  content: string
}
