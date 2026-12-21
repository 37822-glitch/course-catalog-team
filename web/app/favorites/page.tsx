import { requireUser, favorites } from "@/lib/dal";
import { Saved } from "@/components/catalog";
import { Denied } from "@/components/common";
export default async function Favorites() {
  const user = await requireUser("/favorites");
  if (!user.studentId) return <Denied />;
  return <Saved items={await favorites(user)} user={user} />;
}
