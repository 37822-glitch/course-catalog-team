import Report, { type Analytics } from "@/components/admin-report";
import { Denied } from "@/components/common";
import { read, requireUser } from "@/lib/dal";

export const metadata = { title: "Analytics" };

export default async function AnalyticsPage() {
  const user = await requireUser("/admin/analytics");
  if (user.role !== "admin") return <Denied />;
  const data = await read<Analytics>("/admin/analytics");
  return <Report data={data} />;
}
