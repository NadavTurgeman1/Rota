import { describe, expect, it } from "vitest";
import { eraseFounderApproval, eraseTenant } from "./account-delete";
import { asRole, client, openTestDatabase } from "./test-db";
import { createFirstOrganization, createFirstSite } from "./workspace-store";

const founder = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1";

describe("admin delete", () => {
  it("removes an unused approval, and deletes a business only when the name matches", async () => {
    const db = await openTestDatabase();
    const sql = client(db);
    await db.exec(
      `insert into auth.users (id, email, raw_user_meta_data) values ('${founder}', 'ari@example.com', '{"name":"Ari Cohen"}');
       insert into public.founder_approvals (email, full_name) values ('ari@example.com', 'Ari Cohen');
       insert into public.founder_approvals (email, full_name) values ('waiting@example.com', 'Waiting');`,
    );
    const waiting = await sql.query<{ id: string }>(`select id from public.founder_approvals where email = 'waiting@example.com'`);
    expect(await eraseFounderApproval(sql, waiting[0]!.id)).toBe(true);
    expect(await sql.query(`select id from public.founder_approvals where email = 'waiting@example.com'`)).toEqual([]);

    await asRole(db, "authenticated", founder);
    const created = await createFirstOrganization(sql, { name: "צוות 3", type: "אבטחה" });
    await createFirstSite(sql, { name: "ברן" });
    await expect(createFirstOrganization(sql, { name: "עסק שני", type: "אבטחה" })).rejects.toThrow();
    await db.exec("reset role");
    const used = await sql.query<{ id: string }>(`select id from public.founder_approvals where email = 'ari@example.com'`);
    expect(await eraseFounderApproval(sql, used[0]!.id)).toBe(false);
    expect(await sql.query(`select id from public.organizations where id = $1`, [created.org.id])).toEqual([{ id: created.org.id }]);

    expect(await eraseTenant(sql, created.org.id, "שם אחר")).toBe("name");
    expect(await eraseTenant(sql, created.org.id, "צוות 3")).toBe("ok");
    expect(await sql.query(`select id from public.organizations where id = $1`, [created.org.id])).toEqual([]);
    expect(await sql.query(`select id from public.founder_approvals where email = 'ari@example.com'`)).toEqual([]);
    expect(await sql.query(`select id from auth.users where id = $1`, [founder])).toEqual([]);
    const trigger = await sql.query<{ enabled: string }>(
      `select tgenabled as enabled from pg_trigger where tgname = 'memberships_keep_owner'`,
    );
    expect(trigger[0]?.enabled).toBe("O");
  });
});
