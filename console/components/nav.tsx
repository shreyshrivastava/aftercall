"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const LINKS = [
  { href: "/", label: "Overview" },
  { href: "/handovers", label: "Handover queue" },
  { href: "/calls", label: "Calls" },
  { href: "/patients", label: "Patients" },
];

export function Nav() {
  return <NavLinks path={usePathname()} />;
}

/** Static links, also the Suspense fallback before the current path is known. */
export function NavLinks({ path }: { path: string }) {
  return (
    <nav aria-label="Main">
      <ul className="flex flex-wrap gap-x-6 gap-y-1">
        {LINKS.map(({ href, label }) => {
          const current = path && (href === "/" ? path === "/" : path.startsWith(href));
          return (
            <li key={href}>
              <Link
                href={href}
                aria-current={current ? "page" : undefined}
                className={`inline-block py-2 text-white ${current ? "font-bold underline underline-offset-4" : "hover:underline"}`}
              >
                {label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
