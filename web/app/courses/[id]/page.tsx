import { notFound } from "next/navigation";
import { read, viewer, myEnrollment, favorites } from "@/lib/dal";
import {
  slug,
  type Course,
  type Hit,
  type Lesson,
  type Progress,
} from "@/lib/shared";
import Detail from "@/components/detail";
export default async function Page({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  if (!slug(id)) notFound();
  const user = await viewer();
  const path = "/courses/" + id;
  const [course, lessons, enrolled, saved, similar, progress] =
    await Promise.all([
      read<Course>(path),
      read<Lesson[]>(path + "/lessons"),
      myEnrollment(user, id),
      favorites(user),
      read<Hit[]>(path + "/similar?limit=4").catch(() => []),
      user?.studentId ? read<Progress>(path + "/progress") : null,
    ]);
  return (
    <Detail
      key={id}
      initial={course}
      lessons={lessons}
      user={user}
      enrolled={enrolled}
      saved={saved.some((c) => c.id === id)}
      similar={similar}
      progress={progress}
    />
  );
}
