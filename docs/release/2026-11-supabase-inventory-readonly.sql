-- LinguaChat — inventory of the EXISTING Supabase project, READ ONLY.
-- 2026-11-08. Prepared, NOT run. Run only with the owner's authorization, in
-- SQL Editor of the LinguaChat project (never another organisation's).
--
-- Safety:
--  * The whole script runs inside a READ ONLY transaction and ends in ROLLBACK:
--    PostgreSQL refuses any write inside it.
--  * Only metadata and aggregate counts are intended for private review.
--    Object names can still be identifying. Never paste query output into a PR.
--    Inspect expressions and bodies separately in an authorized private console.
--  * Queries marked OPTIONAL read a schema that may not exist (cron,
--    supabase_functions, net). On error, roll back. Check visibility and
--    permissions before concluding that a feature is absent.
--  * Save the results privately. Share only the conclusions.

begin;
set transaction read only;

-- 1. Public tables: row security, forced RLS, approximate size, owner -------------
select c.relname as table_name, c.relrowsecurity as rls_on, c.relforcerowsecurity as rls_forced,
       c.reltuples::bigint as approx_rows, pg_get_userbyid(c.relowner) as owner
from pg_class c join pg_namespace n on n.oid = c.relnamespace
where n.nspname = 'public' and c.relkind in ('r', 'p')
order by 1;

-- 1b. Views and materialized views in public (a view can bypass RLS if it runs
--     as its owner: security_invoker should be true)
select c.relname as view_name, c.relkind,
       coalesce((select option_value from pg_options_to_table(c.reloptions) where option_name = 'security_invoker'), 'false') as security_invoker
from pg_class c join pg_namespace n on n.oid = c.relnamespace
where n.nspname = 'public' and c.relkind in ('v', 'm')
order by 1;

-- 2. Tables tied to user accounts: every foreign key to auth.users, with what a
--    deletion of the account does (a = no action, r = restrict, c = cascade,
--    n = set null, d = set default). "r" or "a" would make deleting a test
--    account fail while rows reference it.
select con.conrelid::regclass as referencing_table, con.conname,
       con.confdeltype as on_delete
from pg_constraint con
where con.contype = 'f' and con.confrelid = 'auth.users'::regclass
order by 1, 2;

-- 3. Every foreign key in public, with its delete behaviour (cascades chain)
select con.conrelid::regclass as table_name, con.conname, con.confrelid::regclass as references_table,
       con.confdeltype as on_delete
from pg_constraint con join pg_namespace n on n.oid = con.connamespace
where con.contype = 'f' and n.nspname = 'public'
order by 1, 2;

-- 4. Constraints on public tables (checks, uniques, primary keys)
select con.conrelid::regclass as table_name, con.conname, con.contype, con.convalidated
from pg_constraint con join pg_namespace n on n.oid = con.connamespace
where n.nspname = 'public' and con.contype in ('c', 'u', 'p')
order by 1, 2;

-- 5. Presence of clauses is NOT evidence of ownership checks.
select schemaname, tablename, policyname, permissive, roles, cmd,
       qual is not null as has_using, with_check is not null as has_check
from pg_policies where schemaname in ('public', 'storage')
order by 1, 2, 3;

-- 6. Effective table privileges of the browser roles (anon, authenticated).
--    Expected for learner_preferences: anon none; authenticated S/I/U/D only
--    through policies.
select c.relname as table_name, r.rolname,
       has_table_privilege(r.oid, c.oid, 'SELECT') as sel, has_table_privilege(r.oid, c.oid, 'INSERT') as ins,
       has_table_privilege(r.oid, c.oid, 'UPDATE') as upd, has_table_privilege(r.oid, c.oid, 'DELETE') as del,
       has_table_privilege(r.oid, c.oid, 'TRUNCATE') as trunc
from pg_class c join pg_namespace n on n.oid = c.relnamespace
cross join pg_roles r
where n.nspname = 'public' and c.relkind in ('r', 'p', 'v', 'm') and r.rolname in ('anon', 'authenticated')
order by 1, 2;

-- 6b. Default privileges that future tables would inherit in public
select pg_get_userbyid(d.defaclrole) as grantor, d.defaclobjtype, d.defaclacl
from pg_default_acl d join pg_namespace n on n.oid = d.defaclnamespace
where n.nspname = 'public';

-- 7. Functions in public: who may execute them, whether they run with their
--    owner's rights (security definer) and with a fixed search_path.
select p.proname, pg_get_function_identity_arguments(p.oid) as args, p.prosecdef as security_definer,
       exists (select 1 from unnest(p.proconfig) as cfg(value)
               where cfg.value like 'search_path=%') as has_explicit_search_path,
       pg_get_userbyid(p.proowner) as owner,
       has_function_privilege('anon', p.oid, 'EXECUTE') as anon_exec,
       has_function_privilege('authenticated', p.oid, 'EXECUTE') as auth_exec
from pg_proc p join pg_namespace n on n.oid = p.pronamespace
where n.nspname = 'public'
order by 1;

-- 8. Triggers on the account tables and on public tables (pg_trigger, which
--    information_schema can hide for tables the current role does not own).
--    A trigger on auth.users is what turns "create a test account" into rows
--    elsewhere.
select t.tgrelid::regclass as on_table, t.tgname, t.tgenabled,
       p.proname as function_name, pn.nspname as function_schema, p.prosecdef as security_definer,
       t.tgtype as trigger_type
from pg_trigger t
join pg_proc p on p.oid = t.tgfoid join pg_namespace pn on pn.oid = p.pronamespace
join pg_class c on c.oid = t.tgrelid join pg_namespace cn on cn.oid = c.relnamespace
where not t.tgisinternal and (cn.nspname = 'public' or t.tgrelid in ('auth.users'::regclass, 'auth.identities'::regclass))
order by 1, 2;

-- 8b. Identify each trigger function for separate private inspection.
select pn.nspname as function_schema, p.proname, p.oid, p.prosecdef
from pg_trigger t join pg_proc p on p.oid = t.tgfoid join pg_namespace pn on pn.oid = p.pronamespace
where not t.tgisinternal and t.tgrelid in ('auth.users'::regclass, 'auth.identities'::regclass);

-- 8c. Any other function that mentions auth.users (hooks, helpers)
select pn.nspname as function_schema, p.proname
from pg_proc p join pg_namespace pn on pn.oid = p.pronamespace
where pn.nspname not in ('pg_catalog', 'information_schema', 'auth', 'extensions', 'graphql', 'graphql_public', 'realtime', 'storage', 'vault', 'pgsodium', 'pgsodium_masks', 'net', 'supabase_functions', 'cron')
  and p.prosrc ilike '%auth.users%'
order by 1, 2;

-- 9. Event triggers (fire on schema changes, not on accounts; listed for completeness)
select evtname, evtevent, evtenabled, evtfoid::regproc as function_name from pg_event_trigger order by 1;

-- 10. Extensions that could act on a new row (http calls, schedules, webhooks)
select extname, extversion from pg_extension order by 1;

-- 11. Realtime: tables published (a published table broadcasts row changes)
select pubname, schemaname, tablename from pg_publication_tables order by 1, 2, 3;

-- 12. Storage buckets (the app uses none; any public bucket is its own risk)
select public, count(*) as bucket_count from storage.buckets group by public;

-- 13. Accounts, counted only. Run before and after the test: the difference must
--     be exactly the two +lcqa accounts, then zero after cleanup.
select count(*) as users_total,
       count(*) filter (where email ilike '%+lcqa%') as lcqa_accounts,
       count(*) filter (where email_confirmed_at is null) as unconfirmed,
       count(*) filter (where deleted_at is not null) as soft_deleted,
       count(*) filter (where is_anonymous) as anonymous
from auth.users;
select (select count(*) from auth.identities) as identities, (select count(*) from auth.sessions) as sessions,
       (select count(*) from auth.refresh_tokens where not revoked) as live_refresh_tokens,
       (select count(*) from auth.mfa_factors) as mfa_factors;
-- rows that point at the test accounts in each table found in block 2 (counts only):
-- select count(*) from public.learner_preferences where user_id in (select id from auth.users where email ilike '%+lcqa%');

-- 14. Auth server version (shapes error codes and the logout scope)
select version from auth.schema_migrations order by version desc limit 1;

-- 15. Leftover settings from older projects (null is normal on current projects)
select current_setting('app.settings.jwt_exp', true) as legacy_jwt_exp;

rollback;

-- OPTIONAL blocks: run one at a time. Verify permissions separately.
-- Scheduled jobs (pg_cron):
--   begin; set transaction read only; select active, count(*) from cron.job group by active; rollback;
-- Database webhooks (fire HTTP calls on row changes):
--   begin; set transaction read only; select id, hook_table_id::regclass, hook_name, created_at from supabase_functions.hooks order by 1; rollback;

-- NOT SQL — Auth configuration and JWT signing, readable without writing and
-- with the PUBLIC key only (run from your own terminal, values from your private
-- file; never paste the key or the output with it in a chat):
--   curl -s -H "apikey: $QA_AUTH_ANON_KEY" "$QA_AUTH_URL/auth/v1/settings"
--     → external providers enabled, "disable_signup", "mailer_autoconfirm"
--       (false = e-mail confirmation required), "phone_autoconfirm".
--   curl -s "$QA_AUTH_URL/auth/v1/.well-known/jwks.json"
--     → {"keys":[...]} with "alg":"ES256" or "RS256": asymmetric signing keys
--       exist; the backend can verify tokens with public keys.
--     → {"keys":[]}: no usable public key at this endpoint. STOP and confirm
--       signing mode privately. An empty set alone cannot prove an algorithm.
-- Dashboard, read only: Authentication → Sign In / Providers (e-mail confirm),
-- Rate Limits (e-mails per hour), SMTP (built-in or custom), URL Configuration
-- (Site URL, Redirect URLs), Auth Hooks (custom access token hook?), JWT Keys.
