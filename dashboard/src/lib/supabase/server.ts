import { createServerClient } from "@supabase/ssr";
import { cookies } from "next/headers";

/**
 * Server-side Supabase client for Server Components / Server Actions.
 * Runs as the logged-in user's session (anon key + user JWT from cookies),
 * so every query is still subject to Row Level Security - this is NOT the
 * service role client and must never be given elevated privileges.
 */
export async function createClient() {
  const cookieStore = await cookies();

  return createServerClient(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!,
    {
      cookies: {
        getAll() {
          return cookieStore.getAll();
        },
        setAll(cookiesToSet) {
          try {
            cookiesToSet.forEach(({ name, value, options }) =>
              cookieStore.set(name, value, options)
            );
          } catch {
            // Called from a Server Component during render - the proxy
            // already refreshes the session on the request/response, so
            // this can be safely ignored.
          }
        },
      },
    }
  );
}
