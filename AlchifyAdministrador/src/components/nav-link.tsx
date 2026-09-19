'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import {
  AlertTriangle,
  ClipboardList,
  CreditCard,
  DollarSign,
  FileText,
  LayoutDashboard,
  Phone,
  Settings,
  Store,
  User,
} from 'lucide-react';

const navIcons = {
  alertTriangle: AlertTriangle,
  clipboardList: ClipboardList,
  creditCard: CreditCard,
  dollarSign: DollarSign,
  fileText: FileText,
  layoutDashboard: LayoutDashboard,
  phone: Phone,
  settings: Settings,
  store: Store,
  user: User,
} as const;

export type NavIconName = keyof typeof navIcons;

type NavLinkProps = {
  href: string;
  label: string;
  icon: NavIconName;
};

export function NavLink({ href, label, icon }: NavLinkProps) {
  const pathname = usePathname();
  const isActive = pathname === href || pathname.startsWith(href + '/');
  const Icon = navIcons[icon];
  return (
    <Link href={href} aria-current={isActive ? 'page' : undefined}>
      <Icon size={18} /><span>{label}</span>
    </Link>
  );
}
