"""Worker lifecycle and read-only observability regression coverage."""
from app.services.learning.worker import BackgroundWorker


def test_worker_stop_interrupts_wait():
    class WaitingWorker(BackgroundWorker):
        def run(self):
            self.stopping.wait(30)
    worker = WaitingWorker()
    worker.start()
    worker.stop()
    worker.join(timeout=1)
    assert not worker.is_alive()


def test_agent_status_disabled_without_background_loops(client):
    response = client.get("/api/system/agents")
    assert response.status_code == 200
    data = response.json()
    assert data["scope"] == "this API process"
    assert {row["id"] for row in data["workers"]} == {"monitor", "evolver", "scheduler"}
    assert all(row["state"] == "disabled" for row in data["workers"])
    assert data["request_agents"][0]["state"] == "on_demand"


def test_health_get_never_triggers_repairs(client, monkeypatch):
    from app.services.learning import self_heal
    from app.db.database import session_scope
    from app.db.models import HealthEvent
    def forbidden():
        raise AssertionError("GET must not run repairs")
    monkeypatch.setattr(self_heal, "check_and_repair", forbidden)
    monkeypatch.setattr(self_heal, "_last_report", None)
    with session_scope() as db:
        before = db.query(HealthEvent).count()
    response = client.get("/api/system/health")
    assert response.status_code == 200
    assert response.json()["healthy"] is None
    assert response.json()["last_checked"] is None
    assert response.json()["repaired_now"] == []
    with session_scope() as db:
        assert db.query(HealthEvent).count() == before


def test_health_snapshot_is_detached(monkeypatch):
    from app.services.learning import self_heal
    monkeypatch.setattr(self_heal, "_last_report", {"checks": {"database": "ok"}, "ts": 123})
    snapshot = self_heal.health_snapshot()
    snapshot["checks"]["database"] = "changed"
    assert self_heal.health_snapshot()["checks"]["database"] == "ok"
