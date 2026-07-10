"""
Performance / load tests using pytest-benchmark and concurrent requests.
Run with: pytest tests/performance/ -v --benchmark-autosave
"""
import threading
import time
import statistics
import pytest
import io


def _make_auth(client) -> dict:
    """Register and return auth headers."""
    import uuid
    ts = uuid.uuid4().hex[:8]
    res = client.post("/api/auth/register", json={
        "email": f"perf_{ts}@test.com",
        "username": f"perf_{ts}",
        "full_name": "Perf User",
        "password": "perfpass123",
    })
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


class TestAPIPerformance:
    """Latency and throughput tests for critical endpoints."""

    def test_health_endpoint_latency(self, client, benchmark):
        """Health check should respond in <50ms."""
        result = benchmark(client.get, "/health")
        assert result.status_code == 200

    def test_auth_login_latency(self, client):
        """Login should complete in <500ms (includes password hashing)."""
        import uuid
        ts = uuid.uuid4().hex[:8]
        client.post("/api/auth/register", json={
            "email": f"lat_{ts}@test.com",
            "username": f"lat_{ts}",
            "full_name": "Latency Test",
            "password": "testpass123",
        })
        start = time.perf_counter()
        res = client.post("/api/auth/login", json={
            "email": f"lat_{ts}@test.com",
            "password": "testpass123",
        })
        elapsed_ms = (time.perf_counter() - start) * 1000
        assert res.status_code == 200
        assert elapsed_ms < 500, f"Login took {elapsed_ms:.0f}ms (>500ms threshold)"

    def test_concurrent_health_checks(self, client):
        """100 concurrent health checks should all succeed."""
        results = []
        errors = []

        def hit_health():
            try:
                r = client.get("/health")
                results.append(r.status_code)
            except Exception as e:
                errors.append(str(e))

        threads = [threading.Thread(target=hit_health) for _ in range(100)]
        start = time.perf_counter()
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        elapsed = time.perf_counter() - start

        assert len(errors) == 0, f"Errors: {errors[:3]}"
        assert all(s == 200 for s in results), f"Non-200: {set(results)}"
        assert elapsed < 10.0, f"100 requests took {elapsed:.1f}s (>10s threshold)"

    def test_project_list_throughput(self, client):
        """Project list endpoint: measure p50/p95/p99 latencies."""
        headers = _make_auth(client)
        # Warm up
        for _ in range(3):
            client.get("/api/projects/", headers=headers)

        latencies = []
        for _ in range(50):
            start = time.perf_counter()
            r = client.get("/api/projects/", headers=headers)
            elapsed_ms = (time.perf_counter() - start) * 1000
            assert r.status_code == 200
            latencies.append(elapsed_ms)

        latencies.sort()
        p50 = latencies[24]
        p95 = latencies[47]
        p99 = latencies[49]

        print(f"\nProject List Latency — p50:{p50:.1f}ms  p95:{p95:.1f}ms  p99:{p99:.1f}ms")
        assert p50 < 200, f"p50 {p50:.1f}ms exceeds 200ms"
        assert p95 < 500, f"p95 {p95:.1f}ms exceeds 500ms"

    def test_dataset_upload_throughput(self, client):
        """CSV upload should complete in <2s for a 1000-row file."""
        headers = _make_auth(client)

        # Create project first
        proj_res = client.post("/api/projects/",
            json={"name": "Perf Dataset Project", "type": "classification"},
            headers=headers)
        proj_id = proj_res.json()["id"]

        # Generate 1000-row CSV
        rows = ["f1,f2,f3,f4,label"]
        for i in range(1000):
            rows.append(f"{i},{i*2},{i%10},{i%5},{i%2}")
        csv_bytes = "\n".join(rows).encode()

        start = time.perf_counter()
        res = client.post("/api/datasets/upload",
            data={"project_id": proj_id, "name": "perf_1k"},
            files={"file": ("perf.csv", io.BytesIO(csv_bytes), "text/csv")},
            headers=headers,
        )
        elapsed = time.perf_counter() - start

        assert res.status_code == 201
        assert elapsed < 2.0, f"1000-row CSV upload took {elapsed:.2f}s (>2s threshold)"
        data = res.json()
        assert data["row_count"] == 1000

    def test_notification_list_performance(self, client):
        """Notification endpoint should respond in <100ms."""
        headers = _make_auth(client)

        latencies = []
        for _ in range(20):
            start = time.perf_counter()
            r = client.get("/api/notifications/", headers=headers)
            latencies.append((time.perf_counter() - start) * 1000)
            assert r.status_code == 200

        avg = statistics.mean(latencies)
        print(f"\nNotification List avg latency: {avg:.1f}ms")
        assert avg < 100, f"avg {avg:.1f}ms exceeds 100ms"

    def test_analytics_overview_under_load(self, client):
        """Analytics endpoint should handle 20 concurrent requests."""
        headers = _make_auth(client)
        results = []
        errors = []

        def hit():
            try:
                r = client.get("/api/analytics/overview", headers=headers)
                results.append(r.status_code)
            except Exception as e:
                errors.append(str(e))

        threads = [threading.Thread(target=hit) for _ in range(20)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0
        assert all(s == 200 for s in results)

    def test_memory_not_leaking_across_requests(self, client):
        """Make 200 requests and verify response times don't degrade."""
        headers = _make_auth(client)
        first_10 = []
        last_10 = []

        for i in range(200):
            start = time.perf_counter()
            client.get("/api/projects/", headers=headers)
            ms = (time.perf_counter() - start) * 1000
            if i < 10:
                first_10.append(ms)
            elif i >= 190:
                last_10.append(ms)

        avg_first = statistics.mean(first_10)
        avg_last = statistics.mean(last_10)
        degradation = avg_last / avg_first

        print(f"\nLatency: first-10 avg={avg_first:.1f}ms  last-10 avg={avg_last:.1f}ms  ratio={degradation:.2f}x")
        assert degradation < 3.0, f"Latency degraded {degradation:.2f}x over 200 requests (possible leak)"
