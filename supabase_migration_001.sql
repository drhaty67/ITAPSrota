-- =============================================================================
-- ITAPSrota — Migration 001
-- Run in Supabase SQL Editor after the initial schema has been applied.
-- =============================================================================

-- -------------------------
-- 1. Staff type on departments
--    'consultant' | 'resident' — determines label used throughout the app.
-- -------------------------
ALTER TABLE departments
    ADD COLUMN IF NOT EXISTS staff_type TEXT NOT NULL DEFAULT 'consultant'
        CHECK (staff_type IN ('consultant', 'resident'));

-- -------------------------
-- 2. Extend WTE constraint on consultants to allow up to 2.0
-- -------------------------
ALTER TABLE consultants
    DROP CONSTRAINT IF EXISTS consultants_wte_check;

ALTER TABLE consultants
    ADD CONSTRAINT consultants_wte_check
        CHECK (wte > 0 AND wte <= 2.0);

-- -------------------------
-- 3. Shift block fields on shift_definitions
--    is_block      — TRUE if this shift code represents a block of consecutive days
--    block_days    — total number of days in the block
--    block_start_day — day of week the block starts (0=Mon … 6=Sun)
--    block_end_day   — day of week the block ends   (0=Mon … 6=Sun)
-- -------------------------
ALTER TABLE shift_definitions
    ADD COLUMN IF NOT EXISTS is_block        BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS block_days      INTEGER,
    ADD COLUMN IF NOT EXISTS block_start_day INTEGER CHECK (block_start_day BETWEEN 0 AND 6),
    ADD COLUMN IF NOT EXISTS block_end_day   INTEGER CHECK (block_end_day   BETWEEN 0 AND 6);

-- Remove target_per_consultant — targets now live in shift_targets
ALTER TABLE shift_definitions
    DROP COLUMN IF EXISTS target_per_consultant;

-- -------------------------
-- 4. Per-consultant shift targets
--    Replaces the single target_per_consultant on the shift definition.
--    Allows each person to have a different target count for each shift type.
-- -------------------------
CREATE TABLE IF NOT EXISTS shift_targets (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    department_id   UUID NOT NULL REFERENCES departments(id) ON DELETE CASCADE,
    consultant_id   UUID NOT NULL REFERENCES consultants(id) ON DELETE CASCADE,
    shift_code      TEXT NOT NULL,
    target_count    INTEGER NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (consultant_id, shift_code)
);

ALTER TABLE shift_targets ENABLE ROW LEVEL SECURITY;

CREATE POLICY "shift_targets_select" ON shift_targets
    FOR SELECT USING (
        get_my_role() = 'super_admin'
        OR department_id = get_my_department_id()
        OR has_cross_dept_access(department_id)
    );

CREATE POLICY "shift_targets_insert" ON shift_targets
    FOR INSERT WITH CHECK (
        get_my_role() = 'super_admin'
        OR department_id = get_my_department_id()
    );

CREATE POLICY "shift_targets_update" ON shift_targets
    FOR UPDATE USING (
        get_my_role() = 'super_admin'
        OR department_id = get_my_department_id()
    );

CREATE POLICY "shift_targets_delete" ON shift_targets
    FOR DELETE USING (
        get_my_role() = 'super_admin'
        OR department_id = get_my_department_id()
    );

-- -------------------------
-- 5. Shift modifications
--    Per-person modifications to a shift type, e.g. "Dr Smith does ½ B shifts".
--    modification_label is a free text field, e.g. "1/2 B", "Long day only".
-- -------------------------
CREATE TABLE IF NOT EXISTS shift_modifications (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    department_id   UUID NOT NULL REFERENCES departments(id) ON DELETE CASCADE,
    consultant_id   UUID NOT NULL REFERENCES consultants(id) ON DELETE CASCADE,
    shift_code      TEXT NOT NULL,
    modification_label TEXT NOT NULL,   -- e.g. "1/2 B", "Morning only"
    notes           TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (consultant_id, shift_code)
);

ALTER TABLE shift_modifications ENABLE ROW LEVEL SECURITY;

CREATE POLICY "shift_modifications_select" ON shift_modifications
    FOR SELECT USING (
        get_my_role() = 'super_admin'
        OR department_id = get_my_department_id()
        OR has_cross_dept_access(department_id)
    );

CREATE POLICY "shift_modifications_insert" ON shift_modifications
    FOR INSERT WITH CHECK (
        get_my_role() = 'super_admin'
        OR department_id = get_my_department_id()
    );

CREATE POLICY "shift_modifications_update" ON shift_modifications
    FOR UPDATE USING (
        get_my_role() = 'super_admin'
        OR department_id = get_my_department_id()
    );

CREATE POLICY "shift_modifications_delete" ON shift_modifications
    FOR DELETE USING (
        get_my_role() = 'super_admin'
        OR department_id = get_my_department_id()
    );

-- -------------------------
-- 6. Free-text rota notes per department
--    Stores any additional freeform instructions the admin wants the
--    algorithm / rota drafter to consider.
-- -------------------------
CREATE TABLE IF NOT EXISTS rota_notes (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    department_id   UUID NOT NULL REFERENCES departments(id) ON DELETE CASCADE,
    notes           TEXT NOT NULL DEFAULT '',
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (department_id)
);

ALTER TABLE rota_notes ENABLE ROW LEVEL SECURITY;

CREATE POLICY "rota_notes_select" ON rota_notes
    FOR SELECT USING (
        get_my_role() = 'super_admin'
        OR department_id = get_my_department_id()
        OR has_cross_dept_access(department_id)
    );

CREATE POLICY "rota_notes_insert" ON rota_notes
    FOR INSERT WITH CHECK (
        get_my_role() = 'super_admin'
        OR department_id = get_my_department_id()
    );

CREATE POLICY "rota_notes_update" ON rota_notes
    FOR UPDATE USING (
        get_my_role() = 'super_admin'
        OR department_id = get_my_department_id()
    );

CREATE POLICY "rota_notes_delete" ON rota_notes
    FOR DELETE USING (get_my_role() = 'super_admin');
