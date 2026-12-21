import { notFound } from "next/navigation";
import { myEnrollment, read, requireUser } from "@/lib/dal";
import { slug, type Lesson, type Course, type Progress } from "@/lib/shared";
import Player from "@/components/player";
export default async function Page({
  params,
}: {
  params: Promise<{ id: string; lessonId: string }>;
}) {
  const { id, lessonId } = await params;
  if (!slug(id) || !/^\d+$/.test(lessonId)) notFound();
  const path = "/courses/" + id;
  const user = await requireUser(path + "/lessons/" + lessonId);
  const [course, lessons, own] = await Promise.all([
    read<Course>(path),
    read<Lesson[]>(path + "/lessons"),
    myEnrollment(user, id),
  ]);
  const index = lessons.findIndex((l) => l.id === Number(lessonId));
  if (index < 0) notFound();
  const lesson = lessons[index];
  const locked = user.role !== "admin" && !own && !lesson.isPreview;
  const [detail, progress] = await Promise.all([
    locked ? null : read<Lesson>("/lessons/" + lessonId),
    own ? read<Progress>(path + "/progress") : null,
  ]);
  return (
    <Player
      key={lessonId}
      course={course}
      item={detail}
      before={lessons[index - 1]?.id}
      after={lessons[index + 1]?.id}
      initial={progress}
      student={user.studentId}
    />
  );
}
