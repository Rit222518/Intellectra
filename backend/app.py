from flask import Flask, request, jsonify
from flask_cors import CORS
import json
import os

from nlp_utils import extract_company_and_role
from resume_analyzer import analyze_resume

app = Flask(__name__)
CORS(app)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
QUESTIONS_PATH = os.path.join(DATA_DIR, "questions.json")
ROADMAP_PATH = os.path.join(DATA_DIR, "roadmap.json")


def load_json(path: str):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


@app.get("/")
def root():
    return jsonify({"status": "ok", "message": "Intelectra backend running"}), 200


@app.post("/analyze")
def analyze():
    """Extract company and role from natural language."""
    data = request.get_json(silent=True) or {}
    message = data.get("message", "")
    company, role = extract_company_and_role(message, QUESTIONS_PATH)
    return jsonify({"company": company, "role": role})


@app.get("/catalog")
def catalog():
    """Return available companies, roles and sections for UI drop-downs."""
    qdb = load_json(QUESTIONS_PATH)
    out = []
    for company, roles in qdb.items():
        for role, sections in roles.items():
            out.append({
                "company": company,
                "role": role,
                "sections": list(sections.keys())
            })
    return jsonify(out)


@app.get("/get_questions")
def get_questions():
    """Return questions for company + role. Optional ?section=Coding/HR/System Design."""
    qdb = load_json(QUESTIONS_PATH)

    company = (request.args.get("company") or "").strip().lower()
    role = (request.args.get("role") or "").strip().lower()
    section = (request.args.get("section") or "").strip().lower()

    # case-insensitive matching
    company_key = next((c for c in qdb if c.lower() == company), None)
    if not company_key:
        return jsonify({"error": "Company not found"}), 404

    role_key = next((r for r in qdb[company_key] if r.lower() == role), None)
    if not role_key:
        return jsonify({"error": "Role not found"}), 404

    role_data = qdb[company_key][role_key]

    if section:
        section_key = next((s for s in role_data if s.lower() == section), None)
        if not section_key:
            return jsonify({"error": "Section not found"}), 404
        return jsonify({section_key: role_data[section_key]})

    # full role payload
    return jsonify(role_data)


@app.get("/get_roadmap")
def get_roadmap():
    """Return roadmap for a role and level."""
    rdb = load_json(ROADMAP_PATH)

    role = (request.args.get("role") or "").strip().lower()
    level = (request.args.get("level") or "").strip().lower()

    role_key = next((r for r in rdb if r.lower() == role), None)
    if not role_key:
        return jsonify({"error": "Role not found"}), 404

    if level:
        level_key = next((l for l in rdb[role_key] if l.lower() == level), None)
        if not level_key:
            return jsonify({"error": "Level not found"}), 404
        return jsonify({level_key: rdb[role_key][level_key]})

    # whole role roadmap
    return jsonify(rdb[role_key])


@app.post("/upload_resume")
def upload_resume():
    """Analyze resume file and compute ATS score + suggestions."""
    file = request.files.get("resume")
    target_role = request.form.get("target_role", "").strip()  # optional hint
    if not file:
        return jsonify({"error": "No file uploaded"}), 400

    result = analyze_resume(file, target_role=target_role)
    return jsonify(result)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)