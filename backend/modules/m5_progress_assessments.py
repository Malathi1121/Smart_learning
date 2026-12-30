"""Member 5 Module — Progress Tracking & Assessments.

Responsibilities:
- Record course progress status ('not_started', 'in_progress', 'completed') and percent complete.
- Serve MCQ quiz questions for a course (without leaking correct answers).
- Grade submitted quiz answers, record score, and automatically upgrade learner skill on pass (>= 70%).
"""
import json
from backend.config import LEVEL_LABELS, PASSING_SCORE
from backend.database import get_connection


def get_learner_progress(learner_id: int):
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT c.id AS course_id, c.title, c.description, c.skill_id, s.name AS skill_name,
               c.difficulty, c.duration_hrs, c.content_url,
               COALESCE(p.status, 'not_started') AS status,
               COALESCE(p.percent_complete, 0) AS percent_complete,
               p.score, p.updated_at
        FROM courses c
        JOIN skills s ON s.id = c.skill_id
        LEFT JOIN progress p ON p.course_id = c.id AND p.learner_id = ?
        ORDER BY
            CASE COALESCE(p.status, 'not_started')
                WHEN 'in_progress' THEN 0
                WHEN 'completed' THEN 1
                ELSE 2
            END,
            s.name, c.difficulty
        """,
        (learner_id,),
    ).fetchall()
    conn.close()
    return [
        {
            **dict(r),
            "difficulty_label": LEVEL_LABELS.get(r["difficulty"], "Beginner"),
        }
        for r in rows
    ]


def update_progress(learner_id: int, course_id: int, status: str, percent_complete=None):
    allowed = {"not_started", "in_progress", "completed"}
    if status not in allowed:
        return {"error": f"Status must be one of {sorted(allowed)}."}, 400

    if percent_complete is None:
        percent_complete = 0 if status == "not_started" else (50 if status == "in_progress" else 100)
    percent_complete = max(0, min(100, int(percent_complete)))

    conn = get_connection()
    course = conn.execute("SELECT id, title FROM courses WHERE id = ?", (course_id,)).fetchone()
    if not course:
        conn.close()
        return {"error": "Course not found."}, 404

    existing = conn.execute(
        "SELECT score FROM progress WHERE learner_id = ? AND course_id = ?",
        (learner_id, course_id),
    ).fetchone()
    existing_score = existing["score"] if existing else None

    conn.execute(
        """
        INSERT INTO progress (learner_id, course_id, status, percent_complete, score, updated_at)
        VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(learner_id, course_id) DO UPDATE SET
            status = excluded.status,
            percent_complete = excluded.percent_complete,
            updated_at = CURRENT_TIMESTAMP
        """,
        (learner_id, course_id, status, percent_complete, existing_score),
    )
    conn.commit()
    conn.close()
    return {
        "learner_id": learner_id,
        "course_id": course_id,
        "course_title": course["title"],
        "status": status,
        "percent_complete": percent_complete,
        "score": existing_score,
    }, 200


def get_assessment(course_id: int):
    """Return quiz questions for a course without exposing the answer key."""
    conn = get_connection()
    row = conn.execute(
        """
        SELECT a.id, a.course_id, c.title AS course_title, s.name AS skill_name,
               a.questions_json, a.passing_score
        FROM assessments a
        JOIN courses c ON c.id = a.course_id
        JOIN skills s ON s.id = c.skill_id
        WHERE a.course_id = ?
        """,
        (course_id,),
    ).fetchone()
    conn.close()
    if not row:
        return {"error": "Assessment not found for this course."}, 404

    questions = json.loads(row["questions_json"])
    sanitized = [
        {"id": q["id"], "question": q["question"], "options": q["options"]}
        for q in questions
    ]
    return {
        "assessment_id": row["id"],
        "course_id": row["course_id"],
        "course_title": row["course_title"],
        "skill_name": row["skill_name"],
        "passing_score": row["passing_score"],
        "questions": sanitized,
    }, 200


def submit_assessment(learner_id: int, course_id: int, answers: dict):
    """Grade MCQ answers, update course progress, and upgrade skill level if passed."""
    conn = get_connection()
    row = conn.execute(
        """
        SELECT a.questions_json, a.passing_score, c.skill_id, c.difficulty, c.title AS course_title,
               s.name AS skill_name
        FROM assessments a
        JOIN courses c ON c.id = a.course_id
        JOIN skills s ON s.id = c.skill_id
        WHERE a.course_id = ?
        """,
        (course_id,),
    ).fetchone()
    if not row:
        conn.close()
        return {"error": "Assessment not found for this course."}, 404

    questions = json.loads(row["questions_json"])
    total = len(questions)
    correct = 0
    for q in questions:
        qid = str(q["id"])
        submitted = answers.get(qid)
        if submitted is not None and int(submitted) == int(q["answer"]):
            correct += 1

    score = round((correct / total) * 100) if total else 0
    passing_score = row["passing_score"] or PASSING_SCORE
    passed = score >= passing_score

    new_status = "completed" if passed else "in_progress"
    new_percent = 100 if passed else 60

    conn.execute(
        """
        INSERT INTO progress (learner_id, course_id, status, percent_complete, score, updated_at)
        VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(learner_id, course_id) DO UPDATE SET
            status = excluded.status,
            percent_complete = excluded.percent_complete,
            score = excluded.score,
            updated_at = CURRENT_TIMESTAMP
        """,
        (learner_id, course_id, new_status, new_percent, score),
    )

    skill_upgraded = False
    new_skill_level = None
    if passed:
        existing_skill = conn.execute(
            "SELECT level FROM learner_skills WHERE learner_id = ? AND skill_id = ?",
            (learner_id, row["skill_id"]),
        ).fetchone()
        current_level = existing_skill["level"] if existing_skill else 0
        target_level = max(current_level, row["difficulty"])
        if target_level > current_level:
            conn.execute(
                """
                INSERT INTO learner_skills (learner_id, skill_id, level)
                VALUES (?, ?, ?)
                ON CONFLICT(learner_id, skill_id) DO UPDATE SET level = excluded.level
                """,
                (learner_id, row["skill_id"], target_level),
            )
            skill_upgraded = True
        new_skill_level = target_level

    conn.commit()
    conn.close()

    return {
        "course_id": course_id,
        "course_title": row["course_title"],
        "skill_name": row["skill_name"],
        "correct": correct,
        "total": total,
        "score": score,
        "passing_score": passing_score,
        "passed": passed,
        "status": new_status,
        "skill_upgraded": skill_upgraded,
        "new_skill_level": new_skill_level,
        "new_skill_level_label": LEVEL_LABELS.get(new_skill_level, "None") if new_skill_level is not None else None,
    }, 200
