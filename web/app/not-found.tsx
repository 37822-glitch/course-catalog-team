import Link from "next/link";
export default function NotFound() {
  return (
    <section className="empty panel">
      <p className="eyebrow">404</p>
      <h1>Page not found</h1>
      <p>This page may have moved or been removed.</p>
      <Link className="btn" href="/courses">
        Explore courses
      </Link>
    </section>
  );
}
