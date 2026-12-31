import requests
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import os
import unittest
from unittest.mock import patch

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from neurotrace.assistant import router
from neurotrace.security.identity import actor, identify
from neurotrace.storage import artifact_service as service
from neurotrace.storage.database import Base


class TraceabilityTests(unittest.TestCase):
    def test_fabric_receipt(self):
        from datetime import datetime
        from neurotrace.blockchain.fabric_client import FabricClient

        client = FabricClient()
        audit = {"actor": "user:alice", "action": "create"}
        artifact = dict(artifact_id="a", case_id="CASE_1", artifact_type="image",
                        sha256="a" * 64, timestamp=datetime(2026, 1, 1),
                        storage_reference="image.png", details={"audit": audit})
        with patch.object(client, "_request") as request, patch.dict(os.environ, {"FABRIC_GATEWAY_TOKEN": "x" * 32}):
            request.return_value = {"success": True}
            with self.assertRaises(RuntimeError):
                client.register_artifact(artifact)
            payload = request.call_args.kwargs["json"]
            self.assertEqual(payload["audit"], audit)
            self.assertTrue(payload["timestamp"].endswith("+00:00"))
            self.assertEqual(request.call_args.kwargs["headers"]["Authorization"], "Bearer " + "x" * 32)
            request.return_value = {**payload, "txId": "tx1"}
            self.assertEqual(client.register_artifact(artifact)["txId"], "tx1")

    def test_identity_and_guide(self):
        app = FastAPI(dependencies=[Depends(identify)])
        app.include_router(router)

        @app.get("/identity")
        def identity():
            return actor.get()

        with TestClient(app) as client, patch.dict(os.environ, {
            "NEUROTRACE_USERS": '{"alice":"abcdefghijklmnop"}', "NEUROTRACE_RAG": "1"
        }):
            self.assertEqual(client.get("/identity").status_code, 401)
            client.auth = ("alice", "abcdefghijklmnop")
            self.assertEqual(client.get("/identity").json(), "user:alice")
            with patch("requests.Session.post") as post:
                post.return_value.json.return_value = {"response": "256 bits"}
                question = {"question": "SHA de l’image ?"}
                result = client.post("/assistant", json=question).json()
                self.assertEqual(result["answer"], "256 bits")
                self.assertIn("security/hashing.py", result["sources"])
                post.side_effect = requests.Timeout()
                self.assertEqual(client.post("/assistant", json=question).json()["mode"], "extraits")

    def test_versions(self):
        engine = create_engine("sqlite://")
        Base.metadata.create_all(engine)
        store = service.ArtifactStorageService()
        token = actor.set("user:alice")
        self.addCleanup(actor.reset, token)
        with TemporaryDirectory() as directory, patch.object(service, "SessionLocal", sessionmaker(engine)), \
                patch.object(service.fabric_client, "register_artifact", side_effect=[{}, RuntimeError("offline")]) as submit:
            store.storage = service.LocalStorage(Path(directory))
            source = Path(directory) / "image.jpg"
            source.write_bytes(b"a" * 4097)
            args = ("CASE_1", str(source), "image_originale", "original")
            first = store.register_artifact(*args)
            source.write_bytes(b"b")
            second = store.register_artifact(*args)
            self.assertEqual(Path(first.storage_reference).read_bytes(), b"a" * 4097)
            self.assertEqual(first.sha256, hashlib.sha256(b"a" * 4097).hexdigest())
            self.assertEqual(submit.call_count, 2)
            self.assertEqual(first.details["audit"]["actor"], "user:alice")
            self.assertEqual(second.details["audit"]["previous_id"], first.artifact_id)
            self.assertEqual(second.details["blockchain"]["status"], "pending")
