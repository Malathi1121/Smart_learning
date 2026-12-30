# Smart Learning Management & Skill Recommendation Platform

A **zero-dependency** prototype built with **Python 3 (standard library) + SQLite + HTML/CSS/JS**, cleanly split into **6 individual modules** for a 6-member student team.

## Quick Start

```bash
python app.py
```

Then open **http://127.0.0.1:8000** in your browser.  
The SQLite database (`smart_lms.db`) is automatically created and seeded on first run.

## Demo Accounts

| Role | Email | Password | Notes |
| :--- | :--- | :--- | :--- |
| **Learner** | `learner@demo.com` | `demo123` | Ananya Sharma (*Python*, *SQL*, partial *Excel* → Target: **Data Analyst**) |
| **Trainer** | `trainer@demo.com` | `trainer123` | Can add skills, roles, and courses |
| **Admin** | `admin@demo.com` | `admin123` | Full catalog management |

## 6-Member Module Ownership

| Member | Module | Backend File | Primary API Endpoints |
| :--- | :--- | :--- | :--- |
| **Member 1** | Auth & Learner Profile | `backend/modules/m1_auth_profile.py` | `POST /api/auth/register`, `POST /api/auth/login`, `GET/PUT /api/profile` |
| **Member 2** | Role & Course Catalog | `backend/modules/m2_role_catalog.py` | `GET/POST /api/skills`, `GET/POST /api/roles`, `GET /api/roles/{id}/skills`, `GET/POST /api/courses` |
| **Member 3** | Skill Gap Analysis Engine | `backend/modules/m3_gap_analysis.py` | `GET /api/analysis/gaps` |
| **Member 4** | Recommendation Engine | `backend/modules/m4_recommendations.py` | `GET /api/recommendations` |
| **Member 5** | Progress & Assessments | `backend/modules/m5_progress_assessments.py` | `GET /api/progress`, `POST /api/progress/update`, `GET /api/assessments/{courseId}`, `POST /api/assessments/submit` |
| **Member 6** | Reporting & Export | `backend/modules/m6_reporting.py` | `GET /api/reports`, `GET /api/reports/export` (CSV) + Printable PDF view |

## Project Structure

```text
S_L/
├── app.py                     # HTTP server & router mounting M1–M6
├── README.md
├── backend/
│   ├── config.py              # DB path, secret key, passing threshold
│   ├── database.py            # SQLite schema (8 shared tables) & password hashing
│   ├── seed.py                # Seeds 5 roles, 16 skills, 19 courses, quizzes & demo users
│   ├── mock_data.json         # Shared fixture for offline module development
│   └── modules/
│       ├── m1_auth_profile.py
│       ├── m2_role_catalog.py
│       ├── m3_gap_analysis.py
│       ├── m4_recommendations.py
│       ├── m5_progress_assessments.py
│       └── m6_reporting.py
└── frontend/
    ├── index.html             # Single-page UI with tabs for M1–M6
    ├── styles.css             # Responsive dashboard + @media print PDF report CSS
    └── app.js                 # Frontend logic wired to all /api/* routes
```
