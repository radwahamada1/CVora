"""Skill taxonomy: canonical names and synonyms used for deterministic matching
and for the fact gate (a rewritten bullet may not introduce a skill the source
does not support). Extend SYNONYMS freely; keys are canonical lowercase names."""
from __future__ import annotations

import re
from functools import lru_cache

from .text import norm

SYNONYMS: dict[str, list[str]] = {
    # languages
    "python": ["python3", "py"], "javascript": ["js", "ecmascript"], "typescript": ["ts"],
    "java": [], "c++": ["cpp"], "c#": ["csharp", "c sharp"], "go": ["golang"], "rust": [],
    "ruby": [], "php": [], "kotlin": [], "swift": [], "scala": [], "r": [], "matlab": [],
    "sql": [], "bash": ["shell scripting", "shell"], "html": ["html5"], "css": ["css3"],
    # data / ml
    "machine learning": ["ml"], "deep learning": ["dl"], "artificial intelligence": ["ai"],
    "natural language processing": ["nlp"], "computer vision": ["cv"], "llm": ["large language models", "llms"],
    "pytorch": ["torch"], "tensorflow": ["tf"], "keras": [], "scikit-learn": ["sklearn", "scikit learn"],
    "pandas": [], "numpy": [], "spark": ["apache spark", "pyspark"], "hadoop": [], "airflow": ["apache airflow"],
    "dbt": [], "kafka": ["apache kafka"], "tableau": [], "power bi": ["powerbi"], "excel": ["microsoft excel"],
    "statistics": ["statistical analysis"], "data analysis": ["data analytics"], "etl": ["elt"],
    "data visualization": ["data visualisation"], "a/b testing": ["ab testing", "experimentation"],
    # databases
    "postgresql": ["postgres", "psql"], "mysql": [], "mongodb": ["mongo"], "redis": [], "sqlite": [],
    "elasticsearch": ["elastic search"], "snowflake": [], "bigquery": ["big query"], "dynamodb": [],
    "oracle": [], "sql server": ["mssql", "microsoft sql server"],
    # cloud / devops
    "aws": ["amazon web services"], "azure": ["microsoft azure"], "gcp": ["google cloud", "google cloud platform"],
    "docker": ["containers", "containerization"], "kubernetes": ["k8s"], "terraform": [], "ansible": [],
    "ci/cd": ["cicd", "continuous integration", "continuous delivery", "continuous deployment"],
    "jenkins": [], "github actions": [], "gitlab ci": [], "linux": ["unix"], "git": ["github", "gitlab"],
    "microservices": ["micro-services", "microservice"], "serverless": ["lambda", "aws lambda"],
    "observability": ["monitoring"], "prometheus": [], "grafana": [],
    # web / frameworks
    "react": ["react.js", "reactjs"], "angular": ["angularjs"], "vue": ["vue.js", "vuejs"],
    "node.js": ["node", "nodejs"], "django": [], "flask": [], "fastapi": [], "spring": ["spring boot"],
    ".net": ["dotnet", "asp.net"], "rest": ["rest api", "restful", "rest apis"], "graphql": [],
    "next.js": ["nextjs"], "tailwind": ["tailwindcss"],
    # practices
    "agile": ["scrum", "kanban"], "test-driven development": ["tdd"], "unit testing": ["unit tests"],
    "system design": ["distributed systems"], "api design": [], "security": ["cybersecurity", "infosec"],
    "project management": [], "product management": [], "stakeholder management": [],
    "leadership": ["team leadership", "people management"], "mentoring": ["mentorship", "coaching"],
    "communication": ["communication skills"], "figma": [], "ux": ["user experience"], "ui": ["user interface"],
    # certifications / degrees (helps matching)
    "pmp": ["project management professional"], "aws certified": ["aws certification"],
    "bachelor": ["bachelor's", "bachelors", "bsc", "b.sc", "ba", "bs", "undergraduate degree"],
    "master": ["master's", "masters", "msc", "m.sc", "ms", "ma", "mba"], "phd": ["ph.d", "doctorate"],
}

# Terms too ambiguous to detect as a skill inside free text (they still match
# when the user lists them explicitly as skills).
_AMBIGUOUS_IN_TEXT = {"r", "go", "ai", "cv", "ts", "ml", "dl", "py", "ba", "bs", "ms", "ma", "tf", "node",
                      "shell", "containers", "monitoring", "lambda", "github", "gitlab", "unix", "experimentation",
                      "coaching", "spring"}


@lru_cache(maxsize=1)
def _alias_index() -> dict[str, str]:
    idx: dict[str, str] = {}
    for canon, alts in SYNONYMS.items():
        idx[norm(canon)] = canon
        for a in alts:
            idx.setdefault(norm(a), canon)
    return idx


def canonical(term: str) -> str:
    """Canonical skill name for a term (or the normalised term itself)."""
    n = norm(term)
    return _alias_index().get(n, n)


@lru_cache(maxsize=1)
def _detect_regex() -> re.Pattern:
    names = [a for a in _alias_index() if a not in _AMBIGUOUS_IN_TEXT]
    names.sort(key=len, reverse=True)
    return re.compile(r"(?<![\w+#])(" + "|".join(re.escape(n) for n in names) + r")(?![\w+#])")


def find_skills(text: str, extra: list[str] | None = None) -> set[str]:
    """Canonical skills mentioned in free text. `extra` adds user-defined skill
    names (from the profile) so custom skills are detected too."""
    t = norm(text)
    found = {_alias_index()[m.group(1)] for m in _detect_regex().finditer(t)}
    for e in extra or []:
        ne = norm(e)
        if ne and len(ne) > 1 and re.search(r"(?<![\w+#])" + re.escape(ne) + r"(?![\w+#])", t):
            found.add(canonical(e))
    return found
