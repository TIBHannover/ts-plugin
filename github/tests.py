from user_service.libs.test_config import BaseTest
from user_service.libs.test_helpers import TestHelper
import copy
import json
from github.models import GithubIssueRequestModel
from datetime import datetime as _time
from unittest.mock import patch

from django.test import RequestFactory, SimpleTestCase, override_settings

from github.views import get_issues_for_ontology
from user_service.libs.terminology_service import github_issue_repository


class TestTermRequest(BaseTest):

    @classmethod
    def setUpTestData(cls) -> None:
        super().setUpTestData()
        cls.term_request_data = {
            "title": "test issue",
            "content": "test content",
            "repo_url": "https://github.com/TIBHannover/rsc-cmo",
            "ontology_id": "vibso",
            "issueType": "termRequest",
        }
        cls.term_request_url = "/github/submit_issue/"

    def test_term_request_should_fail_without_issue_title(self):
        post_data = copy.copy(self.term_request_data)
        del post_data["title"]
        headers = self.github_request_headers
        response = self.client.post(
            self.term_request_url,
            headers=headers,
            data=json.dumps(post_data),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("Mandatory Fields are missing", response.content.decode())

    def test_term_request_should_fail_without_issue_content(self):
        post_data = copy.copy(self.term_request_data)
        del post_data["content"]
        headers = self.github_request_headers
        response = self.client.post(
            self.term_request_url,
            headers=headers,
            data=json.dumps(post_data),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("Mandatory Fields are missing", response.content.decode())

    def test_term_request_should_fail_without_issue_tracker_url(self):
        post_data = copy.copy(self.term_request_data)
        del post_data["repo_url"]
        headers = self.github_request_headers
        response = self.client.post(
            self.term_request_url,
            headers=headers,
            data=json.dumps(post_data),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("Mandatory Fields are missing", response.content.decode())

    def test_term_request_should_fail_without_ontology_id(self):
        post_data = copy.copy(self.term_request_data)
        del post_data["ontology_id"]
        headers = self.github_request_headers
        response = self.client.post(
            self.term_request_url,
            headers=headers,
            data=json.dumps(post_data),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("Mandatory Fields are missing", response.content.decode())

    def test_term_request_should_fail_without_issue_type(self):
        post_data = copy.copy(self.term_request_data)
        del post_data["issueType"]
        headers = self.github_request_headers
        response = self.client.post(
            self.term_request_url,
            headers=headers,
            data=json.dumps(post_data),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("Mandatory Fields are missing", response.content.decode())

    def test_term_request_should_fail_when_ontology_is_not_hosted_on_github(self):
        post_data = copy.copy(self.term_request_data)
        post_data["repo_url"] = "https://www.some_other_system.com/issues"
        headers = self.github_request_headers
        response = self.client.post(
            self.term_request_url,
            headers=headers,
            data=json.dumps(post_data),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("Ontology is not hosted on Github", response.content.decode())

    def test_term_request_should_fail_for_orcid_user(self):
        post_data = copy.copy(self.term_request_data)
        headers = self.orcid_request_headers
        response = self.client.post(
            self.term_request_url,
            headers=headers,
            data=json.dumps(post_data),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "Only github users can use this feature",
            response.json()["_result"]["error"],
        )

    def test_term_request_should_success(self):
        post_data = copy.copy(self.term_request_data)
        headers = self.github_request_headers
        response = self.client.post(
            self.term_request_url,
            headers=headers,
            data=json.dumps(post_data),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertIsNot(response.json()["_result"]["new_issue_url"], False)

    def test_term_request_list_should_success(self):
        github_issue_db_entry = {
            "user": self.github_user,
            "created_at": _time.now(),
            "ontology_id": self.test_ontology_id,
            "issue_content": "test content",
            "issue_title": "test issue",
            "issue_url": "http://",
            "client_ts": "general",
            "issue_type": "termRequest",
        }
        github_issue_record = GithubIssueRequestModel(**github_issue_db_entry)
        github_issue_record.save()

        response = self.client.get(
            "/github/get_submited_issues/", headers=self.github_request_headers
        )
        self.assertEqual(response.status_code, 200)
        self.assertGreater(len(response.json()["_result"]["submited_issues"]), 0)
        self.assertEqual(
            response.json()["_result"]["submited_issues"][0]["ontology_id"], "vibso"
        )


class GithubIssueRepositoryTests(SimpleTestCase):
    def test_metadata_precedence_and_fallbacks(self):
        for ontology, expected in (
            ({"tracker": "https://github.com/tracker/repo/issues/",
              "versioned_url": "https://raw.githubusercontent.com/versioned/repo/main/ontology.owl",
              "versionIRI": "https://github.com/version/repo/file.owl",
              "homepage": "https://github.com/home/repo"}, "tracker/repo"),
            ({"versioned_url": "https://raw.githubusercontent.com/Alhakam/dot/refs/heads/master/ontology.ttl",
              "http://www.w3.org/2002/07/owl#versionIRI": "https://w3id.org/dot/0.8",
              "homepage": "https://alhakam.github.io/dot"}, "Alhakam/dot"),
            ({"http://www.w3.org/2002/07/owl#versionIRI":
              "https://raw.githubusercontent.com/owner/repo/main/ontology.owl",
              "homepage": "https://github.com/home/repo"}, "owner/repo"),
            ({"tracker": "https://gitlab.com/other/repo/issues",
              "versionIRI": "https://raw.githubusercontent.com/Alhakam/dot/refs/heads/master/ontology.ttl",
              "homepage": "https://github.com/home/repo"}, "Alhakam/dot"),
            ({"versionIri": "https://github.com/version/repo/blob/main/ontology.owl"}, "version/repo"),
            ({"tracker": "https://github.com/other/repo",
              "versionIRI": "https://example.org/ontology.owl",
              "homepage": "https://github.com/home/repo.git"}, "home/repo"),
            ({"homepage": ["https://example.org", "https://github.com/home/repo"]}, "home/repo"),
            ({}, ""),
            ({"tracker": "https://gitlab.com/owner/repo/issues",
              "versionIRI": "https://example.org/ontology.owl",
              "homepage": "https://example.org"}, ""),
            ({"tracker": "https://github.com.evil.example/owner/repo/issues"}, ""),
            ({"tracker": "https://github.com/../repo/issues"}, ""),
            ({"tracker": "https://[invalid", "versionIRI": 12,
              "homepage": "https://github.com/home/repo"}, "home/repo"),
        ):
            with self.subTest(ontology=ontology):
                self.assertEqual(github_issue_repository(ontology), expected)

    def test_http_metadata_is_normalized_to_https(self):
        for field, url in (
            ("tracker", "http://github.com/owner/repo/issues"),
            ("versioned_url", "http://raw.githubusercontent.com/owner/repo/main/ontology.owl"),
            ("http://www.w3.org/2002/07/owl#versionIRI", "http://github.com/owner/repo/blob/main/ontology.owl"),
            ("versionIRI", "http://raw.githubusercontent.com/owner/repo/main/ontology.owl"),
            ("versionIri", "http://github.com/owner/repo/blob/main/ontology.owl"),
            ("homepage", "http://github.com/owner/repo"),
        ):
            with self.subTest(field=field):
                self.assertEqual(github_issue_repository({field: url}), "owner/repo")


@override_settings(GITHUB_REPOS_URL="https://api.github.com/repos/")
class GithubIssueListTests(SimpleTestCase):
    def setUp(self):
        for name, target in (
            ("fetch_ontology", "github.views.TerminologyService.fetch_ontology"),
            ("github_get", "github.views.requests.get"),
            ("headers", "github.views.GithubLib.create_github_request_header"),
            ("labels", "github.views.GithubLib.get_labels_for_issue"),
        ):
            patcher = patch(target)
            setattr(self, name, patcher.start())
            self.addCleanup(patcher.stop)
        self.fetch_ontology.return_value = {"tracker": "https://github.com/owner/repo/issues"}
        self.headers.return_value = {"Authorization": "Bearer test-token"}
        self.github_get.return_value.status_code = 200
        self.github_get.return_value.json.return_value = []

    def get_issues(self, **params):
        return get_issues_for_ontology(RequestFactory().get("/github/issuelist/", params))

    def test_missing_or_blank_ontology_id_returns_bad_request(self):
        for params in ({}, {"ontology_id": " "}, {"path": "owner/repo/issues"}):
            with self.subTest(params=params):
                response = self.get_issues(**params)
                self.assertEqual(response.status_code, 400)
                self.assertIn(b"ontology_id is required", response.content)
        self.fetch_ontology.assert_not_called()
        self.github_get.assert_not_called()

    def test_issues_are_filtered_and_upstream_labels_preserved(self):
        self.fetch_ontology.return_value = {
            "versioned_url": "https://raw.githubusercontent.com/Alhakam/dot/refs/heads/master/ontology.ttl",
            "http://www.w3.org/2002/07/owl#versionIRI": "https://w3id.org/dot/0.8",
            "homepage": "https://alhakam.github.io/dot",
        }
        self.github_get.return_value.json.return_value = [
            {"id": 1, "title": "Issue", "labels": [{"name": "bug"}]},
            {"id": 2, "pull_request": {}},
        ]
        response = self.get_issues(ontology_id=" dot ", type="issue", state="open", size=10, page=2)
        self.assertEqual(response.status_code, 200)
        self.fetch_ontology.assert_called_once_with("dot")
        self.github_get.assert_called_once_with(
            "https://api.github.com/repos/Alhakam/dot/issues?state=open&per_page=10&page=2",
            headers=self.headers.return_value,
        )
        self.labels.assert_not_called()
        self.assertEqual(json.loads(response.content), {"_result": {
            "issues": [{"id": 1, "title": "Issue", "labels": [{"name": "bug"}]}],
            "hosted_on_github": True,
        }})

    @override_settings(GITHUB_REPOS_URL="https://api.github.com/repos")
    def test_pull_requests_use_fallback_repository(self):
        self.fetch_ontology.return_value = {
            "versionIRI": "http://raw.githubusercontent.com/owner/repo/main/ontology.owl",
        }
        self.github_get.return_value.json.return_value = [
            {"id": 2, "pull_request": {}, "labels": [{"name": "enhancement"}]},
        ]
        response = self.get_issues(ontology_id="dot", type="pr", state="closed", size=5, page=1)
        self.github_get.assert_called_once_with(
            "https://api.github.com/repos/owner/repo/pulls?state=closed&per_page=5&page=1",
            headers=self.headers.return_value,
        )
        self.assertEqual(json.loads(response.content)["_result"]["issues"], [
            {"id": 2, "pull_request": {}, "labels": [{"name": "enhancement"}]},
        ])
        self.labels.assert_not_called()

    def test_non_github_ontology_skips_github_call(self):
        self.fetch_ontology.return_value = {"tracker": "https://gitlab.com/owner/repo/issues"}
        response = self.get_issues(ontology_id="dot", type="issue")
        self.assertEqual(json.loads(response.content), {
            "_result": {"issues": [], "hosted_on_github": False},
        })
        self.github_get.assert_not_called()
        self.labels.assert_not_called()

    def test_github_error_preserves_hosted_flag(self):
        self.github_get.return_value.status_code = 404
        response = self.get_issues(ontology_id="dot", type="issue")
        self.assertEqual(json.loads(response.content), {
            "_result": {"issues": [], "hosted_on_github": True},
        })
        self.labels.assert_not_called()
