import type { SqlClient } from "../db/types";
import { decideDeletion, type AccountOrg, type DeleteDecision, type DeleteRequest } from "../account/delete";

interface OrgRow {
  id: string;
  name: string;
  owner: boolean;
  other_owners: number;
}

/** Deletes the signed-in user's login, and one business they own when they asked for that. */
export async function deleteSignedInAccount(sql: SqlClient, userId: string, request: DeleteRequest): Promise<DeleteDecision> {
  const rows = await sql.query<OrgRow>(
    `select o.id, o.name,
       (m.role = 'owner') as owner,
       (select count(*)::int from public.memberships other
         where other.org_id = o.id and other.role = 'owner' and other.user_id <> $1) as other_owners
     from public.memberships m
     join public.organizations o on o.id = m.org_id
     where m.user_id = $1`,
    [userId],
  );
  const orgs: AccountOrg[] = rows.map((row) => ({
    id: row.id,
    name: row.name,
    owner: row.owner === true,
    otherOwners: Number(row.other_owners),
  }));
  const decision = decideDeletion(orgs, request);
  if (!decision.ok) return decision;
  if (decision.deleteOrgId) await deleteOrganization(sql, decision.deleteOrgId);
  if (decision.deleteLogin) await sql.query(`delete from auth.users where id = $1`, [userId]);
  return decision;
}

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** Removes one signup approval. The caller must already be a platform admin. */
export async function eraseFounderApproval(sql: SqlClient, approvalId: string): Promise<boolean> {
  if (!UUID.test(approvalId)) return false;
  const rows = await sql.query<{ id: string }>(
    `delete from public.founder_approvals where id = $1 and consumed_at is null returning id`,
    [approvalId],
  );
  return Boolean(rows[0]);
}

/** Deletes one business, its approval rows, and login accounts that belong to no other business. */
export async function eraseTenant(sql: SqlClient, orgId: string, confirmedName: string): Promise<"ok" | "name" | "missing"> {
  if (!UUID.test(orgId)) return "missing";
  const rows = await sql.query<{ name: string }>(`select name from public.organizations where id = $1`, [orgId]);
  const name = rows[0]?.name;
  if (!name) return "missing";
  if (name.trim() !== confirmedName.trim()) return "name";
  const exclusive = await sql.query<{ user_id: string }>(
    `select m.user_id
     from public.memberships m
     where m.org_id = $1
       and not exists (
         select 1 from public.memberships other
         where other.user_id = m.user_id and other.org_id <> $1
       )`,
    [orgId],
  );
  await sql.query(`delete from public.founder_approvals where organization_id = $1`, [orgId]);
  await deleteOrganization(sql, orgId);
  for (const row of exclusive) {
    await sql.query(`delete from auth.users where id = $1`, [row.user_id]);
  }
  return "ok";
}

/** The last-owner trigger blocks the cascade that removes a business, so it is paused for this delete only. */
async function deleteOrganization(sql: SqlClient, orgId: string): Promise<void> {
  await sql.query(`alter table public.memberships disable trigger memberships_keep_owner`);
  try {
    await sql.query(`update public.employees set reports_to = null, opened_by = null where org_id = $1`, [orgId]);
    await sql.query(`delete from public.assignments where org_id = $1`, [orgId]);
    await sql.query(`delete from public.schedule_calloffs where org_id = $1`, [orgId]);
    await sql.query(`delete from public.organizations where id = $1`, [orgId]);
  } finally {
    await sql.query(`alter table public.memberships enable trigger memberships_keep_owner`);
  }
}
