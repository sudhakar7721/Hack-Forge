# Maatram Alumni Connect additions

## Added UI
- New `Alumni Connect` menu item for Alumni role.
- Premium dark 3D-inspired organic hero, floating orbit/disc, responsive benefit strip and animated tabs.
- Community feed: Alumni can publish a title, category, text, and visibility.
- Jobs & Referrals: Alumni can post company, role, location, experience, skills, deadline, application link and referral availability.
- Volunteer, Career Growth, Special Teams and My Contribution overview panels.
- Private Help form submits a request to the backend (not shown in public community feed).

## New MySQL-backed API endpoints
- `GET/POST /api/alumni/community/posts`
- `GET/POST /api/alumni/community/jobs`
- `POST /api/alumni/community/help`

SQLAlchemy models create corresponding tables on startup via the project's existing `Base.metadata.create_all` setup:
- `alumni_community_posts`
- `alumni_job_opportunities`
- `alumni_help_requests`

## Setup
1. Configure backend environment and MySQL using the existing project README / `.env.example`.
2. Start backend using `backend/run_backend.bat` or `python -m uvicorn app.main:app --reload` from the backend folder.
3. Start frontend from `frontend` with `npm install` then `npm run dev`.

## Notes
- This package extends the uploaded project while retaining its original modules.
- Existing project modules for Alumni Profile, Alumni Association availability, Alumni Projects, volunteering and assigned students remain in place.
- Community post and job data are database-backed. External email/WhatsApp delivery, likes/comments/connect requests, admin review workflows, QR certificate verification, and profile completion persistence are not yet fully wired in this extension and should be added in subsequent development passes.
- Frontend build could not be run in this environment because dependency installation timed out; backend Python syntax checks passed.
