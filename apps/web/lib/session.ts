import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { cache } from "react";
import { type Session, sessionCookie, sessionFromCookie } from "./auth";
import { CHANGE_PASSWORD_PATH } from "./change-password";
import type { Org } from "./orgs";
import { safePath } from "./safe-path";
import { setupStatus } from "./setup";

export type { Session };

function settled(session: Session): Session {
  if (session.user.must_change_password) redirect(CHANGE_PASSWORD_PATH);
  return session;
}

export const getSession = cache(async (): Promise<Session | null> => sessionFromCookie(await sessionCookie()));

export const requireSession = cache(async (): Promise<Session> => {
  const status = await setupStatus();
  if (!status.complete) redirect("/setup");

  const session = await getSession();
  if (!session) redirect(await loginUrl());

  return settled(session);
});

export async function requireSignedIn(): Promise<Session> {
  const session = await getSession();
  if (!session) redirect(await loginUrl());

  return settled(session);
}

export const requireOrg = cache(async (): Promise<{ session: Session; org: Org }> => {
  const session = await requireSession();
  const org = session.organization;
  if (!org) redirect("/orgs/new");

  return { session, org: { id: org.id, name: org.name, slug: org.slug } };
});

async function loginUrl(): Promise<string> {
  const path = (await headers()).get("x-request-path");
  const safe = safePath(path, "/projects");
  const next = safe !== "/projects" && !safe.startsWith("/login") ? `?next=${encodeURIComponent(safe)}` : "";
  return `/login${next}`;
}
