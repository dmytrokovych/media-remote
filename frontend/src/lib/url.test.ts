import { describe, expect, it } from 'vitest'
import { displayUrl, extractUrl } from './url'

describe('extractUrl', () => {
  it('accepts full http(s) URLs', () => {
    expect(extractUrl('https://www.youtube.com/watch?v=abc&t=1')).toBe('https://www.youtube.com/watch?v=abc&t=1')
    expect(extractUrl('  http://example.com  ')).toBe('http://example.com/')
  })
  it('finds a link inside shared text and trims punctuation', () => {
    expect(extractUrl('Watch this: https://youtu.be/xyz).')).toBe('https://youtu.be/xyz')
    expect(extractUrl('"https://www.netflix.com/title/123"')).toBe('https://www.netflix.com/title/123')
  })
  it('adds https:// to bare domains', () => {
    expect(extractUrl('netflix.com')).toBe('https://netflix.com/')
    expect(extractUrl('youtube.com/watch?v=1')).toBe('https://youtube.com/watch?v=1')
  })
  it('rejects non-web input', () => {
    for (const bad of ['', 'hello world', 'javascript:alert(1)', 'file:///c:/x', 'ftp://a.com', 'just-a-word', 'https://user:pw@a.com']) {
      expect(extractUrl(bad)).toBeNull()
    }
  })
})

describe('displayUrl', () => {
  it('strips scheme, www and trailing slash', () => {
    expect(displayUrl('https://www.youtube.com/')).toBe('youtube.com')
  })
})
