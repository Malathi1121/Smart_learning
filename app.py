"""Smart Learning Management & Skill Recommendation Platform — Server Entry Point.

Zero-dependency Python 3 server using only the standard library + SQLite.
Run with:
    python app.py
Then open:
    http://localhost:8000
"""
import json
import mimetypes
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from backend.config import FRONTEND_DIR
from backend.database import init_db
from backend.seed import seed_db
from backend.modules import (
    m1_auth_profile as m1,
    m2_role_catalog as m2,
    m3_gap_analysis as m3,
    m4_recommendations as m4,
    m5_progress_assessments as m5,
    m6_reporting as m6,
)

HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8000"))


class SmartLMSHandler(BaseHTTPRequestHandler):
    """HTTP router dispatching API requests to Modules M1–M6 and serving the frontend."""

    def log_message(self, fmt, *args):
        print(f"[SmartLMS] {self.address_string()} - {fmt % args}")

    def _send_json(self, payload, status: int = 200):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_text(self, text: str, content_type: str, filename: str = None, status: int = 200):
        body = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length == 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {}

    def _current_user(self):
        auth_header = self.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:].strip()
            return m1.verify_token(token)
        # Allow token query param for CSV downloads
        qs = parse_qs(urlparse(self.path).query)
        if "token" in qs:
            return m1.verify_token(qs["token"][0])
        return None

    def _require_auth(self):
        user = self._current_user()
        if not user:
            self._send_json({"error": "Authentication required."}, 401)
            return None
        return user

    def _require_staff(self):
        user = self._require_auth()
        if not user:
            return None
        if user.get("role") not in ("admin", "trainer"):
            self._send_json({"error": "Admin or Trainer privileges required."}, 403)
            return None
        return user

    def _serve_static(self, path: str):
        if path in ("/", ""):
            path = "/index.html"
        rel = path.lstrip("/")
        full_path = os.path.normpath(os.path.join(FRONTEND_DIR, rel))
        if not full_path.startswith(os.path.normpath(FRONTEND_DIR)) or not os.path.isfile(full_path):
            full_path = os.path.join(FRONTEND_DIR, "index.html")
        mime, _ = mimetypes.guess_type(full_path)
        with open(full_path, "rb") as f:
            content = f.read()
        self.send_response(200)
        self.send_header("Content-Type", mime or "application/octet-stream")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    # ---------------- GET ----------------
    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if not path.startswith("/api/"):
            return self._serve_static(path)

        # Health check
        if path == "/api/health":
            return self._send_json({"status": "ok", "modules": ["M1", "M2", "M3", "M4", "M5", "M6"]})

        # M1: Profile
        if path == "/api/profile":
            user = self._require_auth()
            if not user:
                return
            profile = m1.get_profile(user["uid"])
            return self._send_json(profile) if profile else self._send_json({"error": "Not found"}, 404)

        # M2: Roles, Skills, Courses
        if path == "/api/skills":
            return self._send_json(m2.list_skills())
        if path == "/api/roles":
            return self._send_json(m2.list_roles())
        match = re.fullmatch(r"/api/roles/(\d+)/skills", path)
        if match:
            data = m2.get_role_skills(int(match.group(1)))
            return self._send_json(data) if data else self._send_json({"error": "Role not found"}, 404)
        if path == "/api/courses":
            sid = int(qs["skill_id"][0]) if "skill_id" in qs else None
            return self._send_json(m2.list_courses(sid))

        # M3: Skill Gap Analysis
        if path == "/api/analysis/gaps":
            user = self._require_auth()
            if not user:
                return
            data, status = m3.analyze_gaps(user["uid"])
            return self._send_json(data, status)

        # M4: Recommendations
        if path == "/api/recommendations":
            user = self._require_auth()
            if not user:
                return
            data, status = m4.get_recommendations(user["uid"])
            return self._send_json(data, status)

        # M5: Progress & Assessments
        if path == "/api/progress":
            user = self._require_auth()
            if not user:
                return
            return self._send_json(m5.get_learner_progress(user["uid"]))
        match = re.fullmatch(r"/api/assessments/(\d+)", path)
        if match:
            user = self._require_auth()
            if not user:
                return
            data, status = m5.get_assessment(int(match.group(1)))
            return self._send_json(data, status)

        # M6: Reporting & Export
        if path == "/api/reports":
            user = self._require_auth()
            if not user:
                return
            data, status = m6.generate_report(user["uid"])
            return self._send_json(data, status)
        if path == "/api/reports/export":
            user = self._require_auth()
            if not user:
                return
            csv_text = m6.export_report_csv(user["uid"])
            return self._send_text(csv_text, "text/csv; charset=utf-8", filename="readiness_report.csv")

        return self._send_json({"error": f"Endpoint not found: {path}"}, 404)

    # ---------------- POST ----------------
    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        data = self._read_json()

        # M1: Auth
        if path == "/api/auth/register":
            res, status = m1.register_user(
                data.get("name"), data.get("email"), data.get("password"), data.get("target_role_id")
            )
            return self._send_json(res, status)
        if path == "/api/auth/login":
            res, status = m1.login_user(data.get("email"), data.get("password"))
            return self._send_json(res, status)

        # M2: Admin/Trainer Catalog writes
        if path == "/api/skills":
            if not self._require_staff():
                return
            res, status = m2.create_skill(data.get("name"), data.get("category", "Technical"))
            return self._send_json(res, status)
        if path == "/api/roles":
            if not self._require_staff():
                return
            res, status = m2.create_role(data)
            return self._send_json(res, status)
        if path == "/api/courses":
            if not self._require_staff():
                return
            res, status = m2.create_course(data)
            return self._send_json(res, status)

        # M5: Progress & Assessment submission
        if path == "/api/progress/update":
            user = self._require_auth()
            if not user:
                return
            res, status = m5.update_progress(
                user["uid"], int(data.get("course_id", 0)), data.get("status", "in_progress"), data.get("percent_complete")
            )
            return self._send_json(res, status)
        if path == "/api/assessments/submit":
            user = self._require_auth()
            if not user:
                return
            res, status = m5.submit_assessment(
                user["uid"], int(data.get("course_id", 0)), data.get("answers", {})
            )
            return self._send_json(res, status)

        return self._send_json({"error": f"Endpoint not found: {path}"}, 404)

    # ---------------- PUT ----------------
    def do_PUT(self):
        parsed = urlparse(self.path)
        path = parsed.path
        data = self._read_json()

        # M1: Update Profile
        if path == "/api/profile":
            user = self._require_auth()
            if not user:
                return
            res, status = m1.update_profile(user["uid"], data)
            return self._send_json(res, status)

        return self._send_json({"error": f"Endpoint not found: {path}"}, 404)


def main():
    init_db()
    seed_db()
    server = ThreadingHTTPServer((HOST, PORT), SmartLMSHandler)
    print(f"Smart LMS running at http://{HOST}:{PORT}")
    print("Demo Learner: learner@demo.com / demo123")
    print("Demo Trainer: trainer@demo.com / trainer123")
    print("Demo Admin:   admin@demo.com   / admin123")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server.")
        server.server_close()


if __name__ == "__main__":
    main()
