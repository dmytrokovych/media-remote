export interface TextEdit {
  /** Number of characters (code points) to delete with Backspace. */
  backspaces: number
  /** Text to type afterwards. */
  insert: string
}

const isHighSurrogate = (code: number) => code >= 0xd800 && code <= 0xdbff

/**
 * Computes the keystrokes that turn `prev` into `next`, assuming the caret is at the end.
 * Mobile keyboards (autocorrect, swipe typing, IME composition) rewrite whole words, so we
 * diff the field value instead of relying on key events.
 */
export function diffText(prev: string, next: string): TextEdit {
  let i = 0
  const max = Math.min(prev.length, next.length)
  while (i < max && prev[i] === next[i]) i++
  if (i > 0 && isHighSurrogate(prev.charCodeAt(i - 1))) i-- // never split a surrogate pair
  return { backspaces: [...prev.slice(i)].length, insert: next.slice(i) }
}
