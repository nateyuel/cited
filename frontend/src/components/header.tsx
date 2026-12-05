"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { plural } from "@/lib/format";
import { useLibrary } from "@/lib/library";

import { ThemeToggle } from "./theme-toggle";

const PAGES = [
  { href: "/", label: "Reading room" },
  { href: "/library", label: "Library" },
] as const;

export function Header() {
  const pathname = usePathname();
  const { state } = useLibrary();

  return (
    <header className="flex flex-wrap items-center justify-between gap-4 border-b border-rule px-5 py-3 sm:px-8">
      <div className="flex flex-wrap items-baseline gap-x-10 gap-y-2">
        <Link href="/" className="font-serif text-[27px] font-medium tracking-tight">
          Ci<span className="marked">ted</span>
        </Link>
        <nav aria-label="Main" className="flex gap-7 text-sm">
          {PAGES.map((page) => {
            const current = pathname === page.href;
            return (
              <Link
                key={page.href}
                href={page.href}
                aria-current={current ? "page" : undefined}
                className={`border-b-[1.5px] py-1 ${
                  current ? "border-ink font-medium" : "border-transparent text-muted hover:text-ink"
                }`}
              >
                {page.label}
              </Link>
            );
          })}
        </nav>
      </div>
      <div className="flex items-center gap-5">
        {state.status === "ready" && (
          <span className="hidden font-mono text-xs text-muted sm:inline">
            {plural(state.documents.length, "document")} ·{" "}
            {plural(
              state.documents.reduce((pages, d) => pages + d.page_count, 0),
              "page",
            )}
          </span>
        )}
        <ThemeToggle />
      </div>
    </header>
  );
}
