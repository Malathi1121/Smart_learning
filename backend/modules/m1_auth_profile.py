"""Member 1 Module — Authentication & Learner Profile Management.

Responsibilities:
- User registration & login with PBKDF2 password hashing and HMAC-signed tokens.
- Read/update learner profile (name, target job role, current skills + levels).
"""
import base64
import hashlib
import hmac
import json
import time
from backend.config import LEVEL_LABELS, SECRET_KEY
from backend.database import get_connection, hash_password, verify_password

TOKEN_TTL_SECONDS = 60 * 60 * 24 * 7  # 7 days


def _b64_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("utf-8").rstrip("=")


def _b64_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_token(user_id: int, role: str) -> str:
    """Create a signed stateless token encoding user_id, role, and expiry."""
    payload = {"uid": user_id, "role": role, "exp": int(time.time()) + TOKEN_TTL_SECONDS}
    body = _b64_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = hmac.new(SECRET_KEY.encode("utf-8"), body.encode("utf-8"), hashlib.sha256).digest()
    return f"{body}.{_b64_encode(sig)}"


def verify_token(token: str):
    """Validate token signature and expiry. Returns dict or None."""
    if not token or "." not in token:
        return None
    body, sig = token.split(".", 1)
    expected = _b64_encode(hmac.new(SECRET_KEY.encode("utf-8"), body.encode("utf-8"), hashlib.sha256).digest())
    if not hmac.compare_digest(sig, expected):
        return None
    try:
        payload = json.loads(_b64_decode(body).decode("utf-8"))
    except Exception:
        return None
    if payload.get("exp", 0) < int(time.time()):
        return None
    return payload


def register_user(name: str, email: str, password: str, target_role_id=None, role: str = "learner"):
    """Register a new user account. Only 'learner' is allowed via self-registration."""
    name = (name or "").strip()
    email = (email or "").strip().lower()
    if not name or not email or not password or len(password) < 4:
        return {"error": "Name, valid email, and password (min 4 chars) are required."}, 400

    safe_role = "learner" if role not in ("learner",) else role
    conn = get_connection()
    try:
        if target_role_id is None:
            first_role = conn.execute("SELECT id FROM job_roles ORDER BY id LIMIT 1").fetchone()
            target_role_id = first_role["id"] if first_role else None
        cur = conn.execute(
            "INSERT INTO users (name, email, password_hash, role, target_role_id) VALUES (?, ?, ?, ?, ?)",
            (name, email, hash_password(password), safe_role, target_role_id),
        )
        conn.commit()
        user_id = cur.lastrowid
    except Exception as exc:
        conn.close()
        if "UNIQUE" in str(exc).upper():
            return {"error": "An account with this email already exists."}, 409
        return {"error": f"Registration failed: {exc}"}, 400
    conn.close()

    token = create_token(user_id, safe_role)
    profile = get_profile(user_id)
    return {"token": token, "user": profile}, 201


def login_user(email: str, password: str):
    """Authenticate an existing user and return a signed token + profile."""
    email = (email or "").strip().lower()
    conn = get_connection()
    row = conn.execute("SELECT id, password_hash, role FROM users WHERE email = ?", (email,)).fetchone()
    conn.close()
    if not row or not verify_password(password or "", row["password_hash"]):
        return {"error": "Invalid email or password."}, 401

    token = create_token(row["id"], row["role"])
    return {"token": token, "user": get_profile(row["id"])}, 200


def get_profile(user_id: int):
    """Fetch complete learner profile including skills, target role, and completed courses."""
    conn = get_connection()
    user = conn.execute(
        """
        SELECT u.id, u.name, u.email, u.role, u.target_role_id, r.title AS target_role_title
        FROM users u
        LEFT JOIN job_roles r ON r.id = u.target_role_id
        WHERE u.id = ?
        """,
        (user_id,),
    ).fetchone()
    if not user:
        conn.close()
        return None

    skills_rows = conn.execute(
        """
        SELECT s.id AS skill_id, s.name AS skill_name, s.category, ls.level
        FROM learner_skills ls
        JOIN skills s ON s.id = ls.skill_id
        WHERE ls.learner_id = ?
        ORDER BY s.name
        """,
        (user_id,),
    ).fetchall()

    completed_rows = conn.execute(
        """
        SELECT c.id AS course_id, c.title, s.name AS skill_name, p.score, p.updated_at
        FROM progress p
        JOIN courses c ON c.id = p.course_id
        JOIN skills s ON s.id = c.skill_id
        WHERE p.learner_id = ? AND p.status = 'completed'
        ORDER BY p.updated_at DESC
        """,
        (user_id,),
    ).fetchall()
    conn.close()

    return {
        "id": user["id"],
        "name": user["name"],
        "email": user["email"],
        "role": user["role"],
        "target_role_id": user["target_role_id"],
        "target_role_title": user["target_role_title"],
        "skills": [
            {
                "skill_id": r["skill_id"],
                "skill_name": r["skill_name"],
                "category": r["category"],
                "level": r["level"],
                "level_label": LEVEL_LABELS.get(r["level"], "Beginner"),
            }
            for r in skills_rows
        ],
        "completed_courses": [dict(r) for r in completed_rows],
    }


def update_profile(user_id: int, data: dict):
    """Update learner name, target_role_id, and/or replace/upsert skills."""
    conn = get_connection()
    cur = conn.cursor()

    if "name" in data and str(data["name"]).strip():
        cur.execute("UPDATE users SET name = ? WHERE id = ?", (str(data["name"]).strip(), user_id))

    if "target_role_id" in data:
        tr_id = data["target_role_id"]
        if tr_id is not None:
            exists = cur.execute("SELECT id FROM job_roles WHERE id = ?", (tr_id,)).fetchone()
            if not exists:
                conn.close()
                return {"error": "Selected target role does not exist."}, 400
        cur.execute("UPDATE users SET target_role_id = ? WHERE id = ?", (tr_id, user_id))

    if "skills" in data and isinstance(data["skills"], list):
        cur.execute("DELETE FROM learner_skills WHERE learner_id = ?", (user_id,))
        for item in data["skills"]:
            skill_id = int(item["skill_id"])
            level = max(1, min(3, int(item.get("level", 1))))
            cur.execute(
                "INSERT OR REPLACE INTO learner_skills (learner_id, skill_id, level) VALUES (?, ?, ?)",
                (user_id, skill_id, level),
            )

    conn.commit()
    conn.close()
    return get_profile(user_id), 200
