import { api } from "@/lib/session";
import { viewer, favorites } from "@/lib/dal";
import type { Course } from "@/lib/shared";
import { Catalog } from "@/components/catalog";
export default async function Courses() {
  const user = await viewer();
  const [response, saved] = await Promise.all([
    fetch(api + "/courses?page=1&page_size=9&sort=popular", {
      cache: "no-store",
      signal: AbortSignal.timeout(8000),
    }),
    favorites(user),
  ]);
  if (!response.ok) throw Error("Catalog unavailable");
  const list: Course[] = await response.json();
  const total = Number(response.headers.get("x-total-count"));
  return (
    <Catalog
      initial={list}
      total={total}
      user={user}
      saved={saved.map((c) => c.id)}
    />
  );
}
