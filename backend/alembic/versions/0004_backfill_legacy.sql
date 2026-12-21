-- 0004_backfill_legacy (M3-08, bridge period; docs/05 §7 steps 1–2).
--
-- 1. Every legacy user without an organization gets a personal one (owner).
-- 2. Every legacy project becomes a core.projects row in its owner's personal
--    org, linked back through core.projects.legacy_id.
-- Datasets and models stay in the legacy tables during the bridge period:
-- new /v1 uploads are mirrored into public.datasets (file_path core://…) so the
-- legacy analysis pages keep working until M4–M7 replace them.
-- Idempotent: safe to run on a database that already has some rows.

ALTER TABLE core.datasets ADD COLUMN IF NOT EXISTS legacy_file_id text;

DO $$
DECLARE
    u record;
    new_org uuid;
    base_name text;
BEGIN
    FOR u IN
        SELECT id, email, full_name FROM users
        WHERE NOT EXISTS (SELECT 1 FROM memberships m WHERE m.user_id = users.id)
    LOOP
        new_org := gen_random_uuid();
        base_name := left(coalesce(nullif(trim(u.full_name), ''), split_part(u.email, '@', 1)), 100);
        INSERT INTO orgs (id, name, slug, region)
        VALUES (new_org, base_name || '''s workspace', 'ws-' || substr(replace(new_org::text, '-', ''), 1, 12), 'in');
        INSERT INTO memberships (org_id, user_id, role) VALUES (new_org, u.id, 'owner');
    END LOOP;
END;
$$;

WITH owner_org AS (
    SELECT DISTINCT ON (m.user_id) m.user_id, m.org_id
    FROM memberships m WHERE m.role = 'owner' ORDER BY m.user_id, m.created_at
), legacy AS (
    SELECT p.*, o.org_id,
           row_number() OVER (PARTITION BY o.org_id, lower(p.name) ORDER BY p.created_at, p.id) AS dup
    FROM projects p JOIN owner_org o ON o.user_id = p.user_id
    WHERE NOT EXISTS (SELECT 1 FROM core.projects c WHERE c.legacy_id = p.project_id)
)
INSERT INTO core.projects (id, org_id, name, description, legacy_id, created_by, created_at)
SELECT gen_random_uuid(), org_id,
       left(name, 110) || CASE WHEN dup > 1 THEN ' (' || dup || ')' ELSE '' END,
       description, project_id, user_id, coalesce(created_at, now())
FROM legacy
ON CONFLICT DO NOTHING;
