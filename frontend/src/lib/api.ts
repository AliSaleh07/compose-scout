// The access token lives in memory only. The refresh token is an HttpOnly cookie the page cannot read.
let access: string | null = null
let refreshing: Promise<boolean> | null = null
let onSignedOut = () => {}
export const setSignedOut = (f: () => void) => { onSignedOut = f }
export const setAccess = (t: string | null) => { access = t }

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message) }
}

async function doRefresh(): Promise<boolean> {
  try {
    const r = await fetch('/api/auth/refresh', { method: 'POST', headers: { 'X-Requested-With': 'academy' } })
    if (!r.ok) return false
    access = (await r.json()).access_token
    return true
  } catch { return false }
}
export const refresh = () => (refreshing ??= doRefresh().finally(() => { refreshing = null }))

export async function raw(path: string, init: RequestInit = {}, retry = true): Promise<Response> {
  const headers = new Headers(init.headers)
  if (access) headers.set('Authorization', `Bearer ${access}`)
  let r: Response
  try { r = await fetch('/api' + path, { ...init, headers }) } catch { throw new ApiError(0, 'مفيش اتصال بالسيرفر. راجع الشبكة وجرّب تاني.') }
  if (r.status === 401 && retry && path !== '/auth/login') {
    if (await refresh()) return raw(path, init, false)
    access = null
    onSignedOut()
  }
  if (!r.ok) {
    const body = await r.json().catch(() => null)
    const d = body?.detail
    throw new ApiError(r.status, typeof d === 'string' ? d : Array.isArray(d) ? d.map((x: any) => x.msg).join('، ') : `الطلب فشل (${r.status}).`)
  }
  return r
}
export async function api<T = any>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const r = await raw(path, { method, headers: body === undefined ? {} : { 'Content-Type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body) })
  return r.status === 204 ? (undefined as T) : r.json()
}
