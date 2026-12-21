import Link from "next/link";
import { CalendarDays, CircleCheckBig, Heart } from "lucide-react";
import styles from "@/app/admin/admin.module.css";

type Daily = { day: string; enrolled: number };
type Summary = { courseId: string; title: string; enrolled: number };
export type Analytics = {
  byDay: Daily[];
  byCourse: Summary[];
  popularCourses: (Summary & { likes: number })[];
  completedLessons: {
    lessonId: number;
    courseId: string;
    title: string;
    completed: number;
  }[];
};

const dates = new Intl.DateTimeFormat("en-US", {
  month: "short",
  day: "numeric",
  timeZone: "UTC",
});
const dateLabel = (day: string) => dates.format(new Date(day));

function DailyChart({ days }: { days: Daily[] }) {
  const total = days.reduce((sum, d) => sum + d.enrolled, 0);
  const peak = Math.max(1, ...days.map((d) => d.enrolled));
  return (
    <section className={styles.chart}>
      <div className={styles.bar}>
        <h2>Daily enrollments</h2>
        <strong>
          {total} {total === 1 ? "enrollment" : "enrollments"}
        </strong>
      </div>
      {total > 0 ? (
        <>
          <figure aria-label="Daily enrollment counts in UTC">
            <div className={styles.bars} aria-hidden="true">
              {days.map(({ day, enrolled }) => (
                <div
                  key={day}
                  className={styles.barSlot}
                  title={dateLabel(day) + " · " + enrolled}
                >
                  <div style={{ height: (enrolled / peak) * 100 + "%" }}>
                    {enrolled > 0 && <span>{enrolled}</span>}
                  </div>
                </div>
              ))}
            </div>
            <figcaption className={styles.bar}>
              <small>{dateLabel(days[0].day)}</small>
              <small>UTC</small>
              <small>{dateLabel(days[days.length - 1].day)}</small>
            </figcaption>
          </figure>
          <details>
            <summary>View daily counts</summary>
            <table aria-label="Daily enrollments">
              <thead>
                <tr>
                  <th>Date (UTC)</th>
                  <th>Enrollments</th>
                </tr>
              </thead>
              <tbody>
                {days.map(({ day, enrolled }) => (
                  <tr key={day}>
                    <td>
                      <time dateTime={day}>{dateLabel(day)}</time>
                    </td>
                    <td>{enrolled}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </details>
        </>
      ) : (
        <p className="muted">
          No active enrollments started during this period.
        </p>
      )}
    </section>
  );
}

export default function Report({ data }: { data: Analytics }) {
  const { byDay, byCourse, popularCourses, completedLessons } = data;
  const max = Math.max(1, ...byCourse.map((row) => row.enrolled));
  const titles = new Map(byCourse.map((row) => [row.courseId, row.title]));
  return (
    <div className={styles.admin}>
      <div className={styles.bar}>
        <div>
          <span className="eyebrow">Administration</span>
          <h1>Analytics</h1>
        </div>
        <span className={styles.file}>
          <CalendarDays size={18} />
          Last 30 days
        </span>
      </div>
      <DailyChart days={byDay} />
      {byCourse.length === 0 ? (
        <div className="panel empty">
          <h2>No course data yet</h2>
          <Link href="/admin/courses" className="btn">
            Manage courses
          </Link>
        </div>
      ) : (
        <div className={styles.reportGrid}>
          <section className={styles.chart}>
            <h2>Enrollments by course</h2>
            <p className="muted">
              Still enrolled after joining in the last 30 days
            </p>
            <ul className={styles.ranking}>
              {byCourse.map((row) => (
                <li key={row.courseId}>
                  <Link href={"/courses/" + row.courseId}>{row.title}</Link>
                  <strong>{row.enrolled}</strong>
                  <div className={styles.track} aria-hidden="true">
                    <div style={{ width: (100 * row.enrolled) / max + "%" }} />
                  </div>
                </li>
              ))}
            </ul>
          </section>
          <div className={styles.leaders}>
            <section className={styles.chart}>
              <h2>Most popular courses</h2>
              <p className="muted">All-time likes</p>
              <ol className={styles.ranking}>
                {popularCourses.map((row) => (
                  <li key={row.courseId}>
                    <Link href={"/courses/" + row.courseId}>{row.title}</Link>
                    <strong className={styles.file}>
                      <Heart size={16} />
                      {row.likes}
                    </strong>
                  </li>
                ))}
              </ol>
            </section>
            <section className={styles.chart}>
              <h2>Most completed lessons</h2>
              <p className="muted">All-time completion marks</p>
              {completedLessons.length ? (
                <ol className={styles.ranking}>
                  {completedLessons.map((row) => (
                    <li key={row.lessonId}>
                      <Link
                        href={`/courses/${row.courseId}/lessons/${row.lessonId}`}
                      >
                        {row.title}
                        <small>{titles.get(row.courseId)}</small>
                      </Link>
                      <strong className={styles.file}>
                        <CircleCheckBig size={16} />
                        {row.completed}
                      </strong>
                    </li>
                  ))}
                </ol>
              ) : (
                <p>No lessons have been marked complete yet.</p>
              )}
            </section>
          </div>
        </div>
      )}
    </div>
  );
}
