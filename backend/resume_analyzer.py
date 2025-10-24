import io
import os
import re
from typing import List, Dict

from pdfminer.high_level import extract_text as pdf_extract_text
from docx import Document

# Optional LLM (set OPENAI_API_KEY env to enable)
USE_LLM = bool(os.getenv("OPENAI_API_KEY"))
if USE_LLM:
    try:
        from openai import OpenAI
        _client = OpenAI()
    except Exception:
        USE_LLM = False


def _read_pdf(file_bytes: bytes) -> str:
    with io.BytesIO(file_bytes) as f:
        return pdf_extract_text(f) or ""


def _read_docx(file_bytes: bytes) -> str:
    with io.BytesIO(file_bytes) as f:
        doc = Document(f)
    return "\n".join(p.text for p in doc.paragraphs)


def _extract_text(upload) -> str:
    filename = upload.filename.lower()
    file_bytes = upload.read()
    # reset pointer for any later use
    upload.stream.seek(0)

    if filename.endswith(".pdf"):
        return _read_pdf(file_bytes)
    elif filename.endswith(".docx"):
        return _read_docx(file_bytes)
    else:
        # fallback: try decode
        try:
            return file_bytes.decode("utf-8", errors="ignore")
        except Exception:
            return ""


DEFAULT_KEYWORDS = {
    # role: keywords (lowercase)
    "SDE": [
        "python", "java", "c++", "data structures", "algorithms", "system design",
        "oop", "rest", "docker", "kubernetes", "aws", "gcp", "azure", "git",
        "microservices", "sql", "nosql", "multithreading", "unit testing"
    ],
    "Data Scientist": [
        "python", "pandas", "numpy", "scikit-learn", "matplotlib", "seaborn",
        "statistics", "hypothesis testing", "regression", "classification",
        "clustering", "machine learning", "deep learning", "tensorflow", "pytorch",
        "nlp", "time series", "feature engineering", "model deployment"
    ],
    "Data Engineer": [
        "python", "sql", "spark", "hadoop", "etl", "airflow", "kafka",
        "data warehouse", "snowflake", "redshift", "bigquery", "aws", "gcp", "azure",
        "dbt", "lakehouse", "schema design"
    ],
    "Business Analyst": [
        "excel", "sql", "tableau", "power bi", "visualization", "dashboard",
        "kpi", "requirements gathering", "stakeholder", "storytelling", "a/b test"
    ],
    "QA Engineer": [
        "selenium", "automation", "python", "java", "test case", "bug life cycle",
        "api testing", "postman", "jmeter", "pytest", "cypress"
    ]
}

SECTION_REGEX = {
    "education": r"education|b\.?tech|bachelor|master|b\.?e\.?|m\.?tech",
    "experience": r"experience|work history|employment",
    "projects": r"projects?",
    "skills": r"skills|technologies|tech skills|technical skills",
    "certifications": r"certifications|courses|licenses"
}


def _keyword_score(text: str, target_role: str = "") -> Dict:
    text_low = text.lower()
    role = target_role if target_role in DEFAULT_KEYWORDS else "SDE"
    keywords = DEFAULT_KEYWORDS.get(role, [])
    hits = [kw for kw in keywords if re.search(rf"\b{re.escape(kw)}\b", text_low)]
    score = int(100 * len(hits) / max(1, len(keywords)))
    missing = [kw for kw in keywords if kw not in hits]
    return {"role": role, "score": score, "hits": hits, "missing": missing}


def _basic_checks(text: str) -> List[str]:
    items = []
    t = text.lower()
    for name, pattern in SECTION_REGEX.items():
        if not re.search(pattern, t):
            items.append(f"Consider adding a clear **{name.title()}** section.")
    if len(text) < 800:
        items.append("Resume looks short; aim for impact with quantified bullets.")
    if "linkedin.com" not in t:
        items.append("Add your LinkedIn (or portfolio/GitHub) for credibility.")
    return items


def _llm_feedback(text: str, role: str) -> List[str]:
    if not USE_LLM:
        return []
    try:
        prompt = (
            "You are an ATS and career coach. Review the following resume text for a "
            f"{role} role. Return 5 concise bullet points with specific, actionable improvements, "
            "and highlight missing hard skills if any.\n\n"
            f"=== RESUME TEXT START ===\n{text[:12000]}\n=== RESUME TEXT END ==="
        )
        resp = _client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
        )
        content = resp.choices[0].message.content.strip()
        # split into bullets sensibly
        bullets = [b.strip("-• ").strip() for b in content.split("\n") if b.strip()]
        return bullets[:8]
    except Exception:
        return []


def analyze_resume(upload, target_role: str = "") -> Dict:
    """
    Returns:
      {
        "file": "<name>",
        "ats": {"role": "...", "score": 0-100, "hits": [...], "missing": [...]},
        "suggestions": [...],
        "llm_feedback": [...optional...]
      }
    """
    text = _extract_text(upload)
    role = target_role if target_role in DEFAULT_KEYWORDS else (target_role or "SDE")

    ats = _keyword_score(text, target_role=role)
    suggestions = _basic_checks(text)
    llm = _llm_feedback(text, role)

    return {
        "file": upload.filename,
        "ats": ats,
        "suggestions": suggestions,
        "llm_feedback": llm
    }