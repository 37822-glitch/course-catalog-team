import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import LessonManager from "@/components/admin-lessons";
import { Denied } from "@/components/common";
import { read, requireUser } from "@/lib/dal";
import { slug, type Course, type Lesson } from "@/lib/shared";
import styles from "@/app/admin/admin.module.css";

export const metadata = { title: "Manage lessons" };

export default async function LessonsPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  if (!slug(id)) notFound();
  const user = await requireUser(`/admin/courses/${id}/lessons`);
  if (user.role !== "admin") return <Denied />;

  const [course, lessons] = await Promise.all([
    read<Course>("/courses/" + id),
    read<Lesson[]>(`/courses/${id}/lessons`),
  ]);
  return (
    <div className={styles.admin}>
      <Link className={styles.back} href="/admin/courses">
        <ArrowLeft size={17} /> Manage courses
      </Link>
      <h1>{course.title}</h1>
      <LessonManager
        courseId={id}
        lessons={lessons}
        maxMB={Number(process.env.MAX_VIDEO_MB || 50)}
      />
    </div>
  );
}
