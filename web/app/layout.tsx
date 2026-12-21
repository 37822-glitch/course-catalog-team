import type { Metadata } from "next";
import Link from "next/link";
import Header from "@/components/header";
import { viewer } from "@/lib/dal";
import { sessionExpiry } from "@/lib/session";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "Forma — Course catalog", template: "%s · Forma" },
  description:
    "Explore video courses, track your progress and discover new skills with Forma.",
};
export default async function Layout({
  children,
}: {
  children: React.ReactNode;
}) {
  const user = await viewer().catch(() => null);
  const expiresAt = user ? await sessionExpiry() : null;
  return (
    <html lang="en">
      <body>
        <a className="skip" href="#content">
          Skip to content
        </a>
        <Header user={user} expiresAt={expiresAt} />
        <main id="content" className="wrap">
          {children}
        </main>
        <footer>
          <div className="wrap row justify-between">
            <strong>Forma</strong>
            <span>Advanced Web Technologies</span>
            <Link href="/about">About Forma</Link>
          </div>
        </footer>
      </body>
    </html>
  );
}
