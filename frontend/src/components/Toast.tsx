export function Toast({ message }: { message: string | null }) {
  return (
    <div className={`toast ${message ? 'show' : ''}`} role="alert" aria-live="assertive">
      {message}
    </div>
  )
}
