"""Member 4 Module — Learning Recommendation Engine.

Responsibilities:
- Consume Skill Gap Analysis results (Member 3) and Course Catalog (Member 2).
- Recommend suitable courses for each missing or partial skill.
- Exclude courses already completed by the learner.
- Sort recommendations by gap type (missing first), priority (high first), and difficulty.
"""
from backend.config import LEVEL_LABELS
from backend.database import get_connection
from backend.modules.m3_gap_analysis import analyze_gaps


def get_recommendations(learner_id: int):
    gap_data, status = analyze_gaps(learner_id)
    if status != 200:
        return gap_data, status

    gap_skills = gap_data["missing"] + gap_data["partial"]
    if not gap_skills:
        return {
            "learner_id": learner_id,
            "target_role_title": gap_data["target_role_title"],
            "readiness_percent": gap_data["readiness_percent"],
            "recommendations": [],
            "message": "All target-role skills are satisfied! Great job.",
        }, 200

    conn = get_connection()
    progress_rows = conn.execute(
        "SELECT course_id, status, percent_complete, score FROM progress WHERE learner_id = ?",
        (learner_id,),
    ).fetchall()
    progress_map = {r["course_id"]: dict(r) for r in progress_rows}

    recommendations = []
    for g in gap_skills:
        courses = conn.execute(
            """
            SELECT c.id, c.title, c.description, c.skill_id, s.name AS skill_name,
                   c.difficulty, c.duration_hrs, c.content_url
            FROM courses c
            JOIN skills s ON s.id = c.skill_id
            WHERE c.skill_id = ?
            ORDER BY ABS(c.difficulty - ?), c.difficulty ASC
            """,
            (g["skill_id"], g["required_level"]),
        ).fetchall()

        for c in courses:
            prog = progress_map.get(c["id"], {})
            if prog.get("status") == "completed":
                continue

            recommendations.append(
                {
                    "course_id": c["id"],
                    "title": c["title"],
                    "description": c["description"],
                    "skill_id": c["skill_id"],
                    "skill_name": c["skill_name"],
                    "difficulty": c["difficulty"],
                    "difficulty_label": LEVEL_LABELS.get(c["difficulty"], "Beginner"),
                    "duration_hrs": c["duration_hrs"],
                    "content_url": c["content_url"],
                    "gap_type": g["status"],
                    "priority": g["priority"],
                    "reason": (
                        f"Missing skill required at {g['required_level_label']} level."
                        if g["status"] == "missing"
                        else f"Upgrade from {g['current_level_label']} to {g['required_level_label']}."
                    ),
                    "progress_status": prog.get("status", "not_started"),
                    "percent_complete": prog.get("percent_complete", 0),
                }
            )
    conn.close()

    # Sort: missing before partial, high priority before medium, easier first
    recommendations.sort(
        key=lambda r: (
            0 if r["gap_type"] == "missing" else 1,
            0 if r["priority"] == "high" else 1,
            r["difficulty"],
            r["title"],
        )
    )

    return {
        "learner_id": learner_id,
        "target_role_title": gap_data["target_role_title"],
        "readiness_percent": gap_data["readiness_percent"],
        "total_recommended": len(recommendations),
        "recommendations": recommendations,
    }, 200
