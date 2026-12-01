import { API_BASE } from './config'
import type { Session } from './types'

export class ApiError extends Error {
  status: number
  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

const TOKEN_KEY = 'dns_token'
const USER_KEY = 'dns_username'

export const getToken = () => localStorage.getItem(TOKEN_KEY) ?? ''
export const getUsername = () => localStorage.getItem(USER_KEY) ?? ''

export function saveSession(session: Session | null) {
  if (session) {
    localStorage.setItem(TOKEN_KEY, session.token)
    localStorage.setItem(USER_KEY, session.username)
  } else {
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(USER_KEY)
  }
}

let onExpired: (() => void) | null = null
export const setExpiredHandler = (fn: (() => void) | null) => {
  onExpired = fn
}

interface Options {
  method?: string
  body?: unknown
  auth?: boolean
}

export async function api<T>(path: string, { method = 'GET', body, auth = true }: Options = {}): Promise<T> {
  const headers: Record<string, string> = {}
  const isForm = typeof FormData !== 'undefined' && body instanceof FormData
  if (body !== undefined && !isForm) headers['Content-Type'] = 'application/json' // FormData tự đặt (kèm boundary)
  if (auth && getToken()) headers.Authorization = `Bearer ${getToken()}`

  let res: Response
  try {
    res = await fetch(API_BASE + path, {
      method,
      headers,
      body: body === undefined ? undefined : isForm ? (body as FormData) : JSON.stringify(body),
    })
  } catch {
    throw new ApiError('Không kết nối được máy chủ. Hãy kiểm tra backend đã chạy chưa.', 0)
  }

  if (res.status === 204) return null as T

  let data: { detail?: unknown } | null = null
  try {
    data = await res.json()
  } catch {
    /* phản hồi không phải JSON */
  }

  if (res.status === 401 && auth) {
    saveSession(null)
    onExpired?.()
    throw new ApiError('Phiên đăng nhập đã hết hạn.', 401)
  }
  if (!res.ok) {
    const detail = data?.detail
    const message =
      typeof detail === 'string' ? detail : res.status >= 500 ? 'Máy chủ đang gặp sự cố.' : 'Dữ liệu chưa hợp lệ.'
    throw new ApiError(message, res.status)
  }
  return data as T
}

export const errorMessage = (e: unknown) => (e instanceof Error ? e.message : 'Đã xảy ra lỗi.')
