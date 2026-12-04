export class ApiError extends Error {
  readonly status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

interface Options {
  method?: 'GET' | 'POST'
  body?: unknown
  token?: string | null
  timeout?: number
}

export async function apiFetch<T = unknown>(path: string, opts: Options = {}): Promise<T> {
  const { method = 'POST', body, token, timeout = 5000 } = opts
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeout)
  const headers: Record<string, string> = {}
  if (token) headers.Authorization = `Bearer ${token}`
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  try {
    const res = await fetch(path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: controller.signal,
      cache: 'no-store',
    })
    if (!res.ok) {
      let detail = res.status === 429 ? 'Забагато спроб. Зачекайте хвилину.' : 'Не вдалося виконати запит'
      try {
        const json = await res.json()
        if (typeof json.detail === 'string') detail = json.detail
        else if (Array.isArray(json.detail)) detail = 'Некоректні дані'
      } catch {
        // non-JSON error body
      }
      throw new ApiError(res.status, detail)
    }
    return (await res.json()) as T
  } catch (err) {
    if (err instanceof ApiError) throw err
    throw new ApiError(0, 'Комп’ютер не відповідає')
  } finally {
    clearTimeout(timer)
  }
}
