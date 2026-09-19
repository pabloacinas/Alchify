'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import type { LucideIcon } from 'lucide-react';

type NavLinkProps = {
  href: string;
  label: string;
  icon: LucideIcon;
};

export function NavLink({ href, label, icon: Icon }: NavLinkProps) {
  const pathname = usePathname();
  const isActive = pathname === href || pathname.startsWith(href + '/');
  return (
    <Link href={href} aria-current={isActive ? 'page' : undefined}>
      <Icon size={18} /><span>{label}</span>
    </Link>
  );
}
