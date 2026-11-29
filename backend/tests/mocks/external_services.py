"""Mock external services for testing."""
from typing import Optional, Dict, Any, List
from unittest.mock import AsyncMock, MagicMock


class MockEmailService:
    """Mock email sending service."""

    def __init__(self):
        self.sent_emails: List[Dict[str, Any]] = []
        self.should_fail = False
        self.fail_with = Exception("Email service failure")

    async def send_email(
        self,
        to: str,
        subject: str,
        body: str,
        from_email: Optional[str] = None,
        **kwargs
    ) -> bool:
        if self.should_fail:
            raise self.fail_with

        email = {
            "to": to,
            "subject": subject,
            "body": body,
            "from_email": from_email,
            "sent_at": "2024-01-01T00:00:00Z",
        }
        self.sent_emails.append(email)
        return True

    async def send_bulk(self, emails: List[Dict]) -> List[bool]:
        results = []
        for email in emails:
            try:
                await self.send_email(**email)
                results.append(True)
            except Exception:
                results.append(False)
        return results

    def reset(self):
        self.sent_emails = []


class MockBrowserAutomation:
    """Mock browser automation for testing."""

    def __init__(self):
        self.sessions: Dict[str, Dict] = {}
        self.should_fail = False
        self.fail_with = Exception("Browser automation failure")

    async def create_session(self, config: Dict) -> str:
        if self.should_fail:
            raise self.fail_with

        session_id = f"session_{len(self.sessions) + 1}"
        self.sessions[session_id] = {
            "id": session_id,
            "config": config,
            "status": "created",
            "steps": [],
        }
        return session_id

    async def run_session(self, session_id: str, actions: List[Dict]) -> Dict:
        if self.should_fail:
            raise self.fail_with

        if session_id not in self.sessions:
            raise Exception(f"Session {session_id} not found")

        session = self.sessions[session_id]
        session["status"] = "running"
        session["steps"] = actions

        # Simulate successful completion
        session["status"] = "completed"
        session["result"] = {"success": True, "data": "mock extraction result"}

        return session["result"]

    async def get_session_status(self, session_id: str) -> Dict:
        if session_id not in self.sessions:
            raise Exception(f"Session {session_id} not found")
        return self.sessions[session_id]


class MockVectorStore:
    """Mock vector database for embeddings/search."""

    def __init__(self):
        self.documents: Dict[str, Dict] = {}
        self.should_fail = False

    async def add(self, id: str, vector: List[float], metadata: Dict) -> bool:
        if self.should_fail:
            return False
        self.documents[id] = {"vector": vector, "metadata": metadata}
        return True

    async def search(self, vector: List[float], top_k: int = 5, filter: Optional[Dict] = None) -> List[Dict]:
        if self.should_fail:
            raise Exception("Vector search failed")

        # Simple mock: return first N documents
        results = []
        for id, doc in list(self.documents.items())[:top_k]:
            results.append({"id": id, "score": 0.9, **doc["metadata"]})
        return results

    async def delete(self, id: str) -> bool:
        if self.should_fail:
            return False
        if id in self.documents:
            del self.documents[id]
            return True
        return False


class MockCache:
    """Mock Redis/cache for testing."""

    def __init__(self):
        self.store: Dict[str, Any] = {}
        self.ttls: Dict[str, int] = {}

    async def get(self, key: str) -> Optional[Any]:
        return self.store.get(key)

    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        self.store[key] = value
        if ttl:
            self.ttls[key] = ttl
        return True

    async def delete(self, key: str) -> bool:
        if key in self.store:
            del self.store[key]
            return True
        return False

    async def exists(self, key: str) -> bool:
        return key in self.store

    async def clear(self):
        self.store.clear()
        self.ttls.clear()


class MockJobBoardAPI:
    """Mock job board API for testing scrapers."""

    def __init__(self):
        self.jobs: List[Dict] = []
        self.should_fail = False
        self.fail_with = Exception("Job board API failure")
        self.rate_limited = False

    def add_mock_jobs(self, jobs: List[Dict]):
        self.jobs.extend(jobs)

    async def search_jobs(self, query: Dict) -> List[Dict]:
        if self.should_fail:
            raise self.fail_with
        if self.rate_limited:
            raise Exception("Rate limited")

        # Filter mock jobs based on query
        results = self.jobs
        if "keywords" in query:
            keywords = query["keywords"].lower().split()
            results = [j for j in results if any(k in j.get("title", "").lower() for k in keywords)]
        if "location" in query:
            results = [j for j in results if query["location"].lower() in j.get("location", "").lower()]

        return results[:query.get("limit", 20)]


# Global mock instances (can be imported and configured per test)
mock_email_service = MockEmailService()
mock_browser = MockBrowserAutomation()
mock_vector_store = MockVectorStore()
mock_cache = MockCache()
mock_job_board_api = MockJobBoardAPI()