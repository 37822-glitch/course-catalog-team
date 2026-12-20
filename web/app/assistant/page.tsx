import { read, requireUser } from "@/lib/dal";
import type { Course } from "@/lib/shared";
import Assistant from "./assistant";
import styles from "./assistant.module.css";

export const metadata = { title: "AI Assistant" };

export default async function AssistantPage() {
  await requireUser("/assistant");
  const catalog = await read<Course[]>("/courses?page_size=100");
  const titles = Object.fromEntries(
    catalog.map((course) => [course.id, course.title]),
  );

  return (
    <div className={styles.page}>
      <div className={styles.intro}>
        <p className="eyebrow">AI Assistant</p>
        <h1>What will you learn next?</h1>
        <p className="muted">
          Find a course, ask about the catalog or explore a topic.
        </p>
      </div>
      <Assistant titles={titles} />
    </div>
  );
}
