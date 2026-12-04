import { describe, expect, it } from 'vitest'
import { diffText } from './textDiff'

describe('diffText', () => {
  it('appends typed characters', () => {
    expect(diffText('hel', 'hello')).toEqual({ backspaces: 0, insert: 'lo' })
  })
  it('deletes characters', () => {
    expect(diffText('hello', 'he')).toEqual({ backspaces: 3, insert: '' })
  })
  it('handles autocorrect replacing a word', () => {
    expect(diffText('teh', 'the ')).toEqual({ backspaces: 2, insert: 'he ' })
  })
  it('counts emoji as one character', () => {
    expect(diffText('hi 😀', 'hi ')).toEqual({ backspaces: 1, insert: '' })
    expect(diffText('a😀', 'a😃')).toEqual({ backspaces: 1, insert: '😃' })
  })
  it('is a no-op for identical text', () => {
    expect(diffText('same', 'same')).toEqual({ backspaces: 0, insert: '' })
  })
})
