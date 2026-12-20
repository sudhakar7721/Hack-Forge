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

## Student-to-alumni conversion

Students can open **Course Completion** to submit their course, department, completion status and passing year/month (April or September). An administrator opens **Alumni Conversions**, verifies the completion, then approves or rejects the conversion. Approval transactionally updates the existing account role, links one Alumni profile to the existing student record, records each action in conversion history, and stores an in-app welcome notification. The student keeps the same username, email and password and signs in to the Alumni workspace with those existing credentials.

Alumni can complete or update **Alumni Onboarding** later; the welcome message is also available from **Notifications**. The new student fields are added to existing MySQL tables on backend startup, and conversion-history and notification tables are created additively.

Sign-in returns an expiring (8-hour) signed bearer token. Role-sensitive student/alumni records and conversion actions require an active account; conversion approval is restricted to administrators. Set a strong, persistent `GITHUB_SESSION_SECRET` in the private backend `.env` before deployment and set `ENVIRONMENT=production`; the backend refuses to start a production session without a configured secret.

The fixed OTP is for local testing only. Replace it with a real SMS/identity verification provider before deployment, and use HTTPS in production.

## Alumni Career Growth

The **Career Growth** tab in Alumni Connect stores each Alumni's career goals and development preferences, learning plans and certificate uploads, private career-guidance requests, and saved/applied opportunity tracking. Career profile completion is calculated from a visible 100-point checklist; the readiness label uses a separate, documented set of conditions and is not a predictive score.

Alumni-submitted opportunities stay pending until an administrator or Core Team member publishes them. Unpublished and expired opportunities are not returned by the public opportunity API. Guidance requests are private to the requester, assigned mentor, Admin and Core Team. Career profile visibility is set to **Private Profile** by default; public directory responses exclude expected salary, challenges, contact preferences, and private guidance details.

Admin and Core Team members can open **Career Growth Management** to search permitted profiles, assign mentors, update guidance status, approve opportunities, review reports, and publish announcements. Career profile, skill, guidance, opportunity, report, and announcement data use the existing SQLAlchemy/MySQL startup schema initialization; new tables are added without deleting existing data. The dashboard creates deadline and profile-refresh notifications when an Alumni opens it; automated background scheduling is not configured.

Career Growth REST routes are under `/api/alumni/career-growth`, `/api/alumni/career-guidance`, `/api/career-growth/opportunities`, and `/api/admin/career-growth`. Certificate uploads accept PDF, PNG, and JPEG files up to 5 MB and are authorized to the owner.

## Alumni community and professional networking

The Alumni workspace includes **Alumni Community** and **Community Moderation** navigation. The community module supports real posts and achievement milestones, media uploads, meaningful reactions, paginated comment threads, professional connection requests, interest groups, collaboration requests, notification preferences, reports, and moderation audit records.

Community posts require an active Alumni account; ownership and moderator restrictions are enforced in FastAPI. Post images accept PNG, JPEG, and WebP files up to 5 MB. Private posts and private profile fields are excluded from public network responses. Admin and Core Team accounts use the separate Community Moderation interface. New community tables and additive columns are created or upgraded by the existing `Base.metadata.create_all()` and `migrate_schema()` startup process.

## Alumni Special Teams and contribution verification

The Alumni workspace includes **Special Teams**, and Admin/Core Team workspaces include **Special Teams Management**.

Special Teams supports team discovery and applications, a unified verified contribution workflow for plantation, school visits, Koodukal / Sittu Kuruvi, technical work, community activity and events, real event registration, evidence uploads, impact analytics, and PDF certificates with QR verification links.

Official statistics count only `Verified` contributions. Draft, submitted, under-review, rejected, and correction records are excluded. Alumni cannot verify their own contributions. Certificates are issued only for verified records and can be revoked by authorized staff. Public certificate verification returns no private Alumni profile details.

Set `PUBLIC_API_URL` in `backend/.env` to the public API origin used by QR codes. The default is `http://127.0.0.1:8000`. The application now uses `reportlab` and `qrcode` for certificate generation and QR image embedding.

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
- Alumni career growth goals, upskilling tracker, private mentorship requests, moderated opportunities, saved applications, and announcements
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

**Important deployment note:** Student and alumni record endpoints and conversion operations enforce authentication and role checks. Before public deployment, review the remaining demo workflows, replace the fixed OTP, and establish file-retention, consent and privacy policies. The GPS feature requires browser location permission and HTTPS outside localhost.

## Alumni Association membership

The Alumni workspace has a separate **Alumni Association Membership** page; the existing **Alumni Association** availability board remains unchanged. Alumni can review the seven association benefits, view the animated five-part introduction, submit or update a membership profile, and choose volunteering and career-support interests. New registrations are stored as **Pending** until an administrator activates them. Registration also creates a persistent in-app notification. Alumni can update their own record later, and **Complete My Alumni Profile** continues to open the existing onboarding flow.

Administrators can use **Alumni Memberships** to search by name, batch, department or city, review profile completion and interests, and manage membership status. Membership APIs are restricted to the signed-in alumnus or an administrator. The membership record is tied to the existing user account; a linked Alumni profile is updated when one exists. Existing Alumni tables gain a nullable `user_id` link additively, and the membership table is created on startup.

API routes:

- `GET /api/alumni/membership/benefits`
- `GET /api/alumni/membership/me`
- `POST /api/alumni/membership`
- `PUT /api/alumni/membership/me`
- `GET /api/admin/alumni-memberships?search=...`
- `PUT /api/admin/alumni-memberships/{user_id}/status`

No association video is bundled. The animated infographic is shown by default. To use a real hosted introduction, set `ALUMNI_ASSOCIATION_INTRO_VIDEO_URL` in the private backend environment to its HTTPS URL. The page also supports a temporary local MP4/WebM preview; that selected file is not uploaded or persisted.

## Alumni profile & professional career dashboard

The Alumni **My Alumni Profile** page now includes personal and professional profile editors, profile-photo and resume uploads, a calculated completion score with missing-field guidance, profile visibility controls, and a career timeline with editable public/private milestones. Resume and photo files are stored as private MySQL BLOB data and served only through authenticated routes; uploads are limited to 5 MB and validated against supported file signatures. No account is created or replaced.

The completion score is derived from actual saved values across Personal Details (30%), Professional Details (40%), Career Links (15%) and Achievements (15%). The **Alumni Career Profiles** admin workspace supports search by name, batch, department, location, company and skills, and highlights alumni seeking opportunities. Admin directory results omit contact fields; alumni directory results include only profiles marked **Public to Alumni Community** and never expose phone numbers or personal emails. **Admin and Core Team Only** profiles remain unavailable to the alumni community.

New API routes:

- `GET/PUT /api/alumni/profile/me`
- `PUT /api/alumni/profile/professional`
- `POST /api/alumni/profile/photo`
- `POST /api/alumni/profile/resume`
- `GET /api/alumni/{alumni_id}/profile`
- `GET /api/alumni/{alumni_id}/photo`
- `GET /api/alumni/{alumni_id}/resume`
- `GET/POST /api/alumni/timeline/me` and `/api/alumni/timeline`
- `PUT/DELETE /api/alumni/timeline/{event_id}`
- `GET /api/alumni/{alumni_id}/timeline`
- `GET /api/admin/alumni-profiles?search=...`

New profile, professional and timeline tables/columns are created or added additively by the existing startup migration. For older workbook imports, the migration links an Alumni row to an existing alumni account only when the full name is unique in both tables; ambiguous names are intentionally not auto-linked. Live MySQL was not available during automated verification, which used SQLite. Uploaded documents are protected by authenticated storage and type/size checks; malware scanning is not configured.

## Alumni volunteering and contribution management

Alumni can save multiple volunteering interests, preferred days and times, available hours, location and participation mode from **Volunteering**. They can discover and search active opportunities, submit registrations, cancel eligible requests, and report completed contributions for review. Upcoming opportunities, registration status, completed contributions and earned badges appear in the volunteering dashboard. Volunteer interests and availability are stored against the existing Alumni account.

Administrators and Core Team members can use **Alumni Volunteering** to publish and update opportunities, review registrations, record verified participation, and explicitly award additional badges. **Registered Volunteer** is awarded when an Alumni registers; **Active Volunteer** and other contribution badges are only granted after an Admin/Core Team member verifies a submitted contribution. Registration decisions and contribution reviews create persistent in-app notifications. Badges are shown in Alumni profiles, the community page, directory and volunteering dashboard.

New API routes:

- `GET /api/alumni/volunteering/me`
- `PUT /api/alumni/volunteering/profile`
- `GET /api/volunteering/opportunities?search=...&category=...&mode=...`
- `POST /api/volunteering/opportunities`
- `PUT /api/volunteering/opportunities/{opportunity_id}`
- `POST /api/volunteering/opportunities/{opportunity_id}/register`
- `DELETE /api/volunteering/registrations/{registration_id}`
- `PATCH /api/volunteering/registrations/{registration_id}/status`
- `POST /api/alumni/volunteering/contributions`
- `PATCH /api/volunteering/contributions/{contribution_id}/review`
- `GET /api/volunteering/management?search=...`

The volunteer profile, opportunity, registration, contribution and badge tables are created by the existing SQLAlchemy startup initialization. All APIs require authentication; only Alumni can edit their own volunteer profile, register, cancel their own eligible registration and submit their own contribution. Opportunity creation and all review/verification actions are limited to Admin and Core Team roles. Live MySQL behavior must still be verified against the deployment database.
