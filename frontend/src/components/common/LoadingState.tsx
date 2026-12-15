export const LoadingState = ({ label = 'Loading…' }: { label?: string }) => (
  <p role="status" className="p-4 text-sm text-muted">{label}</p>
)
