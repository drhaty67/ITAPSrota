# ITAPSrota

Medical rota administration system for NHS departments.

Built with [Streamlit](https://streamlit.io/) + [Supabase](https://supabase.com/).

---

## Setup

### 1. Clone the repository

```bash
git clone https://github.com/hakeemyusuff/ITAPSrota.git
cd ITAPSrota
```

### 2. Create a virtual environment and install dependencies

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env` and fill in:
- `SUPABASE_URL` — your project URL from Supabase > Project Settings > API
- `SUPABASE_ANON_KEY` — your anon/public key
- `SUPABASE_SERVICE_ROLE_KEY` — your service role key (**never commit this**)

### 4. Set up the Supabase database

1. Open your Supabase project → SQL Editor → New Query
2. Paste the contents of `supabase_schema.sql` and run it
3. This creates all tables, helper functions, and RLS policies

### 5. Create the first super-admin account

Because the app requires at least one super-admin to create other accounts,
bootstrap the first one directly in Supabase:

1. Supabase Dashboard → Authentication → Users → **Add user**
2. Set email and password
3. After creation, click the user → edit **User Metadata** → add:
   ```json
   { "role": "super_admin", "full_name": "Your Name" }
   ```
4. In the SQL Editor, insert the admin profile:
   ```sql
   -- First create the department
   INSERT INTO departments (name) VALUES ('Administration') RETURNING id;

   -- Then insert the profile (replace the UUIDs)
   INSERT INTO admin_profiles (id, full_name, department_id)
   VALUES ('<auth-user-uuid>', 'Your Name', '<department-uuid>');
   ```

### 6. Run the app

```bash
streamlit run app.py
```

The app opens at `http://localhost:8501`.

---

## Project Structure

```
├── app.py                      # Login / entry point
├── requirements.txt
├── supabase_schema.sql         # Full DB schema + RLS policies
├── .env.example                # Environment variable template
├── pages/
│   ├── admin/                  # Admin-facing pages (1–9)
│   └── super_admin/            # Super-admin pages (1–3)
├── components/
│   ├── auth_guard.py           # require_login() / require_role()
│   ├── sidebar.py              # Shared sidebar with nav + logout
│   └── rota_grid.py            # HTML rota grid renderer
├── services/
│   ├── supabase_client.py      # Singleton Supabase clients
│   ├── auth_service.py         # Login, logout, session, password reset
│   ├── admin_service.py        # Super-admin: create/delete/promote users
│   ├── rota_service.py         # Rota period + assignment CRUD
│   ├── staff_service.py        # Consultant + leave CRUD
│   ├── shift_service.py        # Shift definition CRUD
│   ├── rule_service.py         # Rota rule CRUD
│   ├── algorithm_service.py    # Automatic rota generation
│   ├── export_service.py       # Excel export (openpyxl)
│   ├── archive_service.py      # Archive + redraft
│   └── access_service.py       # Cross-department access requests
├── models/                     # Pydantic data models
└── utils/                      # Date helpers, constants
```

---

## Security notes

- The `SUPABASE_SERVICE_ROLE_KEY` is used **only** in `services/admin_service.py` for
  Admin API calls (user creation, role assignment). It is never sent to the browser.
- Role assignment (`admin` / `super_admin`) is stored in `auth.users.user_metadata`
  which is **only writable via the Admin API** — no client-side code can modify it.
- RLS policies enforce department siloing at the database level for every table.
- No admin can self-elevate their role under any circumstances.

---

## Workflow (for admins)

1. **Rota Periods** → create a new period (e.g. Winter 2027)
2. **Staff** → add consultants, WTE, special instructions, leave
3. **Shifts** → define shift codes, times, targets
4. **Rules** → add scheduling constraints with hardness 1–3
5. **Generate** → auto-generate the rota
6. **Edit** → review violations, adjust cells, finalise
7. **Export** → download formatted Excel
8. **Archive** → when ready for the next cycle, archive and redraft

