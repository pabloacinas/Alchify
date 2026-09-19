export default function Loading() {
  return (
    <div className="workspace">
      <div className="skeleton skeleton-h1" />
      <div className="skeleton skeleton-text" style={{ width: '30%' }} />
      <div className="grid grid-4" style={{ marginTop: 24 }}>
        {Array.from({ length: 4 }).map((_, i) => <div key={i} className="skeleton skeleton-card" />)}
      </div>
    </div>
  );
}
