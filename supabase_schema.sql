-- =============================================================================
-- ITAPSrota — Supabase Schema
-- Run this in the Supabase SQL Editor (Project > SQL Editor > New Query)
-- =============================================================================

-- -------------------------
-- EXTENSIONS
-- -------------------------
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- -------------------------
-- DEPARTMENTS
-- -------------------------
CREATE TABLE IF NOT EXISTS departments (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name        TEXT NOT NULL UNIQUE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- -------------------------
-- ADMIN PROFILES
-- Linked 1:1 to Supabase Auth users.
-- Role is stored in auth.users.user_metadata (set via Admin API only).
-- This table holds display info and department linkage.
-- -------------------------
CREATE TABLE IF NOT EXISTS admin_profiles (
    id              UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    full_name       TEXT NOT NULL,
    department_id   UUID REFERENCES departments(id) ON DELETE SET NULL,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- -------------------------
-- CONSULTANTS
-- -------------------------
CREATE TABLE IF NOT EXISTS consultants (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    department_id   UUID NOT NULL REFERENCES departments(id) ON DELETE CASCADE,
    full_name       TEXT NOT NULL,
    wte             NUMERIC(4,2) NOT NULL CHECK (wte > 0 AND wte <= 1),
    special_instructions TEXT,
    no_weekends     BOOLEAN NOT NULL DEFAULT FALSE,
    colour_hex      TEXT,                   -- unique colour for Excel/grid display
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- -------------------------
-- ROTA PERIODS
-- -------------------------
CREATE TABLE IF NOT EXISTS rota_periods (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    department_id   UUID NOT NULL REFERENCES departments(id) ON DELETE CASCADE,
    label           TEXT NOT NULL,          -- e.g. "Winter 2027"
    start_date      DATE NOT NULL,
    end_date        DATE NOT NULL,
    status          TEXT NOT NULL DEFAULT 'draft'
                        CHECK (status IN ('draft', 'finalised')),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finalised_at    TIMESTAMPTZ,
    CHECK (end_date > start_date)
);

-- -------------------------
-- LEAVE ENTRIES
-- -------------------------
CREATE TABLE IF NOT EXISTS leave_entries (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    consultant_id   UUID NOT NULL REFERENCES consultants(id) ON DELETE CASCADE,
    rota_period_id  UUID NOT NULL REFERENCES rota_periods(id) ON DELETE CASCADE,
    leave_type      TEXT NOT NULL
                        CHECK (leave_type IN ('annual', 'study', 'not_on_call')),
    leave_date      DATE NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (consultant_id, rota_period_id, leave_type, leave_date)
);

-- -------------------------
-- SHIFT DEFINITIONS
-- -------------------------
CREATE TABLE IF NOT EXISTS shift_definitions (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    department_id   UUID NOT NULL REFERENCES departments(id) ON DELETE CASCADE,
    code            TEXT NOT NULL,          -- e.g. 'A', 'B', 'WE'
    name            TEXT NOT NULL,          -- e.g. 'Day Shift'
    start_time      TIME NOT NULL,
    end_time        TIME NOT NULL,
    is_weekend      BOOLEAN NOT NULL DEFAULT FALSE,
    target_per_consultant INTEGER,          -- target total for the rota period
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (department_id, code)
);

-- -------------------------
-- ROTA RULES
-- -------------------------
CREATE TABLE IF NOT EXISTS rota_rules (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    department_id   UUID NOT NULL REFERENCES departments(id) ON DELETE CASCADE,
    description     TEXT NOT NULL,          -- human-readable, e.g. "No A after B"
    preceding_shift_code TEXT,              -- shift code that precedes (nullable)
    following_shift_code TEXT,              -- shift code that must NOT follow
    hardness        INTEGER NOT NULL CHECK (hardness IN (1, 2, 3)),
                                            -- 1=soft, 2=mildly hard, 3=absolute
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- -------------------------
-- FIXED / PREFERENCE SHIFTS
-- Pre-assigned shifts that the algorithm must (fixed) or should (preference) respect.
-- -------------------------
CREATE TABLE IF NOT EXISTS fixed_shifts (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    consultant_id   UUID NOT NULL REFERENCES consultants(id) ON DELETE CASCADE,
    rota_period_id  UUID NOT NULL REFERENCES rota_periods(id) ON DELETE CASCADE,
    shift_date      DATE NOT NULL,
    shift_code      TEXT NOT NULL,
    is_fixed        BOOLEAN NOT NULL DEFAULT TRUE,  -- TRUE=must, FALSE=preference
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (consultant_id, rota_period_id, shift_date)
);

-- -------------------------
-- ROTA ASSIGNMENTS
-- The generated rota: one row per consultant per day.
-- -------------------------
CREATE TABLE IF NOT EXISTS rota_assignments (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    rota_period_id  UUID NOT NULL REFERENCES rota_periods(id) ON DELETE CASCADE,
    consultant_id   UUID NOT NULL REFERENCES consultants(id) ON DELETE CASCADE,
    assignment_date DATE NOT NULL,
    shift_code      TEXT,                   -- NULL = off / no shift
    is_manual_edit  BOOLEAN NOT NULL DEFAULT FALSE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (rota_period_id, consultant_id, assignment_date)
);

-- -------------------------
-- ARCHIVED ROTAS
-- Full snapshot taken when a finalised rota is redrafted.
-- -------------------------
CREATE TABLE IF NOT EXISTS archived_rotas (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    department_id       UUID NOT NULL REFERENCES departments(id) ON DELETE CASCADE,
    rota_period_id      UUID NOT NULL REFERENCES rota_periods(id),
    archived_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    label               TEXT NOT NULL,
    snapshot_json       JSONB NOT NULL      -- full rota data snapshot
);

-- -------------------------
-- ACCESS REQUESTS
-- An admin requesting read access to another department's rota.
-- -------------------------
CREATE TABLE IF NOT EXISTS access_requests (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    requesting_admin_id UUID NOT NULL REFERENCES admin_profiles(id) ON DELETE CASCADE,
    target_department_id UUID NOT NULL REFERENCES departments(id) ON DELETE CASCADE,
    status              TEXT NOT NULL DEFAULT 'pending'
                            CHECK (status IN ('pending', 'approved', 'denied', 'revoked')),
    requested_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resolved_at         TIMESTAMPTZ,
    resolved_by         UUID REFERENCES admin_profiles(id),
    UNIQUE (requesting_admin_id, target_department_id)
);

-- =============================================================================
-- ROW-LEVEL SECURITY
-- =============================================================================

ALTER TABLE departments           ENABLE ROW LEVEL SECURITY;
ALTER TABLE admin_profiles        ENABLE ROW LEVEL SECURITY;
ALTER TABLE consultants           ENABLE ROW LEVEL SECURITY;
ALTER TABLE rota_periods          ENABLE ROW LEVEL SECURITY;
ALTER TABLE leave_entries         ENABLE ROW LEVEL SECURITY;
ALTER TABLE shift_definitions     ENABLE ROW LEVEL SECURITY;
ALTER TABLE rota_rules            ENABLE ROW LEVEL SECURITY;
ALTER TABLE fixed_shifts          ENABLE ROW LEVEL SECURITY;
ALTER TABLE rota_assignments      ENABLE ROW LEVEL SECURITY;
ALTER TABLE archived_rotas        ENABLE ROW LEVEL SECURITY;
ALTER TABLE access_requests       ENABLE ROW LEVEL SECURITY;

-- -------------------------
-- HELPER FUNCTION: get the calling user's department_id
-- -------------------------
CREATE OR REPLACE FUNCTION get_my_department_id()
RETURNS UUID
LANGUAGE sql STABLE SECURITY DEFINER
AS $$
    SELECT department_id
    FROM admin_profiles
    WHERE id = auth.uid();
$$;

-- -------------------------
-- HELPER FUNCTION: get the calling user's role
-- -------------------------
CREATE OR REPLACE FUNCTION get_my_role()
RETURNS TEXT
LANGUAGE sql STABLE SECURITY DEFINER
AS $$
    SELECT COALESCE(
        (auth.jwt() -> 'user_metadata' ->> 'role'),
        'admin'
    );
$$;

-- -------------------------
-- HELPER FUNCTION: check if the calling user has approved access
-- to a given department
-- -------------------------
CREATE OR REPLACE FUNCTION has_cross_dept_access(dept_id UUID)
RETURNS BOOLEAN
LANGUAGE sql STABLE SECURITY DEFINER
AS $$
    SELECT EXISTS (
        SELECT 1 FROM access_requests
        WHERE requesting_admin_id = auth.uid()
          AND target_department_id = dept_id
          AND status = 'approved'
    );
$$;

-- -------------------------
-- DEPARTMENTS — super_admin sees all; admin sees own
-- -------------------------
CREATE POLICY "departments_select" ON departments
    FOR SELECT USING (
        get_my_role() = 'super_admin'
        OR id = get_my_department_id()
        OR has_cross_dept_access(id)
    );

CREATE POLICY "departments_insert" ON departments
    FOR INSERT WITH CHECK (get_my_role() = 'super_admin');

CREATE POLICY "departments_update" ON departments
    FOR UPDATE USING (get_my_role() = 'super_admin');

CREATE POLICY "departments_delete" ON departments
    FOR DELETE USING (get_my_role() = 'super_admin');

-- -------------------------
-- ADMIN PROFILES
-- -------------------------
CREATE POLICY "admin_profiles_select" ON admin_profiles
    FOR SELECT USING (
        get_my_role() = 'super_admin'
        OR id = auth.uid()
    );

-- Only super_admin can insert/update profiles.
CREATE POLICY "admin_profiles_insert" ON admin_profiles
    FOR INSERT WITH CHECK (get_my_role() = 'super_admin');

-- Admins can update their own profile but NOT their own role.
-- Role lives in user_metadata (Auth), not in this table — no role column here.
CREATE POLICY "admin_profiles_update" ON admin_profiles
    FOR UPDATE USING (
        get_my_role() = 'super_admin'
        OR id = auth.uid()
    );

CREATE POLICY "admin_profiles_delete" ON admin_profiles
    FOR DELETE USING (get_my_role() = 'super_admin');

-- -------------------------
-- CONSULTANTS
-- -------------------------
CREATE POLICY "consultants_select" ON consultants
    FOR SELECT USING (
        get_my_role() = 'super_admin'
        OR department_id = get_my_department_id()
        OR has_cross_dept_access(department_id)
    );

CREATE POLICY "consultants_insert" ON consultants
    FOR INSERT WITH CHECK (
        get_my_role() = 'super_admin'
        OR department_id = get_my_department_id()
    );

CREATE POLICY "consultants_update" ON consultants
    FOR UPDATE USING (
        get_my_role() = 'super_admin'
        OR department_id = get_my_department_id()
    );

CREATE POLICY "consultants_delete" ON consultants
    FOR DELETE USING (
        get_my_role() = 'super_admin'
        OR department_id = get_my_department_id()
    );

-- -------------------------
-- ROTA PERIODS
-- -------------------------
CREATE POLICY "rota_periods_select" ON rota_periods
    FOR SELECT USING (
        get_my_role() = 'super_admin'
        OR department_id = get_my_department_id()
        OR has_cross_dept_access(department_id)
    );

CREATE POLICY "rota_periods_insert" ON rota_periods
    FOR INSERT WITH CHECK (
        get_my_role() = 'super_admin'
        OR department_id = get_my_department_id()
    );

CREATE POLICY "rota_periods_update" ON rota_periods
    FOR UPDATE USING (
        get_my_role() = 'super_admin'
        OR department_id = get_my_department_id()
    );

CREATE POLICY "rota_periods_delete" ON rota_periods
    FOR DELETE USING (
        get_my_role() = 'super_admin'
        OR department_id = get_my_department_id()
    );

-- -------------------------
-- LEAVE ENTRIES — scoped via consultant -> department
-- -------------------------
CREATE POLICY "leave_entries_select" ON leave_entries
    FOR SELECT USING (
        get_my_role() = 'super_admin'
        OR consultant_id IN (
            SELECT id FROM consultants
            WHERE department_id = get_my_department_id()
               OR has_cross_dept_access(department_id)
        )
    );

CREATE POLICY "leave_entries_insert" ON leave_entries
    FOR INSERT WITH CHECK (
        get_my_role() = 'super_admin'
        OR consultant_id IN (
            SELECT id FROM consultants WHERE department_id = get_my_department_id()
        )
    );

CREATE POLICY "leave_entries_update" ON leave_entries
    FOR UPDATE USING (
        get_my_role() = 'super_admin'
        OR consultant_id IN (
            SELECT id FROM consultants WHERE department_id = get_my_department_id()
        )
    );

CREATE POLICY "leave_entries_delete" ON leave_entries
    FOR DELETE USING (
        get_my_role() = 'super_admin'
        OR consultant_id IN (
            SELECT id FROM consultants WHERE department_id = get_my_department_id()
        )
    );

-- -------------------------
-- SHIFT DEFINITIONS
-- -------------------------
CREATE POLICY "shift_definitions_select" ON shift_definitions
    FOR SELECT USING (
        get_my_role() = 'super_admin'
        OR department_id = get_my_department_id()
        OR has_cross_dept_access(department_id)
    );

CREATE POLICY "shift_definitions_insert" ON shift_definitions
    FOR INSERT WITH CHECK (
        get_my_role() = 'super_admin'
        OR department_id = get_my_department_id()
    );

CREATE POLICY "shift_definitions_update" ON shift_definitions
    FOR UPDATE USING (
        get_my_role() = 'super_admin'
        OR department_id = get_my_department_id()
    );

CREATE POLICY "shift_definitions_delete" ON shift_definitions
    FOR DELETE USING (
        get_my_role() = 'super_admin'
        OR department_id = get_my_department_id()
    );

-- -------------------------
-- ROTA RULES
-- -------------------------
CREATE POLICY "rota_rules_select" ON rota_rules
    FOR SELECT USING (
        get_my_role() = 'super_admin'
        OR department_id = get_my_department_id()
        OR has_cross_dept_access(department_id)
    );

CREATE POLICY "rota_rules_insert" ON rota_rules
    FOR INSERT WITH CHECK (
        get_my_role() = 'super_admin'
        OR department_id = get_my_department_id()
    );

CREATE POLICY "rota_rules_update" ON rota_rules
    FOR UPDATE USING (
        get_my_role() = 'super_admin'
        OR department_id = get_my_department_id()
    );

CREATE POLICY "rota_rules_delete" ON rota_rules
    FOR DELETE USING (
        get_my_role() = 'super_admin'
        OR department_id = get_my_department_id()
    );

-- -------------------------
-- FIXED SHIFTS
-- -------------------------
CREATE POLICY "fixed_shifts_select" ON fixed_shifts
    FOR SELECT USING (
        get_my_role() = 'super_admin'
        OR consultant_id IN (
            SELECT id FROM consultants
            WHERE department_id = get_my_department_id()
               OR has_cross_dept_access(department_id)
        )
    );

CREATE POLICY "fixed_shifts_insert" ON fixed_shifts
    FOR INSERT WITH CHECK (
        get_my_role() = 'super_admin'
        OR consultant_id IN (
            SELECT id FROM consultants WHERE department_id = get_my_department_id()
        )
    );

CREATE POLICY "fixed_shifts_update" ON fixed_shifts
    FOR UPDATE USING (
        get_my_role() = 'super_admin'
        OR consultant_id IN (
            SELECT id FROM consultants WHERE department_id = get_my_department_id()
        )
    );

CREATE POLICY "fixed_shifts_delete" ON fixed_shifts
    FOR DELETE USING (
        get_my_role() = 'super_admin'
        OR consultant_id IN (
            SELECT id FROM consultants WHERE department_id = get_my_department_id()
        )
    );

-- -------------------------
-- ROTA ASSIGNMENTS
-- -------------------------
CREATE POLICY "rota_assignments_select" ON rota_assignments
    FOR SELECT USING (
        get_my_role() = 'super_admin'
        OR rota_period_id IN (
            SELECT id FROM rota_periods
            WHERE department_id = get_my_department_id()
               OR has_cross_dept_access(department_id)
        )
    );

CREATE POLICY "rota_assignments_insert" ON rota_assignments
    FOR INSERT WITH CHECK (
        get_my_role() = 'super_admin'
        OR rota_period_id IN (
            SELECT id FROM rota_periods WHERE department_id = get_my_department_id()
        )
    );

CREATE POLICY "rota_assignments_update" ON rota_assignments
    FOR UPDATE USING (
        get_my_role() = 'super_admin'
        OR rota_period_id IN (
            SELECT id FROM rota_periods WHERE department_id = get_my_department_id()
        )
    );

CREATE POLICY "rota_assignments_delete" ON rota_assignments
    FOR DELETE USING (
        get_my_role() = 'super_admin'
        OR rota_period_id IN (
            SELECT id FROM rota_periods WHERE department_id = get_my_department_id()
        )
    );

-- -------------------------
-- ARCHIVED ROTAS
-- -------------------------
CREATE POLICY "archived_rotas_select" ON archived_rotas
    FOR SELECT USING (
        get_my_role() = 'super_admin'
        OR department_id = get_my_department_id()
        OR has_cross_dept_access(department_id)
    );

CREATE POLICY "archived_rotas_insert" ON archived_rotas
    FOR INSERT WITH CHECK (
        get_my_role() = 'super_admin'
        OR department_id = get_my_department_id()
    );

-- Archives are immutable — no update or delete for admins.
CREATE POLICY "archived_rotas_update" ON archived_rotas
    FOR UPDATE USING (get_my_role() = 'super_admin');

CREATE POLICY "archived_rotas_delete" ON archived_rotas
    FOR DELETE USING (get_my_role() = 'super_admin');

-- -------------------------
-- ACCESS REQUESTS
-- -------------------------
CREATE POLICY "access_requests_select" ON access_requests
    FOR SELECT USING (
        get_my_role() = 'super_admin'
        OR requesting_admin_id = auth.uid()
        OR target_department_id = get_my_department_id()
    );

CREATE POLICY "access_requests_insert" ON access_requests
    FOR INSERT WITH CHECK (
        requesting_admin_id = auth.uid()
        AND requesting_admin_id != (
            SELECT id FROM admin_profiles WHERE department_id = target_department_id LIMIT 1
        )
    );

CREATE POLICY "access_requests_update" ON access_requests
    FOR UPDATE USING (
        get_my_role() = 'super_admin'
        OR requesting_admin_id = auth.uid()
        OR target_department_id = get_my_department_id()
    );

CREATE POLICY "access_requests_delete" ON access_requests
    FOR DELETE USING (get_my_role() = 'super_admin');
