export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8080'

type RequestMethod = 'GET' | 'POST' | 'PATCH' | 'DELETE'

export class ApiError extends Error {
  status: number
  payload: unknown

  constructor(status: number, payload: unknown) {
    super(extractErrorMessage(payload) || `Request failed with status ${status}`)
    this.status = status
    this.payload = payload
  }
}

export async function apiRequest<T>(
  path: string,
  options: { method?: RequestMethod; body?: unknown } = {},
): Promise<T> {
  const method = options.method ?? 'GET'
  const headers: HeadersInit = {
    Accept: 'application/json',
  }
  if (options.body !== undefined) {
    headers['Content-Type'] = 'application/json'
  }
  const csrfToken = getCookie('csrftoken')
  if (csrfToken && method !== 'GET') {
    headers['X-CSRFToken'] = csrfToken
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    method,
    credentials: 'include',
    headers,
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
  })

  if (response.status === 204) {
    return undefined as T
  }

  const text = await response.text()
  const payload = parseResponsePayload(text)
  if (!response.ok) {
    throw new ApiError(response.status, payload)
  }
  return payload as T
}

function parseResponsePayload(text: string): unknown {
  if (!text) return null
  try {
    return JSON.parse(text)
  } catch {
    return { error: '서버 응답을 해석하지 못했습니다. 백엔드 로그와 마이그레이션 상태를 확인해 주세요.' }
  }
}

export function getCookie(name: string): string {
  const match = document.cookie
    .split(';')
    .map((value) => value.trim())
    .find((value) => value.startsWith(`${name}=`))
  return match ? decodeURIComponent(match.split('=').slice(1).join('=')) : ''
}

export function extractErrorMessage(payload: unknown): string {
  if (!payload || typeof payload !== 'object') {
    return ''
  }
  const record = payload as Record<string, unknown>
  if (typeof record.error === 'string') {
    return record.error
  }
  if (record.error && typeof record.error === 'object') {
    const nested = record.error as Record<string, unknown>
    if (typeof nested.message === 'string') {
      return nested.message
    }
  }
  const firstValue = Object.values(record)[0]
  if (Array.isArray(firstValue) && typeof firstValue[0] === 'string') {
    return firstValue[0]
  }
  if (typeof firstValue === 'string') {
    return firstValue
  }
  return ''
}
