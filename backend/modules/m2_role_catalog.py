"""Member 2 Module — Target Role & Course Catalog (Admin / Trainer).

Responsibilities:
- List all skills, job roles (with required skills), and courses.
- Allow Admin/Trainer to create new job roles, attach required skills, and add courses + quizzes.
"""
import json
from backend.config import LEVEL_LABELS, PASSING_SCORE
from backend.database import get_connection
from backend.seed import _make_questions


def list_skills():
    conn = get_connection()
    rows = conn.execute("SELECT id, name, category FROM skills ORDER BY name").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def create_skill(name: str, category: str = "Technical"):
    name = (name or "").strip()
    if not name:
        return {"error": "Skill name is required."}, 400
    conn = get_connection()
    try:
        cur = conn.execute("INSERT INTO skills (name, category) VALUES (?, ?)", (name, category.strip() or "Technical"))
        conn.commit()
        skill_id = cur.lastrowid
    except Exception:
        conn.close()
        return {"error": "Skill already exists."}, 409
    conn.close()
    return {"id": skill_id, "name": name, "category": category}, 201


def list_roles():
    """Return all job roles along with their required skills."""
    conn = get_connection()
    roles = conn.execute("SELECT id, title, description FROM job_roles ORDER BY title").fetchall()
    result = []
    for r in roles:
        reqs = conn.execute(
            """
            SELECT rs.skill_id, s.name AS skill_name, s.category, rs.required_level, rs.priority
            FROM role_skills rs
            JOIN skills s ON s.id = rs.skill_id
            WHERE rs.role_id = ?
            ORDER BY CASE rs.priority WHEN 'high' THEN 0 ELSE 1 END, s.name
            """,
            (r["id"],),
        ).fetchall()
        result.append(
            {
                "id": r["id"],
                "title": r["title"],
                "description": r["description"],
                "required_skills": [
                    {
                        "skill_id": q["skill_id"],
                        "skill_name": q["skill_name"],
                        "category": q["category"],
                        "required_level": q["required_level"],
                        "required_level_label": LEVEL_LABELS.get(q["required_level"], "Beginner"),
                        "priority": q["priority"],
                    }
                    for q in reqs
                ],
            }
        )
    conn.close()
    return result


def get_role_skills(role_id: int):
    conn = get_connection()
    role = conn.execute("SELECT id, title, description FROM job_roles WHERE id = ?", (role_id,)).fetchone()
    if not role:
        conn.close()
        return None
    reqs = conn.execute(
        """
        SELECT rs.skill_id, s.name AS skill_name, s.category, rs.required_level, rs.priority
        FROM role_skills rs
        JOIN skills s ON s.id = rs.skill_id
        WHERE rs.role_id = ?
        ORDER BY CASE rs.priority WHEN 'high' THEN 0 ELSE 1 END, s.name
        """,
        (role_id,),
    ).fetchall()
    conn.close()
    return {
        "id": role["id"],
        "title": role["title"],
        "description": role["description"],
        "required_skills": [dict(q) for q in reqs],
    }


def create_role(data: dict):
    title = (data.get("title") or "").strip()
    description = (data.get("description") or "").strip()
    required_skills = data.get("required_skills") or []
    if not title:
        return {"error": "Role title is required."}, 400

    conn = get_connection()
    try:
        cur = conn.execute("INSERT INTO job_roles (title, description) VALUES (?, ?)", (title, description))
        role_id = cur.lastrowid
        for item in required_skills:
            sid = int(item["skill_id"])
            req_level = max(1, min(3, int(item.get("required_level", 1))))
            priority = "medium" if item.get("priority") == "medium" else "high"
            conn.execute(
                "INSERT OR REPLACE INTO role_skills (role_id, skill_id, required_level, priority) VALUES (?, ?, ?, ?)",
                (role_id, sid, req_level, priority),
            )
        conn.commit()
    except Exception as exc:
        conn.close()
        if "UNIQUE" in str(exc).upper():
            return {"error": "A role with this title already exists."}, 409
        return {"error": f"Failed to create role: {exc}"}, 400
    conn.close()
    return get_role_skills(role_id), 201


def list_courses(skill_id=None):
    conn = get_connection()
    base_sql = """
        SELECT c.id, c.title, c.description, c.skill_id, s.name AS skill_name,
               c.difficulty, c.duration_hrs, c.content_url
        FROM courses c
        JOIN skills s ON s.id = c.skill_id
    """
    if skill_id:
        rows = conn.execute(base_sql + " WHERE c.skill_id = ? ORDER BY c.difficulty, c.title", (skill_id,)).fetchall()
    else:
        rows = conn.execute(base_sql + " ORDER BY s.name, c.difficulty, c.title").fetchall()
    conn.close()
    return [
        {
            **dict(r),
            "difficulty_label": LEVEL_LABELS.get(r["difficulty"], "Beginner"),
        }
        for r in rows
    ]


def create_course(data: dict):
    title = (data.get("title") or "").strip()
    description = (data.get("description") or "").strip()
    skill_id = data.get("skill_id")
    difficulty = max(1, min(3, int(data.get("difficulty", 1))))
    duration_hrs = float(data.get("duration_hrs", 4.0))
    content_url = (data.get("content_url") or "#").strip()

    if not title or not skill_id:
        return {"error": "Course title and skill_id are required."}, 400

    conn = get_connection()
    skill = conn.execute("SELECT name FROM skills WHERE id = ?", (int(skill_id),)).fetchone()
    if not skill:
        conn.close()
        return {"error": "Selected skill does not exist."}, 400
    try:
        cur = conn.execute(
            """
            INSERT INTO courses (title, description, skill_id, difficulty, duration_hrs, content_url)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (title, description, int(skill_id), difficulty, duration_hrs, content_url),
        )
        course_id = cur.lastrowid
        questions = data.get("questions") or _make_questions(skill["name"], title)
        conn.execute(
            "INSERT INTO assessments (course_id, questions_json, passing_score) VALUES (?, ?, ?)",
            (course_id, json.dumps(questions), int(data.get("passing_score", PASSING_SCORE))),
        )
        conn.commit()
    except Exception as exc:
        conn.close()
        if "UNIQUE" in str(exc).upper():
            return {"error": "A course with this title already exists."}, 409
        return {"error": f"Failed to create course: {exc}"}, 400
    conn.close()
    return {
        "id": course_id,
        "title": title,
        "description": description,
        "skill_id": int(skill_id),
        "skill_name": skill["name"],
        "difficulty": difficulty,
        "difficulty_label": LEVEL_LABELS.get(difficulty, "Beginner"),
        "duration_hrs": duration_hrs,
        "content_url": content_url,
    }, 201
