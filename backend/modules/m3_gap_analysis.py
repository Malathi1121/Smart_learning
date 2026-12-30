"""Member 3 Module — Skill Gap Analysis Engine.

Responsibilities:
- Compare learner's current skills against target role's required skills.
- Classify each required skill as:
    - 'matched' : learner_level >= required_level
    - 'partial' : 0 < learner_level < required_level
    - 'missing' : learner_level == 0
- Compute overall Role Readiness Score (%).
"""
from backend.config import LEVEL_LABELS
from backend.database import get_connection


def analyze_gaps(learner_id: int):
    """Return a structured skill gap analysis report for a learner."""
    conn = get_connection()
    user = conn.execute(
        """
        SELECT u.id, u.name, u.target_role_id, r.title AS target_role_title
        FROM users u
        LEFT JOIN job_roles r ON r.id = u.target_role_id
        WHERE u.id = ?
        """,
        (learner_id,),
    ).fetchone()
    if not user:
        conn.close()
        return {"error": "Learner not found."}, 404

    if not user["target_role_id"]:
        conn.close()
        return {
            "learner_id": user["id"],
            "learner_name": user["name"],
            "target_role_id": None,
            "target_role_title": None,
            "readiness_percent": 0,
            "total_required": 0,
            "matched_count": 0,
            "partial_count": 0,
            "missing_count": 0,
            "skills": [],
            "matched": [],
            "partial": [],
            "missing": [],
        }, 200

    learner_rows = conn.execute(
        "SELECT skill_id, level FROM learner_skills WHERE learner_id = ?",
        (learner_id,),
    ).fetchall()
    learner_map = {r["skill_id"]: r["level"] for r in learner_rows}

    req_rows = conn.execute(
        """
        SELECT rs.skill_id, s.name AS skill_name, s.category, rs.required_level, rs.priority
        FROM role_skills rs
        JOIN skills s ON s.id = rs.skill_id
        WHERE rs.role_id = ?
        ORDER BY CASE rs.priority WHEN 'high' THEN 0 ELSE 1 END, s.name
        """,
        (user["target_role_id"],),
    ).fetchall()
    conn.close()

    skills_comparison = []
    matched, partial, missing = [], [], []
    readiness_points = 0.0

    for req in req_rows:
        sid = req["skill_id"]
        current_lvl = learner_map.get(sid, 0)
        req_lvl = req["required_level"]

        if current_lvl >= req_lvl:
            status = "matched"
            readiness_points += 1.0
        elif current_lvl > 0:
            status = "partial"
            readiness_points += round(current_lvl / req_lvl, 2)
        else:
            status = "missing"

        entry = {
            "skill_id": sid,
            "skill_name": req["skill_name"],
            "category": req["category"],
            "priority": req["priority"],
            "current_level": current_lvl,
            "current_level_label": LEVEL_LABELS.get(current_lvl, "None"),
            "required_level": req_lvl,
            "required_level_label": LEVEL_LABELS.get(req_lvl, "Beginner"),
            "gap_levels": max(0, req_lvl - current_lvl),
            "status": status,
        }
        skills_comparison.append(entry)
        if status == "matched":
            matched.append(entry)
        elif status == "partial":
            partial.append(entry)
        else:
            missing.append(entry)

    total_required = len(req_rows)
    readiness_percent = round((readiness_points / total_required) * 100) if total_required else 0

    return {
        "learner_id": user["id"],
        "learner_name": user["name"],
        "target_role_id": user["target_role_id"],
        "target_role_title": user["target_role_title"],
        "readiness_percent": readiness_percent,
        "total_required": total_required,
        "matched_count": len(matched),
        "partial_count": len(partial),
        "missing_count": len(missing),
        "skills": skills_comparison,
        "matched": matched,
        "partial": partial,
        "missing": missing,
    }, 200
