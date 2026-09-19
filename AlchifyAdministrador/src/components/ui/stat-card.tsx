type StatCardProps = {
  label: string;
  value: string | number;
  note?: string;
};

export function StatCard({ label, value, note }: StatCardProps) {
  return (
    <div className="stat">
      <span className="meta">{label}</span>
      <strong>{value}</strong>
      {note ? <small>{note}</small> : null}
    </div>
  );
}
