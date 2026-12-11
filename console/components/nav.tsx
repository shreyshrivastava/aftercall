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
      <ul className="flex flex-wrap gap-x-6 gap-y-1 lg:grid lg:gap-1">
        {LINKS.map(({ href, label }) => {
          const current = path && (href === "/" ? path === "/" : path.startsWith(href));
          return (
            <li key={href}>
              <Link
                href={href}
                aria-current={current ? "page" : undefined}
                className={`inline-block py-2 text-white lg:block lg:rounded-md lg:px-3 lg:py-2.5 ${current ? "font-bold underline underline-offset-4 lg:bg-white/15 lg:no-underline" : "hover:underline lg:hover:bg-white/10"}`}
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
