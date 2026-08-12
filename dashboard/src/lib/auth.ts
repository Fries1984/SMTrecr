import "server-only";

import { redirect } from "next/navigation";
import { createClient } from "@/lib/supabase/server";

/**
 * Verifies there is a logged-in SMT user. Every page under the
 * authenticated area calls this before rendering or reading data - the
 * proxy only performs an optimistic redirect, this is the real check.
 */
export async function requireUser() {
  const supabase = await createClient();
  const {
    data: { user },
    error,
  } = await supabase.auth.getUser();

  if (error || !user) {
    redirect("/login");
  }

  return user;
}
