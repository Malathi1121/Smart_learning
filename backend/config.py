"""Shared configuration for the Smart Learning Management Platform."""
import os
import secrets

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "smart_lms.db")
FRONTEND_DIR = os.path.join(BASE_DIR, "frontend")

# Secret key for signing auth tokens (override with SMART_LMS_SECRET env var in production)
SECRET_KEY = os.environ.get("SMART_LMS_SECRET", secrets.token_hex(32))

# Passing score threshold (%) for course assessments
PASSING_SCORE = 70

# Proficiency level labels shared across all modules
LEVEL_LABELS = {
    0: "None",
    1: "Beginner",
    2: "Intermediate",
    3: "Advanced",
}
