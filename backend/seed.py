"""Seed script with realistic job roles, skills, courses, MCQ quizzes, and demo users."""
import json
from backend.config import PASSING_SCORE
from backend.database import get_connection, hash_password


def _make_questions(skill_name: str, course_title: str):
    """Build 3 straightforward MCQ questions per course for prototype grading."""
    return [
        {
            "id": 1,
            "question": f"What is a primary goal of learning {skill_name}?",
            "options": [
                f"To apply {skill_name} effectively to real-world tasks",
                "To avoid using any data or software tools",
                "To replace all team communication",
                "To slow down project workflows",
            ],
            "answer": 0,
        },
        {
            "id": 2,
            "question": f"In '{course_title}', which practice leads to the best retention?",
            "options": [
                "Skipping all exercises",
                "Combining hands-on practice with core concepts",
                "Memorizing titles without practicing",
                "Ignoring feedback from assessments",
            ],
            "answer": 1,
        },
        {
            "id": 3,
            "question": f"How should you verify mastery of {skill_name} in this LMS?",
            "options": [
                "By closing the browser tab",
                "By changing your password",
                "By completing the module and passing the assessment",
                "By deleting your profile skills",
            ],
            "answer": 2,
        },
    ]


def seed_db():
    """Populate the database once with starter roles, skills, courses, quizzes, and users."""
    conn = get_connection()
    cur = conn.cursor()

    existing_roles = cur.execute("SELECT COUNT(*) FROM job_roles").fetchone()[0]
    if existing_roles > 0:
        conn.close()
        return

    # 1. Skills
    skills_data = [
        ("Python", "Programming"),
        ("SQL", "Data"),
        ("Statistics", "Data"),
        ("Power BI", "Visualization"),
        ("Excel", "Data"),
        ("Machine Learning", "AI/ML"),
        ("Deep Learning", "AI/ML"),
        ("HTML/CSS", "Web"),
        ("JavaScript", "Web"),
        ("React", "Web"),
        ("REST APIs", "Backend"),
        ("Git", "DevOps"),
        ("Docker", "DevOps"),
        ("Cloud Basics", "Cloud"),
        ("UI/UX Design", "Design"),
        ("Figma", "Design"),
    ]
    skill_ids = {}
    for name, category in skills_data:
        cur.execute("INSERT INTO skills (name, category) VALUES (?, ?)", (name, category))
        skill_ids[name] = cur.lastrowid

    # 2. Target Job Roles
    roles_data = [
        (
            "Data Analyst",
            "Analyzes datasets, builds dashboards, and communicates actionable insights using SQL, Python, Statistics, and BI tools.",
            [("Python", 2, "high"), ("SQL", 2, "high"), ("Statistics", 2, "high"), ("Power BI", 1, "high"), ("Excel", 2, "medium")],
        ),
        (
            "Full-Stack Developer",
            "Builds complete web applications across frontend UI, backend REST APIs, and relational databases.",
            [("HTML/CSS", 2, "high"), ("JavaScript", 2, "high"), ("React", 2, "high"), ("REST APIs", 2, "high"), ("SQL", 1, "medium"), ("Git", 2, "high")],
        ),
        (
            "ML Engineer",
            "Designs, trains, and deploys machine learning models into reliable production systems.",
            [("Python", 3, "high"), ("Statistics", 2, "high"), ("Machine Learning", 2, "high"), ("Deep Learning", 1, "medium"), ("Docker", 1, "medium"), ("Git", 2, "high")],
        ),
        (
            "Cloud Engineer",
            "Provisions, automates, and monitors scalable cloud infrastructure and containerized services.",
            [("Cloud Basics", 2, "high"), ("Docker", 2, "high"), ("Git", 2, "high"), ("Python", 1, "medium"), ("REST APIs", 1, "medium")],
        ),
        (
            "UI/UX Designer",
            "Designs intuitive user journeys, wireframes, prototypes, and accessible visual interfaces.",
            [("UI/UX Design", 2, "high"), ("Figma", 2, "high"), ("HTML/CSS", 1, "medium"), ("Git", 1, "medium")],
        ),
    ]
    role_ids = {}
    for title, desc, reqs in roles_data:
        cur.execute("INSERT INTO job_roles (title, description) VALUES (?, ?)", (title, desc))
        rid = cur.lastrowid
        role_ids[title] = rid
        for s_name, req_level, priority in reqs:
            cur.execute(
                "INSERT INTO role_skills (role_id, skill_id, required_level, priority) VALUES (?, ?, ?, ?)",
                (rid, skill_ids[s_name], req_level, priority),
            )

    # 3. Courses + Assessments
    courses_data = [
        ("Python Foundations", "Core Python syntax, functions, collections, and scripting.", "Python", 1, 6.0, "https://docs.python.org/3/tutorial/"),
        ("Intermediate Python for Data", "List comprehensions, OOP, pandas, and data wrangling.", "Python", 2, 8.0, "https://pandas.pydata.org/docs/"),
        ("Advanced Python Engineering", "Decorators, async programming, profiling, and packaging.", "Python", 3, 10.0, "https://docs.python.org/3/"),
        ("SQL Query Essentials", "SELECT, WHERE, JOINs, and basic aggregations.", "SQL", 1, 4.0, "https://www.sqlite.org/lang.html"),
        ("SQL Analytics & Window Functions", "CTEs, subqueries, window functions, and query tuning.", "SQL", 2, 6.0, "https://www.postgresql.org/docs/"),
        ("Statistics Fundamentals for Analysts", "Mean, variance, probability, distributions, and hypothesis testing.", "Statistics", 2, 7.5, "https://www.khanacademy.org/math/statistics-probability"),
        ("Power BI Dashboards 101", "Connect data sources, clean data, and publish interactive reports.", "Power BI", 1, 5.0, "https://learn.microsoft.com/en-us/power-bi/"),
        ("Excel for Business Analytics", "Pivot tables, lookup formulas, charts, and conditional formatting.", "Excel", 2, 5.0, "https://support.microsoft.com/excel"),
        ("Machine Learning with Scikit-Learn", "Supervised and unsupervised learning, model evaluation, and pipelines.", "Machine Learning", 2, 10.0, "https://scikit-learn.org/stable/"),
        ("Deep Learning Starter", "Neural networks, backpropagation, and intro to PyTorch.", "Deep Learning", 1, 8.0, "https://pytorch.org/tutorials/"),
        ("HTML & CSS Responsive Layouts", "Semantic HTML, Flexbox, CSS Grid, and mobile-first design.", "HTML/CSS", 2, 6.0, "https://developer.mozilla.org/en-US/docs/Learn"),
        ("Modern JavaScript Essentials", "ES6+, DOM manipulation, fetch API, and async/await.", "JavaScript", 2, 7.0, "https://developer.mozilla.org/en-US/docs/Web/JavaScript"),
        ("React UI Development", "Components, props, state hooks, and client-side routing.", "React", 2, 9.0, "https://react.dev/learn"),
        ("Building REST APIs", "HTTP methods, status codes, JSON contracts, and authentication.", "REST APIs", 2, 6.0, "https://restfulapi.net/"),
        ("Git & Team Collaboration", "Branching, pull requests, resolving merge conflicts, and code review.", "Git", 2, 3.0, "https://git-scm.com/doc"),
        ("Docker Containers Basics", "Images, Dockerfiles, containers, and local compose workflows.", "Docker", 1, 4.5, "https://docs.docker.com/get-started/"),
        ("Cloud Computing Basics", "IAM, compute, storage, networking, and deployment fundamentals.", "Cloud Basics", 2, 6.0, "https://cloud.google.com/docs"),
        ("UI/UX Design Principles", "User research, wireframing, visual hierarchy, and usability testing.", "UI/UX Design", 2, 6.0, "https://www.nngroup.com/articles/"),
        ("Figma Prototyping Lab", "Frames, components, auto-layout, and interactive prototypes.", "Figma", 2, 5.0, "https://help.figma.com/"),
    ]
    course_ids = {}
    for title, desc, s_name, diff, hrs, url in courses_data:
        cur.execute(
            "INSERT INTO courses (title, description, skill_id, difficulty, duration_hrs, content_url) VALUES (?, ?, ?, ?, ?, ?)",
            (title, desc, skill_ids[s_name], diff, hrs, url),
        )
        cid = cur.lastrowid
        course_ids[title] = cid
        cur.execute(
            "INSERT INTO assessments (course_id, questions_json, passing_score) VALUES (?, ?, ?)",
            (cid, json.dumps(_make_questions(s_name, title)), PASSING_SCORE),
        )

    # 4. Demo Users (Learner matching the Data Analyst example + Admin + Trainer)
    cur.execute(
        "INSERT INTO users (name, email, password_hash, role, target_role_id) VALUES (?, ?, ?, ?, ?)",
        ("Ananya Sharma", "learner@demo.com", hash_password("demo123"), "learner", role_ids["Data Analyst"]),
    )
    ananya_id = cur.lastrowid

    # Ananya already knows Python (2) and SQL (2), and has completed Excel (1) only partially or none yet
    cur.execute("INSERT INTO learner_skills (learner_id, skill_id, level) VALUES (?, ?, ?)", (ananya_id, skill_ids["Python"], 2))
    cur.execute("INSERT INTO learner_skills (learner_id, skill_id, level) VALUES (?, ?, ?)", (ananya_id, skill_ids["SQL"], 2))
    cur.execute("INSERT INTO learner_skills (learner_id, skill_id, level) VALUES (?, ?, ?)", (ananya_id, skill_ids["Excel"], 1))

    # Completed foundational courses for Ananya
    cur.execute(
        "INSERT INTO progress (learner_id, course_id, status, percent_complete, score) VALUES (?, ?, 'completed', 100, 92)",
        (ananya_id, course_ids["Intermediate Python for Data"]),
    )
    cur.execute(
        "INSERT INTO progress (learner_id, course_id, status, percent_complete, score) VALUES (?, ?, 'completed', 100, 88)",
        (ananya_id, course_ids["SQL Analytics & Window Functions"]),
    )

    cur.execute(
        "INSERT INTO users (name, email, password_hash, role, target_role_id) VALUES (?, ?, ?, ?, ?)",
        ("Prof. Rajesh Verma", "trainer@demo.com", hash_password("trainer123"), "trainer", None),
    )
    cur.execute(
        "INSERT INTO users (name, email, password_hash, role, target_role_id) VALUES (?, ?, ?, ?, ?)",
        ("Admin User", "admin@demo.com", hash_password("admin123"), "admin", None),
    )

    conn.commit()
    conn.close()
