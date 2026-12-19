# Maatram Student Lifecycle Platform — cleaned & repaired

This package contains the original frontend and backend, with the source files retained and the broken field mappings repaired. Generated dependency/cache folders and the private `.env` file are not included.

## Requirements

- Windows 10/11
- Python 3.12 recommended
- Node.js 20+ and npm
- MySQL Server 8.x (or another compatible MySQL version)

## 1. Prepare MySQL

Open MySQL Workbench or the MySQL command line and run:

```sql
CREATE DATABASE IF NOT EXISTS maatram_student_lifecycle
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

## 2. Start the backend

Open a terminal in `backend`:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
```

Edit `backend/.env` and replace `YOUR_MYSQL_PASSWORD` with your MySQL password. Keep this private; never share the `.env` file.

Start the API:

```powershell
python -m uvicorn app.main:app --reload
```

If your terminal is at the repository root instead, run:

```powershell
.\backend\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload
```

The `app.main:app` target only resolves when the current directory is `backend`.

The API documentation is at `http://127.0.0.1:8000/docs` and health check at `http://127.0.0.1:8000/api/health`.

The app upgrades existing tables additively on startup and no longer creates demo accounts. Existing records remain until you explicitly import the replacement workbook.

## 3. Start the frontend

Open a second terminal in `frontend`:

```powershell
npm install
npm run dev
```

Open `http://localhost:5173`.

## Import the student lifecycle workbook

The importer reads the `Student Data`, `Alumni Data`, `Admin Data`, and `Core Team Data` tabs. It validates the expected 50 students, 20 alumni, 5 admins, and 2 core members before changing anything. Student login names come from the workbook's `Username` column; other roles use the email prefix. It assigns different departments to students at the same college and stores the complete source rows in `workbook_records`.

Run these commands from the `backend` folder, using the database configured in `backend/.env`:

```powershell
python -m app.import_workbook "C:\Users\Hi\Downloads\Maatram Student Lifecycle.xlsx"
python -m app.import_workbook "C:\Users\Hi\Downloads\Maatram Student Lifecycle.xlsx" --apply
```

The first command validates only. The second prompts for the exact phrase `REPLACE ALL`, then transactionally deletes existing records from every application table before importing the workbook. Passwords use the lowercase `name_role` format (for example, `arun_d_student`). A private `Maatram_Imported_Credentials.csv` is created beside the workbook. These are predictable temporary passwords; change them after first sign-in and keep the CSV secure.
For unattended use after reviewing the validation output, add `--confirm-replace-all` to the `--apply` command.

To update an already imported database without deleting other records, run:

```powershell
python -m app.update_imported_accounts
python -m app.update_imported_accounts --apply
```

The first command reports the operation without changes. The second prompts for `UPDATE ACCOUNTS`, then updates every account—including later registrations—to username login and lowercase `name_role` passwords. Workbook student usernames come from the `Username` column; accounts without a workbook username use the email prefix. Every student profile receives a department, students at the same college get different departments, and the workbook results in at least 15 distinct departments. The script creates `C:\Users\Hi\Downloads\Maatram_Username_Credentials_Updated.csv`; keep it private and change these predictable defaults after first sign-in. Use `--confirm-update` for unattended use.

New users can select **Register** on the login page to create a student account with their name, username, email, phone number and password. Registration activates the account immediately; email or phone verification is not configured.

The fixed OTP is for local testing only. Real SMS OTP, production authentication, and authorization protections must be integrated before deployment.

## SQLite-to-MySQL migration (optional)

If you have a legacy SQLite database and want to copy it into an empty MySQL target, configure `.env` first and run this from the backend folder:

```powershell
python migrate_sqlite_to_mysql.py path\to\maatram.db
```

The script refuses to copy into target tables that already contain data.

## Modules retained

- Role-based login (Student, Alumni, Admin, Core Members)
- Student profiles and directory
- Application / admission details and verification notes
- Academic records, semester marks, course certificates, internship, skills, projects, resume and profile links
- Volunteering (PV, TV, school visits and other activities)
- Alumni career directory and placement fields
- Zone assignment
- Zone information, notices and attachments
- Student feedback
- Dashboard, reports, activities and event-log placeholder pages

Some pages are existing demonstration/placeholder modules and are not described as production-complete.


## Alumni Association & Projects (new)

The Alumni workspace now includes:

- **My Alumni Profile** — signed-in account details plus linked student education/career information.
- **Alumni Association** — alumni can publish skills, project interests, availability status, start date and contact details.
- **Alumni Projects** — submit Palm Tree Plantation, School Visit, Koodukal (Sittu Kuruvi Project), Technical Team and Other Contribution activities. Activity records support date, time, place, participant/seed/unit count, GPS latitude/longitude and an optional photo (up to 3 MB).
- **Admin – Alumni Association Management** — a consolidated view of alumni career records, availability posts and project contributions.

New API routes:

- `GET/POST /api/alumni/availability`
- `GET/POST /api/alumni/projects`

The `alumni_availability` and `alumni_projects` tables are created automatically at backend startup. Startup does not delete records; the explicit workbook replacement command clears these tables along with all other application tables.

**Important deployment note:** This starter's existing API does not enforce per-record authorization. Before public/production deployment, add authenticated ownership checks, admin-only access controls, file storage controls and consent/privacy rules. The GPS feature requires browser location permission and HTTPS outside localhost.
