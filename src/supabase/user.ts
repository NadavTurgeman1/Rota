import { createClient, type SupabaseClient } from "@supabase/supabase-js";
import { supabasePublic } from "./public-env";

let authClient: SupabaseClient | null = null;

function authChecker(): SupabaseClient | null {
  const env = supabasePublic();
  if (!env) return null;
  if (!authClient) {
    authClient = createClient(env.url, env.key, {
      auth: { persistSession: false, autoRefreshToken: false },
    });
  }
  return authClient;
}

/** Confirms the bearer token with Supabase Auth. A local demo without env has no user to check. */
export async function userIdFromAuthorization(header: string | null): Promise<string | null> {
  const token = header?.match(/^Bearer\s+(\S+)$/i)?.[1] ?? "";
  if (!token) return null;
  const supabase = authChecker();
  if (!supabase) return null;
  const { data, error } = await supabase.auth.getUser(token);
  if (error || !data.user) return null;
  return data.user.id;
}
