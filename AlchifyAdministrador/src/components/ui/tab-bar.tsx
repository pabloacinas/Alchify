type Tab = { value: string; label: string };
type TabBarProps = {
  tabs: Tab[];
  active: string;
  onTab: (value: string) => void;
  queryKey?: string;
};

export function TabBar({ tabs, active, onTab }: TabBarProps) {
  return (
    <nav className="tab-bar" aria-label="Secciones">
      {tabs.map((tab) => (
        <button
          key={tab.value}
          className={`tab ${active === tab.value ? 'tab-active' : ''}`}
          onClick={() => onTab(tab.value)}
          aria-current={active === tab.value ? 'page' : undefined}
        >
          {tab.label}
        </button>
      ))}
    </nav>
  );
}
