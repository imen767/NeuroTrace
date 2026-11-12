
from types import SimpleNamespace

from neurotrace.agents.blockchain_agent import BlockchainAgent


def test_blockchain_agent_register_success(monkeypatch):

    agent = BlockchainAgent()

    fake_artifact = SimpleNamespace(
        case_id="CASE_BC_001",
        artifact_id="ARTIFACT_001",
        artifact_type="image_originale",
        sha256="a" * 64,
        parent_artifact_id=None,
        storage_reference="data/storage/test.jpg",
        details={
            "blockchain": {
                "status": "registered",
                "message": "Artefact enregistré sur Fabric."
            }
        }
    )

    def fake_register(**kwargs):
        return fake_artifact

    monkeypatch.setattr(
        agent.artifact_service,
        "register_artifact",
        fake_register
    )

    result = agent.register_artifact(
        case_id="CASE_BC_001",
        source_path="test.jpg",
        artifact_type="image_originale",
        category="original"
    )

    assert result.success is True
    assert result.agent_name == "blockchain_agent"
    assert result.result["artifact_id"] == "ARTIFACT_001"
    assert result.result["blockchain_status"] == "registered"
    assert result.result["sha256"] == "a" * 64
    assert result.error is None


def test_blockchain_agent_register_pending(monkeypatch):

    agent = BlockchainAgent()

    fake_artifact = SimpleNamespace(
        case_id="CASE_BC_002",
        artifact_id="ARTIFACT_002",
        artifact_type="image_originale",
        sha256="b" * 64,
        parent_artifact_id=None,
        storage_reference="data/storage/test.jpg",
        details={
            "blockchain": {
                "status": "pending",
                "message": "Fabric temporairement indisponible."
            }
        }
    )

    monkeypatch.setattr(
        agent.artifact_service,
        "register_artifact",
        lambda **kwargs: fake_artifact
    )

    result = agent.register_artifact(
        case_id="CASE_BC_002",
        source_path="test.jpg",
        artifact_type="image_originale",
        category="original"
    )

    assert result.success is True
    assert result.result["artifact_id"] == "ARTIFACT_002"
    assert result.result["blockchain_status"] == "pending"


def test_blockchain_agent_verify_success(monkeypatch):

    agent = BlockchainAgent()

    fake_local_result = {
        "artifact_id": "ARTIFACT_003",
        "artifact_type": "image_originale",
        "expected_hash": "a" * 64,
        "actual_hash": "a" * 64,
        "is_valid": True,
        "error": None
    }

    def fake_local_verify(artifact_id):
        return fake_local_result

    def fake_fabric_verify(artifact_id, sha256):
        return {
            "artifactId": artifact_id,
            "expectedHash": "a" * 64,
            "providedHash": sha256,
            "integrityValid": True
        }

    monkeypatch.setattr(
        agent.integrity_service,
        "verify_artifact",
        fake_local_verify
    )

    monkeypatch.setattr(
        "neurotrace.agents.blockchain_agent.fabric_client.verify_hash",
        fake_fabric_verify
    )

    result = agent.verify_artifact("ARTIFACT_003")

    assert result.success is True
    assert result.result["integrity_valid"] is True
    assert result.result["status"] == "INTEGRITE_VERIFIEE"
    assert result.error is None


def test_blockchain_agent_detects_modification(monkeypatch):

    agent = BlockchainAgent()

    fake_local_result = {
        "artifact_id": "ARTIFACT_004",
        "artifact_type": "image_originale",
        "expected_hash": "a" * 64,
        "actual_hash": "b" * 64,
        "is_valid": False,
        "error": None
    }

    def fake_local_verify(artifact_id):
        return fake_local_result

    def fake_fabric_verify(artifact_id, sha256):
        return {
            "artifactId": artifact_id,
            "expectedHash": "a" * 64,
            "providedHash": sha256,
            "integrityValid": False
        }

    monkeypatch.setattr(
        agent.integrity_service,
        "verify_artifact",
        fake_local_verify
    )

    monkeypatch.setattr(
        "neurotrace.agents.blockchain_agent.fabric_client.verify_hash",
        fake_fabric_verify
    )

    result = agent.verify_artifact("ARTIFACT_004")

    assert result.success is True
    assert result.result["integrity_valid"] is False
    assert result.result["status"] == "MODIFICATION_DETECTEE"
    assert result.error is None


def test_blockchain_agent_registration_failure(monkeypatch):

    agent = BlockchainAgent()

    def fake_register(**kwargs):
        raise ValueError("Erreur de stockage")

    monkeypatch.setattr(
        agent.artifact_service,
        "register_artifact",
        fake_register
    )

    result = agent.register_artifact(
        case_id="CASE_BC_005",
        source_path="test.jpg",
        artifact_type="image_originale",
        category="original"
    )

    assert result.success is False
    assert result.error is not None
    assert result.error.code == "ARTIFACT_REGISTRATION_ERROR"


def test_blockchain_agent_verify_case(monkeypatch):

    agent = BlockchainAgent()

    fake_local_results = [
        {"artifact_id": "ARTIFACT_006"},
        {"artifact_id": "ARTIFACT_007"}
    ]

    monkeypatch.setattr(
        agent.integrity_service,
        "verify_case",
        lambda case_id: fake_local_results
    )

    def fake_verify_artifact(artifact_id, attempt=1):
        from neurotrace.agents.schemas import AgentResponse

        return AgentResponse(
            agent_name="blockchain_agent",
            success=True,
            result={
                "artifact_id": artifact_id,
                "integrity_valid": True,
                "status": "INTEGRITE_VERIFIEE"
            },
            metadata={"attempt": attempt}
        )

    monkeypatch.setattr(
        agent,
        "verify_artifact",
        fake_verify_artifact
    )

    result = agent.verify_case("CASE_BC_006")

    assert result.success is True
    assert result.result["case_id"] == "CASE_BC_006"
    assert result.result["total_artifacts"] == 2
    assert result.result["all_integrity_valid"] is True
    assert len(result.result["results"]) == 2
