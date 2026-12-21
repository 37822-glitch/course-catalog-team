"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { ArrowUpRight, Menu, X, Sparkles, ChevronDown } from "lucide-react";
import { useEffect, useState } from "react";
import type { User } from "@/lib/shared";
export default function Header({
  user: viewer,
  expiresAt,
}: {
  user: User | null;
  expiresAt: number | null;
}) {
  const path = usePathname();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [expiredAt, setExpiredAt] = useState<number>();
  useEffect(() => {
    if (expiresAt === null) return;
    const timer = setTimeout(() => setExpiredAt(expiresAt), expiresAt - Date.now());
    return () => clearTimeout(timer);
  }, [expiresAt]);
  // Both auth pages redirect signed-in users. A retained layout can still
  // have the old viewer after expiry, so hide it and refresh the layout.
  const authPage = path === "/login" || path === "/register";
  const user = authPage || expiredAt === expiresAt ? null : viewer;
  useEffect(() => {
    if (authPage && viewer) router.refresh();
  }, [authPage, viewer, router]);

  const links =
    user?.role === "admin"
      ? [
          ["/courses", "Catalog"],
          ["/admin/courses", "Manage courses"],
          ["/admin/analytics", "Analytics"],
          ["/assistant", "AI Assistant"],
        ]
      : [
          ["/courses", "Catalog"],
          ["/my-courses", "My courses"],
          ["/favorites", "Favorites"],
          ["/assistant", "AI Assistant"],
        ];
  return (
    <header
      onKeyDown={(e) => {
        if (e.key === "Escape") setOpen(false);
      }}
    >
      <div
        className="wrap topbar"
        onClick={(e) => {
          if ((e.target as Element).closest("a")) setOpen(false);
        }}
      >
        <Link href="/" className="brand">
          <svg aria-hidden viewBox="0 0 40 40" width="35" height="35">
            <path
              fill="currentColor"
              d="M2 10 21 1l17 8-19 9zm0 4 17 8 16-8v8l-16 8-17-8zm0 12 17 8v6L2 32z"
            />
          </svg>
          Forma
        </Link>
        <nav id="menu" aria-label="Main" className={open ? "open" : ""}>
          {links.map(([url, title]) => (
            <Link
              key={url}
              href={url}
              aria-current={
                path.startsWith(url) || (path === "/" && url === "/courses")
                  ? "page"
                  : undefined
              }
            >
              {url === "/assistant" && <Sparkles size={16} />}
              {title}
            </Link>
          ))}
          <Link className="mobile" href="/about">
            About
          </Link>
        </nav>
        <div className="row actions">
          {user ? (
            <Link href="/account" className="profile">
              <b>{(user.name || user.email)[0].toUpperCase()}</b>
              <span>{user.name?.split(" ")[0] || "Admin"}</span>
              <ChevronDown size={16} />
            </Link>
          ) : (
            <>
              <Link href="/login">Log in</Link>
              <Link className="btn" href="/register">
                Get started <ArrowUpRight size={16} />
              </Link>
            </>
          )}
          <button
            type="button"
            className="mobile icon"
            aria-label="Toggle navigation"
            aria-controls="menu"
            aria-expanded={open}
            onClick={() => setOpen(!open)}
          >
            {open ? <X /> : <Menu />}
          </button>
        </div>
      </div>
    </header>
  );
}
