"""SQL persistence and real signed-cookie authorization, using an isolated DB."""

import unittest
from datetime import datetime, timedelta, timezone
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from backend.tests.test_run_history import definition, run_snapshot


@unittest.skipUnless(find_spec("sqlalchemy"), "SQLAlchemy is required for history repository tests")
class RunHistoryAPITests(unittest.TestCase):
    def setUp(self):
        import jwt
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker

        # Configuration is constructed at import time. Supply test-only values
        # before importing the real API and database modules so neither a
        # deployment .env file nor PostgreSQL/MQTT credentials are required.
        with patch.dict("os.environ", {
            "POSTGRES_USER": "test",
            "POSTGRES_PASSWORD": "test",
            "POSTGRES_DB": "test",
            "DATABASE_URL": "sqlite:///:memory:",
            "ADMIN_USERNAME": "test",
            "ADMIN_PASSWORD": "test",
            "SECRET_KEY": "test-only-run-history-signing-key-not-for-production",
            "MQTT_HOST": "test.invalid",
            "MQTT_USERNAME": "test",
            "MQTT_PASSWORD": "test",
            "CORS_ALLOW_ORIGINS": "",
            "SESSION_COOKIE_NAME": "test_run_history",
            "SESSION_COOKIE_SECURE": "false",
        }):
            from backend.core import config
            from backend.api.v1 import auth_dependencies, run_history_api
            from backend.data.db.database import Base, get_db
            from backend.data.repositories.run_history_repo import RunHistoryRepository
            from backend.domain.access_codes import AccessCode
            from backend.domain.run_history import SimulationRunRecord, StakeholderAssessmentRecord

            self.settings = config.Settings(_env_file=None)

        # Other tests may already have imported the settings singleton. Use
        # the same isolated settings for signing, HTTP and WebSocket verification.
        for module in (config, auth_dependencies, run_history_api):
            settings_patch = patch.object(module, "settings", self.settings)
            settings_patch.start()
            self.addCleanup(settings_patch.stop)

        router = run_history_api.router
        self.jwt = jwt
        self.AccessCode = AccessCode
        self.repository = RunHistoryRepository
        self.tables = [AccessCode.__table__, SimulationRunRecord.__table__, StakeholderAssessmentRecord.__table__]
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.url = "sqlite:///" + str(Path(directory.name) / "history.sqlite")
        engine = create_engine(self.url)
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(bind=engine, tables=self.tables)
        self.sessions = sessionmaker(bind=engine)
        self.run = run_snapshot()
        self.other_run = run_snapshot("stopped")

        with self.sessions() as db:
            for index in (1, 2):
                db.add(AccessCode(id=index, name=f"Learner {index}", code_hash=f"hash-{index}",
                                  code_lookup_hash=f"lookup-{index}", is_revoked=False,
                                  expires_at=datetime.now(timezone.utc) + timedelta(days=1)))
            db.commit()
            repo = self.repository(db)
            repo.save_run("code_1", self.run)
            repo.save_run("code_2", self.other_run)

        app = FastAPI()
        app.include_router(router, prefix="/api/v1")

        def test_db():
            with self.sessions() as db:
                yield db

        app.dependency_overrides[get_db] = test_db
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.path = "/api/v1/simulation-runs"
        self.run_path = self.path + "/" + self.run.run_id

    def token(self, subject, **claims):
        return self.jwt.encode({
            "sub": subject,
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
            **claims,
        }, self.settings.SECRET_KEY, algorithm="HS256")

    def login(self, subject, **claims):
        self.client.cookies.set(self.settings.SESSION_COOKIE_NAME, self.token(subject, **claims))

    def test_authentication_and_owner_isolation_for_each_endpoint(self):
        self.assertEqual(self.client.get(self.path).status_code, 401)
        self.assertEqual(self.client.get(self.run_path).status_code, 401)
        self.assertEqual(self.client.post(self.run_path + "/assessments", json=definition()).status_code, 401)

        self.login("code_2")
        response = self.client.get(self.path)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.json()["runs"], [self.other_run.summary()])
        self.assertEqual(self.client.get(self.run_path).status_code, 404)
        self.assertEqual(self.client.post(self.run_path + "/assessments", json=definition()).status_code, 404)

        self.login("code_1")
        self.assertEqual(self.client.get(self.run_path).json()["indicatorSet"], self.run.indicators.to_dict())
        self.login("admin", role="admin")
        self.assertEqual(self.client.get(self.path).json()["runs"], [])
        self.assertEqual(self.client.get(self.run_path).status_code, 404)

    def test_invalid_forged_expired_and_revoked_sessions(self):
        self.client.cookies.set(self.settings.SESSION_COOKIE_NAME, "invalid")
        self.assertEqual(self.client.get(self.path).status_code, 401)
        forged = self.jwt.encode({"sub": "code_1", "exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
                                 "different-signing-key-for-negative-test-only", algorithm="HS256")
        self.client.cookies.set(self.settings.SESSION_COOKIE_NAME, forged)
        self.assertEqual(self.client.get(self.path).status_code, 401)
        self.login("code_1", exp=datetime.now(timezone.utc) - timedelta(minutes=1))
        self.assertEqual(self.client.get(self.path).status_code, 401)
        self.login("code_1")
        with self.sessions() as db:
            db.get(self.AccessCode, 1).is_revoked = True
            db.commit()
        self.assertEqual(self.client.get(self.path).status_code, 401)
        self.assertEqual(self.client.post(self.run_path + "/assessments", json=definition()).status_code, 401)

    def test_database_restart_and_reassessment_snapshots(self):
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        from sqlalchemy.exc import IntegrityError

        self.login("code_1")
        first = self.client.post(self.run_path + "/assessments", json=definition())
        self.assertEqual(first.status_code, 201, first.text)
        original = first.json()
        changed = definition("scale(km_total, 10, 0)")
        second = self.client.post(self.run_path + "/assessments", json=changed)
        self.assertEqual(second.status_code, 201, second.text)
        self.assertEqual(original["result"]["total"], 75)
        self.assertEqual(second.json()["result"]["total"], 50)

        # A newly created engine and session read the same persistent file.
        engine = create_engine(self.url)
        self.addCleanup(engine.dispose)
        self.sessions = sessionmaker(bind=engine)
        result = self.client.get(self.run_path).json()
        self.assertEqual(result["indicatorSet"], self.run.indicators.to_dict())
        self.assertEqual(result["assessments"], [second.json(), original])
        with self.sessions() as db:
            repo = self.repository(db)
            repo.save_run("code_1", self.run)
            self.assertEqual(len(repo.list_runs("code_1")), 1)
            with self.assertRaises(IntegrityError):
                repo.save_run("code_2", self.run)
            self.assertEqual(len(repo.list_runs("code_2")), 1)

    def test_reject_invalid_assessments_and_cross_origin_posts(self):
        self.login("code_1")
        for role in (definition("km_residential"), definition("10 / 0"),
                     {**definition(), "owner": "code_2"}):
            with self.subTest(role=role):
                response = self.client.post(self.run_path + "/assessments", json=role)
                self.assertEqual(response.status_code, 422, response.text)
        response = self.client.post(self.run_path + "/assessments", json=definition(),
                                    headers={"Origin": "https://untrusted.invalid"})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.client.get(self.run_path).json()["assessments"], [])

    def test_websocket_owner_is_verified_and_origin_scoped(self):
        from backend.services.run_history_access import websocket_owner

        socket = SimpleNamespace(
            cookies={self.settings.SESSION_COOKIE_NAME: self.token("code_1")},
            headers={"origin": "http://testserver"},
            url=SimpleNamespace(netloc="testserver"),
        )
        with patch("backend.data.db.database.SessionLocal", self.sessions):
            self.assertEqual(websocket_owner(socket), "code_1")
            socket.headers["origin"] = "https://untrusted.invalid"
            self.assertIsNone(websocket_owner(socket))
            socket.headers["origin"] = "http://testserver"
            socket.cookies[self.settings.SESSION_COOKIE_NAME] = "invalid"
            self.assertIsNone(websocket_owner(socket))
