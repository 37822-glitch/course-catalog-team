import Link from "next/link";
import { read, requireUser } from "@/lib/dal";
import type { Course, Progress } from "@/lib/shared";
import { Empty } from "@/components/common";
import Learning from "@/components/learning";
const query = `query MyCourses($id: ID!) {
 student(id:$id) {
   enrollments {
     id enrolledAt
     course { id title description level isElective likes credits lessonsCount durationSeconds enrolledCount }
     progress { completedLessonIds completedLessons totalLessons percent nextLessonId }
   }
 }
}`;
type Result = {
  data?: {
    student?: {
      enrollments: {
        id: string;
        enrolledAt: string;
        course: Course;
        progress: Progress;
      }[];
    };
  };
  errors?: unknown;
};
export default async function Page() {
  const user = await requireUser("/my-courses");
  if (!user.studentId)
    return (
      <Empty title="Administrator account">
        <Link className="btn" href="/admin/courses">
          Manage courses
        </Link>
      </Empty>
    );
  const response = await read<Result>("/graphql", {
    query,
    variables: { id: String(user.studentId) },
  });
  if (response.errors || !response.data?.student)
    throw Error("Courses unavailable");
  return (
    <>
      <h1 className="heading">My courses</h1>
      <Learning items={response.data.student.enrollments} />
    </>
  );
}
