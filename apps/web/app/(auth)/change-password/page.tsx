import { redirect } from "next/navigation";
import { getSession } from "@/lib/session";
import { ChangePasswordForm } from "./change-password-form";

export default async function ChangePasswordPage() {
  const session = await getSession();
  if (!session) redirect("/login");
  if (!session.user.must_change_password) redirect("/projects");

  return <ChangePasswordForm email={session.user.email} />;
}

export const dynamic = "force-dynamic";
