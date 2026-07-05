import type { Finding, Report, ReviewDocument, ReviewTask } from './types'

const API_BASE = import.meta.env.VITE_API_BASE ?? 'http://127.0.0.1:8000'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, init)
  if (!response.ok) {
    const detail = await response.text()
    throw new Error(detail || `HTTP ${response.status}`)
  }
  return response.json() as Promise<T>
}

export async function createTask(): Promise<ReviewTask> {
  return request<ReviewTask>('/review-tasks', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      project_name: '城投道路改造项目',
      contract_type: '施工合同',
      review_stance: '甲方审查',
      created_by: '合约部',
    }),
  })
}

export async function listDocuments(taskId: string): Promise<ReviewDocument[]> {
  return request<ReviewDocument[]>(`/review-tasks/${taskId}/documents`)
}

export async function uploadDocument(taskId: string, documentType: string, file: File | Blob, filename?: string): Promise<ReviewDocument> {
  const data = new FormData()
  data.append('document_type', documentType)
  if (filename) {
    data.append('file', file, filename)
  } else {
    data.append('file', file)
  }
  return request<ReviewDocument>(`/review-tasks/${taskId}/documents`, { method: 'POST', body: data })
}

export async function uploadTextContract(taskId: string, text: string): Promise<ReviewDocument> {
  return uploadDocument(taskId, '合同正文', new Blob([text], { type: 'text/plain' }), 'contract.txt')
}

export async function parseDocument(taskId: string, documentId: string): Promise<ReviewDocument> {
  return request<ReviewDocument>(`/review-tasks/${taskId}/documents/${documentId}/parse`, { method: 'POST' })
}

export async function previewDocument(taskId: string, documentId: string): Promise<{ document_id: string; preview_text: string }> {
  return request<{ document_id: string; preview_text: string }>(`/review-tasks/${taskId}/documents/${documentId}/preview`)
}

export async function deleteDocument(taskId: string, documentId: string): Promise<void> {
  const response = await fetch(`${API_BASE}/review-tasks/${taskId}/documents/${documentId}`, { method: 'DELETE' })
  if (!response.ok) {
    const detail = await response.text()
    throw new Error(detail || `HTTP ${response.status}`)
  }
}

export async function runPipeline(taskId: string): Promise<Finding[]> {
  await request(`/review-tasks/${taskId}/parse`, { method: 'POST' })
  await request(`/review-tasks/${taskId}/extract`, { method: 'POST' })
  await request(`/review-tasks/${taskId}/run-review`, { method: 'POST' })
  return request<Finding[]>(`/review-tasks/${taskId}/findings`)
}

export async function createReport(taskId: string): Promise<Report> {
  return request<Report>(`/review-tasks/${taskId}/reports`, { method: 'POST' })
}
