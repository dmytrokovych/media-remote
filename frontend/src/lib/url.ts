const URL_IN_TEXT = /https?:\/\/[^\s<>"'`]+/i
const BARE_DOMAIN = /^(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}(?::\d{1,5})?(?:[/?#]\S*)?$/i
const TRAILING_PUNCT = /[)\].,;:!?'"»]+$/

/** Turns user input or shared text ("Look: https://youtu.be/x") into an http(s) URL, or null. */
export function extractUrl(text: string): string | null {
  const input = text.trim()
  if (!input) return null
  const match = input.match(URL_IN_TEXT)
  let candidate: string
  if (match) {
    candidate = match[0].replace(TRAILING_PUNCT, '')
  } else if (BARE_DOMAIN.test(input)) {
    candidate = `https://${input}`
  } else {
    return null
  }
  try {
    const url = new URL(candidate)
    if (url.protocol !== 'http:' && url.protocol !== 'https:') return null
    if (!url.hostname || url.username || url.password) return null
    return url.href
  } catch {
    return null
  }
}

export function displayUrl(url: string): string {
  return url.replace(/^https?:\/\/(www\.)?/, '').replace(/\/$/, '')
}
