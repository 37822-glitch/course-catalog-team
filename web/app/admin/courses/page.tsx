import CourseManager from "@/components/admin-courses";
import { Denied } from "@/components/common";
import { read, requireUser } from "@/lib/dal";
import type { Course } from "@/lib/shared";

export const metadata = { title: "Manage courses" };

export default async function CoursesPage() {
  const user = await requireUser("/admin/courses");
  if (user.role !== "admin") return <Denied />;

  const courses: Course[] = [];
  for (let page = 1; ; page++) {
    const batch = await read<Course[]>(
      `/courses?sort=title&page_size=100&page=${page}`,
    );
    courses.push(...batch);
    if (batch.length < 100) break;
  }
  return <CourseManager courses={courses} />;
}
