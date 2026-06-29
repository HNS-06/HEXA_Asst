"""
HEXA OS - GitHub Integration
================================
Full GitHub API integration for repositories, issues, pull requests,
commits, notifications, and workflow management.
"""

import asyncio
import json
from typing import Optional
from datetime import datetime
from dataclasses import dataclass, field
from loguru import logger


@dataclass
class GitHubRepo:
    """GitHub repository info."""
    name: str = ""
    full_name: str = ""
    description: str = ""
    url: str = ""
    language: str = ""
    stars: int = 0
    forks: int = 0
    open_issues: int = 0
    is_private: bool = False
    created_at: str = ""
    updated_at: str = ""
    default_branch: str = "main"

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "full_name": self.full_name,
            "description": self.description,
            "url": self.url,
            "language": self.language,
            "stars": self.stars,
            "forks": self.forks,
            "open_issues": self.open_issues,
            "is_private": self.is_private,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "default_branch": self.default_branch,
        }


@dataclass
class GitHubIssue:
    """GitHub issue/PR info."""
    number: int = 0
    title: str = ""
    body: str = ""
    state: str = "open"
    author: str = ""
    labels: list[str] = field(default_factory=list)
    assignees: list[str] = field(default_factory=list)
    url: str = ""
    created_at: str = ""
    updated_at: str = ""
    comments: int = 0
    is_pr: bool = False

    def to_dict(self) -> dict:
        return {
            "number": self.number,
            "title": self.title,
            "body": self.body[:500],
            "state": self.state,
            "author": self.author,
            "labels": self.labels,
            "assignees": self.assignees,
            "url": self.url,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "comments": self.comments,
            "is_pr": self.is_pr,
        }


class GitHubIntegration:
    """GitHub API integration for HEXA OS.

    Capabilities:
    - Repository listing and details
    - Issue creation, listing, and management
    - Pull request operations
    - Commit history
    - Notification management
    - Search across repos
    - Star/fork operations
    - Webhook event handling
    """

    API_BASE = "https://api.github.com"

    def __init__(self, db=None, config=None) -> None:
        self.db = db
        self.config = config
        self._token: Optional[str] = None
        self._username: Optional[str] = None
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize GitHub integration."""
        if self._initialized:
            return

        # Try to load token from environment
        import os
        self._token = os.environ.get("GITHUB_TOKEN")

        # Try to load from config
        if self.config and hasattr(self.config, 'github'):
            if hasattr(self.config.github, 'token'):
                self._token = self.config.github.token

        if self._token:
            await self._verify_token()
        else:
            logger.warning("GitHub token not configured. Set GITHUB_TOKEN env var.")

        self._initialized = True
        logger.info("GitHub Integration initialized")

    async def _request(
        self, method: str, endpoint: str, data: Optional[dict] = None
    ) -> Optional[dict]:
        """Make an authenticated GitHub API request."""
        import aiohttp

        url = f"{self.API_BASE}{endpoint}"
        headers = {
            "Accept": "application/vnd.github.v3+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self._token:
            headers["Authorization"] = f"token {self._token}"

        try:
            async with aiohttp.ClientSession() as session:
                async with session.request(
                    method, url, headers=headers, json=data, timeout=aiohttp.ClientTimeout(total=30)
                ) as resp:
                    if resp.status == 204:
                        return {"status": "success"}
                    if resp.status >= 400:
                        error_text = await resp.text()
                        logger.error(f"GitHub API error {resp.status}: {error_text[:200]}")
                        return None
                    return await resp.json()
        except Exception as e:
            logger.error(f"GitHub request error: {e}")
            return None

    async def _verify_token(self) -> bool:
        """Verify the GitHub token is valid."""
        result = await self._request("GET", "/user")
        if result:
            self._username = result.get("login")
            logger.info(f"GitHub authenticated as: {self._username}")
            return True
        return False

    # --- Repository Operations ---

    async def list_repos(
        self, sort: str = "updated", per_page: int = 30
    ) -> list[GitHubRepo]:
        """List user's repositories."""
        result = await self._request(
            "GET", f"/user/repos?sort={sort}&per_page={per_page}"
        )
        if not result:
            return []

        repos = []
        for r in result:
            repos.append(GitHubRepo(
                name=r.get("name", ""),
                full_name=r.get("full_name", ""),
                description=r.get("description", "") or "",
                url=r.get("html_url", ""),
                language=r.get("language", "") or "",
                stars=r.get("stargazers_count", 0),
                forks=r.get("forks_count", 0),
                open_issues=r.get("open_issues_count", 0),
                is_private=r.get("private", False),
                created_at=r.get("created_at", ""),
                updated_at=r.get("updated_at", ""),
                default_branch=r.get("default_branch", "main"),
            ))
        return repos

    async def get_repo(self, full_name: str) -> Optional[GitHubRepo]:
        """Get details of a specific repository."""
        result = await self._request("GET", f"/repos/{full_name}")
        if not result:
            return None

        return GitHubRepo(
            name=result.get("name", ""),
            full_name=result.get("full_name", ""),
            description=result.get("description", "") or "",
            url=result.get("html_url", ""),
            language=result.get("language", "") or "",
            stars=result.get("stargazers_count", 0),
            forks=result.get("forks_count", 0),
            open_issues=result.get("open_issues_count", 0),
            is_private=result.get("private", False),
            created_at=result.get("created_at", ""),
            updated_at=result.get("updated_at", ""),
            default_branch=result.get("default_branch", "main"),
        )

    async def get_repo_languages(self, full_name: str) -> dict:
        """Get languages used in a repository."""
        return await self._request("GET", f"/repos/{full_name}/languages") or {}

    # --- Issue Operations ---

    async def list_issues(
        self,
        full_name: str,
        state: str = "open",
        per_page: int = 30,
    ) -> list[GitHubIssue]:
        """List issues in a repository."""
        result = await self._request(
            "GET", f"/repos/{full_name}/issues?state={state}&per_page={per_page}"
        )
        if not result:
            return []

        issues = []
        for i in result:
            is_pr = "pull_request" in i
            issues.append(GitHubIssue(
                number=i.get("number", 0),
                title=i.get("title", ""),
                body=i.get("body", "") or "",
                state=i.get("state", ""),
                author=i.get("user", {}).get("login", ""),
                labels=[l.get("name", "") for l in i.get("labels", [])],
                assignees=[a.get("login", "") for a in i.get("assignees", [])],
                url=i.get("html_url", ""),
                created_at=i.get("created_at", ""),
                updated_at=i.get("updated_at", ""),
                comments=i.get("comments", 0),
                is_pr=is_pr,
            ))
        return issues

    async def create_issue(
        self,
        full_name: str,
        title: str,
        body: str = "",
        labels: Optional[list[str]] = None,
        assignees: Optional[list[str]] = None,
    ) -> Optional[GitHubIssue]:
        """Create a new issue."""
        data = {"title": title, "body": body}
        if labels:
            data["labels"] = labels
        if assignees:
            data["assignees"] = assignees

        result = await self._request("POST", f"/repos/{full_name}/issues", data)
        if not result:
            return None

        return GitHubIssue(
            number=result.get("number", 0),
            title=result.get("title", ""),
            body=result.get("body", "") or "",
            state=result.get("state", ""),
            author=result.get("user", {}).get("login", ""),
            url=result.get("html_url", ""),
            created_at=result.get("created_at", ""),
        )

    async def close_issue(self, full_name: str, issue_number: int) -> bool:
        """Close an issue."""
        result = await self._request(
            "PATCH", f"/repos/{full_name}/issues/{issue_number}",
            {"state": "closed"}
        )
        return result is not None

    # --- Pull Request Operations ---

    async def list_pull_requests(
        self, full_name: str, state: str = "open", per_page: int = 30
    ) -> list[GitHubIssue]:
        """List pull requests."""
        result = await self._request(
            "GET", f"/repos/{full_name}/pulls?state={state}&per_page={per_page}"
        )
        if not result:
            return []

        prs = []
        for pr in result:
            prs.append(GitHubIssue(
                number=pr.get("number", 0),
                title=pr.get("title", ""),
                body=pr.get("body", "") or "",
                state=pr.get("state", ""),
                author=pr.get("user", {}).get("login", ""),
                labels=[l.get("name", "") for l in pr.get("labels", [])],
                url=pr.get("html_url", ""),
                created_at=pr.get("created_at", ""),
                updated_at=pr.get("updated_at", ""),
                comments=pr.get("review_comments", 0),
                is_pr=True,
            ))
        return prs

    # --- Commit Operations ---

    async def list_commits(
        self, full_name: str, per_page: int = 20
    ) -> list[dict]:
        """List recent commits."""
        result = await self._request(
            "GET", f"/repos/{full_name}/commits?per_page={per_page}"
        )
        if not result:
            return []

        commits = []
        for c in result:
            commit_data = c.get("commit", {})
            commits.append({
                "sha": c.get("sha", "")[:8],
                "message": commit_data.get("message", ""),
                "author": commit_data.get("author", {}).get("name", ""),
                "date": commit_data.get("author", {}).get("date", ""),
                "url": c.get("html_url", ""),
            })
        return commits

    # --- Search ---

    async def search_repos(self, query: str, per_page: int = 10) -> list[GitHubRepo]:
        """Search for repositories."""
        result = await self._request(
            "GET", f"/search/repositories?q={query}&per_page={per_page}"
        )
        if not result:
            return []

        repos = []
        for r in result.get("items", []):
            repos.append(GitHubRepo(
                name=r.get("name", ""),
                full_name=r.get("full_name", ""),
                description=r.get("description", "") or "",
                url=r.get("html_url", ""),
                language=r.get("language", "") or "",
                stars=r.get("stargazers_count", 0),
                forks=r.get("forks_count", 0),
                open_issues=r.get("open_issues_count", 0),
                is_private=r.get("private", False),
            ))
        return repos

    async def search_code(self, query: str, per_page: int = 10) -> list[dict]:
        """Search code across repositories."""
        result = await self._request(
            "GET", f"/search/code?q={query}&per_page={per_page}"
        )
        if not result:
            return []

        return [
            {
                "name": item.get("name", ""),
                "path": item.get("path", ""),
                "repository": item.get("repository", {}).get("full_name", ""),
                "url": item.get("html_url", ""),
            }
            for item in result.get("items", [])
        ]

    # --- Notifications ---

    async def get_notifications(self, per_page: int = 20) -> list[dict]:
        """Get unread notifications."""
        result = await self._request("GET", f"/notifications?per_page={per_page}")
        if not result:
            return []

        notifications = []
        for n in result:
            notifications.append({
                "id": n.get("id"),
                "type": n.get("type", ""),
                "repo": n.get("repository", {}).get("full_name", ""),
                "title": n.get("subject", {}).get("title", ""),
                "url": n.get("subject", {}).get("url", ""),
                "unread": n.get("unread", True),
                "updated_at": n.get("updated_at", ""),
            })
        return notifications

    # --- User Info ---

    async def get_user_info(self, username: Optional[str] = None) -> Optional[dict]:
        """Get user profile information."""
        endpoint = f"/users/{username}" if username else "/user"
        return await self._request("GET", endpoint)

    async def get_rate_limit(self) -> Optional[dict]:
        """Check API rate limit status."""
        return await self._request("GET", "/rate_limit")

    def get_status(self) -> dict:
        """Get integration status."""
        return {
            "authenticated": self._token is not None,
            "username": self._username or "unknown",
            "initialized": self._initialized,
        }
