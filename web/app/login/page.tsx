import { redirect } from "next/navigation";
import Auth from "@/components/auth";
import { viewer } from "@/lib/dal";
import { safeNext } from "@/lib/shared";
export default async function Page({
  searchParams,
}: {
  searchParams: Promise<{ next?: string }>;
}) {
  if (await viewer()) redirect("/my-courses");
  const { next } = await searchParams;
  return <Auth register={false} next={next ? safeNext(next) : undefined} />;
}
