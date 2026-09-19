'use client';

import { useRouter, useSearchParams } from 'next/navigation';
import { useCallback } from 'react';

type FilterOption = { value: string; label: string };

type FilterBarProps = {
  filters: Array<{
    key: string;
    label: string;
    options: FilterOption[];
    allLabel?: string;
  }>;
};

export function FilterBar({ filters }: FilterBarProps) {
  const router = useRouter();
  const searchParams = useSearchParams();

  const setFilter = useCallback((key: string, value: string) => {
    const params = new URLSearchParams(searchParams.toString());
    if (value) params.set(key, value);
    else params.delete(key);
    params.delete('offset');
    router.push(`?${params.toString()}`);
  }, [router, searchParams]);

  return (
    <div className="filter-bar">
      {filters.map(({ key, label, options, allLabel }) => (
        <div className="filter-item" key={key}>
          <label>{label}</label>
          <select value={searchParams.get(key) ?? ''} onChange={(e) => setFilter(key, e.target.value)}>
            <option value="">{allLabel ?? 'Todos'}</option>
            {options.map((opt) => (
              <option key={opt.value} value={opt.value}>{opt.label}</option>
            ))}
          </select>
        </div>
      ))}
    </div>
  );
}
