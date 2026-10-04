"use client";

import Link from "next/link";
import type { ComponentProps } from "react";

export default function DemoLink({
  demo,
  children,
  className,
}: {
  demo: "llamada" | "whatsapp" | "app";
  children: ComponentProps<typeof Link>["children"];
  className?: string;
}) {
  return (
    <Link
      href={`/?demo=${demo}#demostracion`}
      className={className}
      onClick={() => window.dispatchEvent(new CustomEvent("alchify-demo", { detail: demo }))}
    >
      {children}
    </Link>
  );
}
