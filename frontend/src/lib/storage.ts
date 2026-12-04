const TOKEN_KEY = 'mr.token'
const RECENT_KEY = 'mr.recent'

function read(key: string): string | null {
  try {
    return localStorage.getItem(key)
  } catch {
    return null
  }
}

function write(key: string, value: string | null): void {
  try {
    if (value === null) localStorage.removeItem(key)
    else localStorage.setItem(key, value)
  } catch {
    // ignore (private browsing)
  }
}

export const getToken = () => read(TOKEN_KEY)
export const setToken = (token: string | null) => write(TOKEN_KEY, token)

/** Reads a token handed over by the QR code (`#t=...`) and removes it from the address bar. */
export function takeTokenFromHash(): string | null {
  const match = location.hash.match(/[#&]t=([\w-]{16,128})/)
  if (!match) return null
  history.replaceState(null, '', location.pathname + location.search)
  return match[1]
}

export function getRecentUrls(): string[] {
  try {
    const list = JSON.parse(read(RECENT_KEY) ?? '[]')
    return Array.isArray(list) ? list.filter((x) => typeof x === 'string').slice(0, 5) : []
  } catch {
    return []
  }
}

export function addRecentUrl(url: string): string[] {
  const list = [url, ...getRecentUrls().filter((u) => u !== url)].slice(0, 5)
  write(RECENT_KEY, JSON.stringify(list))
  return list
}

export function clearRecentUrls(): void {
  write(RECENT_KEY, null)
}
