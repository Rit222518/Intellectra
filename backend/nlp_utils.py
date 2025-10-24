import re
import json

def _load_keys(questions_path: str):
    try:
        with open(questions_path, "r", encoding="utf-8") as f:
            db = json.load(f)
    except Exception:
        return [], []

    companies = list(db.keys())
    roles = set()
    for _, role_map in db.items():
        for r in role_map.keys():
            roles.add(r)
    return companies, sorted(list(roles))

def extract_company_and_role(message: str, questions_path: str):
    """
    Extract company and role from the free-form message
    by matching against the current questions.json keys.
    """
    companies, roles = _load_keys(questions_path)
    msg = message or ""
    found_company = None
    found_role = None

    for c in companies:
        if re.search(rf"\b{re.escape(c)}\b", msg, flags=re.IGNORECASE):
            found_company = c
            break

    for r in roles:
        if re.search(rf"\b{re.escape(r)}\b", msg, flags=re.IGNORECASE):
            found_role = r
            break

    return found_company, found_role