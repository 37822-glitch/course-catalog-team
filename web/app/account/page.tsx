import Link from "next/link";
import { requireUser } from "@/lib/dal";
import { logout } from "../actions";
export default async function Account() {
  const user = await requireUser("/account");
  return (
    <section className="panel narrow stack">
      <p className="eyebrow">{user.role} account</p>
      <h1>{user.name || "Administrator"}</h1>
      <p>{user.email}</p>
      <div className="row">
        <Link
          className="btn"
          href={user.studentId ? "/my-courses" : "/admin/courses"}
        >
          {user.studentId ? "My courses" : "Manage courses"}
        </Link>
        <form action={logout}>
          <button className="btn secondary">Log out</button>
        </form>
      </div>
    </section>
  );
}
