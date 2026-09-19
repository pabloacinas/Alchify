export default function Loading() {
  return (
    <div className="workspace">
      <div className="skeleton skeleton-h1" />
      <div className="skeleton skeleton-text" style={{ width: '40%' }} />
      <div className="skeleton skeleton-table" style={{ marginTop: 24 }} />
      <div className="skeleton skeleton-table" style={{ marginTop: 12 }} />
    </div>
  );
}
