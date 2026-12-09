type Props = { status: string };

// A status is shown as a status (a badge), never as an error message.
export function StatusBadge({ status }: Props) {
  return <span className={`status status-${status.toLowerCase()}`}>{status}</span>;
}