import re
from urllib.parse import quote, urlsplit

import requests
from django.conf import settings


class TerminologyService:
    def fetch_ontology(self, ontology_id):
        base = (settings.OLS_API_BASE_URL or "").rstrip("/")
        if not base:
            raise ValueError("OLS_API_BASE_URL is not configured")
        base = re.sub(r"/api/(?:v2/)?ontologies$", "/api", base)
        response = requests.get(
            f"{base}/v2/ontologies/{quote(ontology_id.strip().lower(), safe='')}",
            params={"lang": "en"}, timeout=20,
        )
        response.raise_for_status()
        ontology = response.json()
        if not isinstance(ontology, dict):
            raise ValueError("Invalid ontology metadata")
        return ontology


def github_repository(ontology):
    fields = ("repo_url",) if ontology.get("repo_url") else ("tracker",)
    for field in fields:
        url = ontology.get(field)
        if not isinstance(url, str):
            continue
        parsed = urlsplit(url.strip())
        parts = parsed.path.strip("/").split("/")
        if (parsed.scheme == "https" and parsed.netloc.lower() == "github.com"
                and len(parts) >= 2):
            owner, repo = parts[:2]
            repo = repo.removesuffix(".git")
            if (owner not in (".", "..") and repo not in (".", "..")
                    and re.fullmatch(r"[A-Za-z0-9_.-]+", owner) and re.fullmatch(r"[A-Za-z0-9_.-]+", repo)):
                return f"{owner}/{repo}"
    return ""


def github_issue_repository(ontology):
    for field in (
        "tracker", "versioned_url", "http://www.w3.org/2002/07/owl#versionIRI",
        "versionIRI", "versionIri", "homepage",
    ):
        urls = ontology.get(field) or []
        for url in urls if isinstance(urls, list) else [urls]:
            if not isinstance(url, str):
                continue
            try:
                parsed = urlsplit(url.strip())
            except ValueError:
                continue
            if parsed.scheme == "http":
                parsed = parsed._replace(scheme="https")
            if field == "tracker":
                if parsed.path.strip("/").split("/")[2:3] != ["issues"]:
                    continue
            elif parsed.netloc.lower() == "raw.githubusercontent.com":
                parsed = parsed._replace(netloc="github.com")
            repository = github_repository({"tracker": parsed.geturl()})
            if repository:
                return repository
    return ""
