"""Member 6 Module — Reporting & Analytics Export.

Responsibilities:
- Aggregate learner profile (M1), skill gaps (M3), and progress/scores (M5).
- Generate a comprehensive readiness report JSON for the dashboard and printable PDF view.
- Export the report as a downloadable CSV file.
"""
import csv
import io
from datetime import datetime
from backend.modules.m1_auth_profile import get_profile
from backend.modules.m3_gap_analysis import analyze_gaps
from backend.modules.m5_progress_assessments import get_learner_progress


def generate_report(learner_id: int):
    profile = get_profile(learner_id)
    if not profile:
        return {"error": "Learner not found."}, 404

    gap_data, _ = analyze_gaps(learner_id)
    all_progress = get_learner_progress(learner_id)

    tracked = [p for p in all_progress if p["status"] != "not_started" or p["score"] is not None]
    completed = [p for p in all_progress if p["status"] == "completed"]
    in_progress = [p for p in all_progress if p["status"] == "in_progress"]
    scored = [p["score"] for p in all_progress if p["score"] is not None]
    avg_score = round(sum(scored) / len(scored), 1) if scored else None

    return {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "learner": {
            "id": profile["id"],
            "name": profile["name"],
            "email": profile["email"],
            "target_role_title": profile["target_role_title"],
            "current_skills": profile["skills"],
        },
        "summary": {
            "readiness_percent": gap_data["readiness_percent"],
            "total_required_skills": gap_data["total_required"],
            "matched_skills": gap_data["matched_count"],
            "partial_skills": gap_data["partial_count"],
            "missing_skills": gap_data["missing_count"],
            "courses_completed": len(completed),
            "courses_in_progress": len(in_progress),
            "average_score": avg_score,
        },
        "skill_gaps": gap_data["skills"],
        "course_progress": tracked,
    }, 200


def export_report_csv(learner_id: int) -> str:
    """Build a CSV string summarizing learner skills, gaps, and course progress."""
    report, status = generate_report(learner_id)
    if status != 200:
        return ""

    buf = io.StringIO()
    writer = csv.writer(buf)

    writer.writerow(["Smart LMS Readiness Report"])
    writer.writerow(["Learner", report["learner"]["name"]])
    writer.writerow(["Email", report["learner"]["email"]])
    writer.writerow(["Target Role", report["learner"]["target_role_title"] or "Not Set"])
    writer.writerow(["Generated At", report["generated_at"]])
    writer.writerow(["Role Readiness (%)", report["summary"]["readiness_percent"]])
    writer.writerow(["Average Assessment Score (%)", report["summary"]["average_score"] if report["summary"]["average_score"] is not None else "N/A"])
    writer.writerow([])

    writer.writerow(["SKILL GAP ANALYSIS"])
    writer.writerow(["Skill", "Category", "Current Level", "Required Level", "Priority", "Status"])
    for s in report["skill_gaps"]:
        writer.writerow([
            s["skill_name"],
            s["category"],
            s["current_level_label"],
            s["required_level_label"],
            s["priority"],
            s["status"].upper(),
        ])
    writer.writerow([])

    writer.writerow(["COURSE PROGRESS & ASSESSMENTS"])
    writer.writerow(["Course Title", "Skill", "Status", "Percent Complete", "Assessment Score (%)"])
    for c in report["course_progress"]:
        writer.writerow([
            c["title"],
            c["skill_name"],
            c["status"],
            c["percent_complete"],
            c["score"] if c["score"] is not None else "N/A",
        ])

    return buf.getvalue()
