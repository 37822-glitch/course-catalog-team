"use client";
import { useState, useRef } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowLeft,
  ArrowRight,
  Bookmark,
  Heart,
  ChevronDown,
  ArrowDownWideNarrow,
  ChartNoAxesColumn,
  Star,
} from "lucide-react";
import {
  levels,
  loginPath,
  message,
  publicApi,
  request,
  type Course,
  type User,
} from "@/lib/shared";
import { Card } from "./ui/card";
import { Metrics, Empty } from "./common";
const slugs = [
  "ai-integration",
  "modern-frontend",
  "web-security",
  "backend-fastapi",
  "databases-postgresql",
  "api-design",
  "interaction-design",
  "cloud-native",
  "typescript",
  "data-visualization",
  "machine-learning",
  "realtime-web",
];
export function art(id: string) {
  return (
    'url("/art/' +
    (slugs.includes(id) ? slugs.indexOf(id) : id.length % 12) +
    '.webp")'
  );
}
function Feature({ list }: { list: Course[] }) {
  const [i, show] = useState(0);
  const c = list[i % list.length];
  return (
    <section className={"hero slide" + i} aria-label="Featured courses">
      <div
        className="hero-art"
        style={i ? { backgroundImage: art(c.id) } : undefined}
      />
      <div className="hero-copy" aria-live="polite">
        <span className="eyebrow">
          <Star size={15} fill="currentColor" /> Featured course
        </span>
        <h1 key={c.id} className={c.title.length > 42 ? "compact" : ""}>
          {c.title}
        </h1>
        <Metrics c={c} />
        <Link className="btn white" href={"/courses/" + c.id}>
          View course <ArrowRight size={17} />
        </Link>
      </div>
      {list.length > 1 && (
        <div className="slide-actions">
          <div className="dots">
            {list.map((item, n) => (
              <button
                key={item.id}
                type="button"
                aria-label={"Show " + item.title}
                aria-pressed={n === i}
                onClick={() => show(n)}
              />
            ))}
          </div>
          <button
            aria-label="Previous featured course"
            className="icon"
            onClick={() => show((i + list.length - 1) % list.length)}
          >
            <ArrowLeft size={18} />
          </button>
          <button
            aria-label="Next featured course"
            className="icon"
            onClick={() => show((i + 1) % list.length)}
          >
            <ArrowRight size={18} />
          </button>
        </div>
      )}
    </section>
  );
}
export function Save({
  user,
  id,
  initial,
  removed,
}: {
  user: User | null;
  id: string;
  initial: boolean;
  removed?: () => void;
}) {
  const router = useRouter();
  const [saved, set] = useState(initial);
  const [busy, wait] = useState(false);
  const [error, fail] = useState("");
  if (user?.role === "admin") return null;
  async function toggle() {
    if (!user) return router.push(loginPath("/courses/" + id));
    wait(true);
    fail("");
    try {
      await request("/favorites/" + id, saved ? "DELETE" : "PUT");
      set(!saved);
      if (saved) removed?.();
      router.refresh();
    } catch (e) {
      fail(message(e));
    } finally {
      wait(false);
    }
  }
  return (
    <div className="save">
      <button
        aria-label={saved ? "Remove from favorites" : "Add to favorites"}
        aria-pressed={saved}
        className="icon"
        onClick={toggle}
        disabled={busy}
      >
        <Bookmark size={19} fill={saved ? "currentColor" : "none"} />
      </button>
      {error && (
        <p role="alert" className="alert">
          {error}
        </p>
      )}
    </div>
  );
}
function Grid({
  items,
  user,
  saved,
  remove,
}: {
  items: Course[];
  user: User | null;
  saved: string[];
  remove?: (id: string) => void;
}) {
  return (
    <div className="grid-cards">
      {items.map((c) => (
        <Card key={c.id} className="course">
          <div className="cover" style={{ backgroundImage: art(c.id) }}>
            <Save
              user={user}
              id={c.id}
              initial={saved.includes(c.id)}
              removed={() => remove?.(c.id)}
            />
          </div>
          <div className="card-body">
            <div className="row justify-between">
              <span className={"level " + c.level}>{c.level}</span>
              <span className="likes">
                <Heart size={15} />
                {c.likes}
              </span>
            </div>
            <h3>
              <Link href={"/courses/" + c.id}>{c.title}</Link>
            </h3>
            <Metrics c={c} />
          </div>
        </Card>
      ))}
    </div>
  );
}
export function Saved({ items, user }: { items: Course[]; user: User }) {
  const [list, set] = useState(items);
  return (
    <>
      <h1 className="heading">Favorites</h1>
      {list.length ? (
        <Grid
          items={list}
          user={user}
          saved={list.map((c) => c.id)}
          remove={(id) => set(list.filter((c) => c.id !== id))}
        />
      ) : (
        <Empty title="No saved courses yet">
          <p>Use the bookmark on a course to save it here.</p>
          <Link className="btn" href="/courses">
            Explore courses
          </Link>
        </Empty>
      )}
    </>
  );
}
const defaults = { level: "", type: "", sort: "popular", page: 1 };
const labels = ["All courses", "Required", "Electives"];
export function Catalog({
  initial,
  user,
  saved,
  total,
}: {
  total: number;
  initial: Course[];
  user: User | null;
  saved: string[];
}) {
  const [items, set] = useState(initial);
  const [count, setCount] = useState(total);
  const [filters, change] = useState(defaults);
  const [busy, wait] = useState(false);
  const [error, fail] = useState("");
  const serial = useRef(0);
  const section = useRef<HTMLElement>(null);
  const { level, type, sort, page } = filters;
  const featured = [
    initial.find((c) => c.id === "modern-frontend"),
    ...initial.filter((c) => c.id !== "modern-frontend"),
  ]
    .filter((c): c is Course => !!c)
    .slice(0, 3);
  async function filter(params: Partial<typeof defaults>) {
    const f = { ...filters, page: 1, ...params };
    const n = ++serial.current;
    change(f);
    wait(true);
    fail("");
    const q = new URLSearchParams({
      sort: f.sort,
      page: String(f.page),
      page_size: "9",
    });
    if (f.type) q.set("is_elective", f.type);
    if (f.level) q.set("level", f.level);
    try {
      const r = await fetch(publicApi + "/courses?" + q, { cache: "no-store" });
      if (!r.ok) throw Error();
      const list: Course[] = await r.json();
      if (n !== serial.current) return;
      setCount(Number(r.headers.get("x-total-count")));
      if (n === serial.current) {
        set(list);
        if (params.page) section.current?.scrollIntoView({ block: "start" });
      }
    } catch {
      if (n === serial.current)
        fail("We couldn’t load the courses. Check your connection.");
    } finally {
      if (n === serial.current) wait(false);
    }
  }
  return (
    <>
      {!!featured.length && <Feature list={featured} />}
      <section ref={section} className="catalog">
        <h2>
          Explore courses{" "}
          <span className="total" aria-live="polite">
            {count}
          </span>
        </h2>
        <div className="tools">
          <div className="segments">
            {["", "false", "true"].map((val, i) => (
              <button
                type="button"
                aria-pressed={type === val}
                key={val}
                onClick={() => filter({ type: val })}
              >
                {labels[i]}
              </button>
            ))}
          </div>
          <div className="row sort">
            <label className="choose">
              <ChartNoAxesColumn />
              <select
                aria-label="Course level"
                value={level}
                onChange={(e) => filter({ level: e.target.value })}
              >
                <option value="">All levels</option>
                {levels.map((l) => (
                  <option key={l} value={l}>
                    {l[0].toUpperCase() + l.slice(1)}
                  </option>
                ))}
              </select>
              <ChevronDown />
            </label>
            <label className="choose">
              <ArrowDownWideNarrow />
              <select
                aria-label="Sort by"
                value={sort}
                onChange={(e) => filter({ sort: e.target.value })}
              >
                <option value="popular">Most popular</option>
                <option value="title">Title A–Z</option>
              </select>
              <ChevronDown />
            </label>
          </div>
        </div>
        {busy ? (
          <div className="empty" role="status">
            Loading courses…
          </div>
        ) : error ? (
          <div className="empty" role="alert">
            {error}
            <button className="btn" onClick={() => filter({ page })}>
              Retry
            </button>
          </div>
        ) : items.length ? (
          <Grid items={items} user={user} saved={saved} />
        ) : (
          <Empty title="No courses found">
            <button className="btn" onClick={() => filter(defaults)}>
              Reset filters
            </button>
          </Empty>
        )}
        {(page > 1 || count > 9) && (
          <div className="row justify-center mt-8">
            <button
              disabled={busy || page === 1}
              className="btn secondary"
              onClick={() => filter({ page: page - 1 })}
            >
              Previous
            </button>
            Page {page}
            <button
              disabled={busy || page * 9 >= count}
              className="btn secondary"
              onClick={() => filter({ page: page + 1 })}
            >
              Next
            </button>
          </div>
        )}
      </section>
    </>
  );
}
