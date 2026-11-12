from pathlib import Path

from neurotrace.agents.orchestrator import OrchestratorAgent


class FakePreprocessingAgent:
    def execute(self, case_id, input_path, output_dir, **kwargs):
        processed_path = Path(output_dir) / "processed.png"
        processed_path.parent.mkdir(parents=True, exist_ok=True)
        processed_path.write_bytes(b"fake processed MRI")

        return {
            "success": True,
            "result": {
                "output_path": str(processed_path),
                "quality": {
                    "quality_status": "INDICATEURS_NORMAUX",
                    "quality_warnings": [],
                    "image_valid": True,
                    "is_usable": True,
                },
            },
        }


class FakeAIAgent:
    def __init__(self, should_fail=False):
        self.should_fail = should_fail

    def execute(self, case_id, image_path, **kwargs):
        if self.should_fail:
            return {
                "success": False,
                "result": {},
                "error": {"message": "Erreur IA simulée."},
            }

        return {
            "success": True,
            "result": {
                "predicted_class": "glioma",
                "confidence": 92.5,
                "class_scores": {
                    "glioma": 92.5,
                    "meningioma": 2.5,
                    "notumor": 2.5,
                    "pituitary": 2.5,
                },
                "model_id": "modele-test-v1",
            },
        }


class FakeValidationAgent:
    def __init__(self, status="Accepté"):
        self.status = status
        self.received_integrity = None
        self.received_quality = None

    def execute(
        self,
        case_id,
        prediction,
        image_quality=None,
        integrity=None,
        **kwargs,
    ):
        self.received_integrity = integrity
        self.received_quality = image_quality

        return {
            "success": True,
            "result": {
                "case_id": case_id,
                "status": self.status,
                "is_valid": self.status == "Accepté",
                "confidence": prediction["confidence"],
                "reasons": [],
                "checks": {},
            },
        }


class FakeExplainabilityAgent:
    def __init__(self):
        self.called = False
        self.closed = False

    def execute(
        self,
        case_id,
        image_path,
        output_dir,
        target_class=None,
        **kwargs,
    ):
        self.called = True
        folder = Path(output_dir)
        folder.mkdir(parents=True, exist_ok=True)

        heatmap = folder / "heatmap.png"
        overlay = folder / "overlay.png"
        metadata = folder / "metadata.json"

        heatmap.write_bytes(b"fake heatmap")
        overlay.write_bytes(b"fake overlay")
        metadata.write_text('{"method": "Grad-CAM"}', encoding="utf-8")

        return {
            "success": True,
            "result": {
                "heatmap_path": str(heatmap),
                "overlay_path": str(overlay),
                "metadata_path": str(metadata),
            },
        }

    def close(self):
        self.closed = True


class FakeBlockchainAgent:
    def __init__(self):
        self.registered = []
        self.verify_calls = 0

    def register_artifact(
        self,
        case_id,
        source_path,
        artifact_type,
        category,
        parent_artifact_id=None,
        model_version=None,
    ):
        artifact_id = f"fake-artifact-{len(self.registered) + 1}"
        artifact = {
            "artifact_id": artifact_id,
            "case_id": case_id,
            "artifact_type": artifact_type,
            "parent_artifact_id": parent_artifact_id,
            "blockchain_status": "registered",
        }
        self.registered.append(artifact)

        return {"success": True, "result": artifact}

    def verify_case(self, case_id):
        self.verify_calls += 1
        return {
            "success": True,
            "result": {
                "case_id": case_id,
                "total_artifacts": len(self.registered),
                "all_integrity_valid": True,
                "results": [],
            },
        }


def build_orchestrator(validation_status="Accepté", ai_should_fail=False):
    validation_agent = FakeValidationAgent(status=validation_status)
    explainability_agent = FakeExplainabilityAgent()
    blockchain_agent = FakeBlockchainAgent()

    orchestrator = OrchestratorAgent(
        preprocessing_agent=FakePreprocessingAgent(),
        ai_agent=FakeAIAgent(should_fail=ai_should_fail),
        validation_agent=validation_agent,
        explainability_agent=explainability_agent,
        blockchain_agent=blockchain_agent,
    )

    return (
        orchestrator,
        validation_agent,
        explainability_agent,
        blockchain_agent,
    )


def create_input_image(tmp_path):
    image_path = tmp_path / "mri_test.png"
    image_path.write_bytes(b"fake original MRI")
    return image_path


def test_orchestrator_successful_workflow_runs_all_agents(tmp_path):
    image_path = create_input_image(tmp_path)
    output_dir = tmp_path / "outputs"

    (
        orchestrator,
        validation_agent,
        explainability_agent,
        blockchain_agent,
    ) = build_orchestrator(validation_status="Accepté")

    result = orchestrator.execute(
        case_id="CASE_TEST_SUCCESS",
        input_path=str(image_path),
        output_dir=str(output_dir),
    )

    assert result["status"] == "termine"
    assert result["current_step"] == "termine"
    assert result["error"] is None

    assert "preprocessing" in result["results"]
    assert "prediction" in result["results"]
    assert "validation" in result["results"]
    assert "explanation" in result["results"]

    assert validation_agent.received_quality is not None
    assert validation_agent.received_integrity is not None

    assert explainability_agent.called is True
    assert explainability_agent.closed is False

    # Original + prétraitée + prédiction + validation + 3 artefacts Grad-CAM.
    assert len(blockchain_agent.registered) == 7
    assert blockchain_agent.verify_calls == 2


def test_orchestrator_skips_gradcam_when_prediction_is_rejected(tmp_path):
    image_path = create_input_image(tmp_path)
    output_dir = tmp_path / "outputs"

    (
        orchestrator,
        _,
        explainability_agent,
        blockchain_agent,
    ) = build_orchestrator(validation_status="Rejeté")

    result = orchestrator.execute(
        case_id="CASE_TEST_REJECTED",
        input_path=str(image_path),
        output_dir=str(output_dir),
    )

    assert result["status"] == "termine"
    assert result["results"]["validation"]["result"]["status"] == "Rejeté"

    assert explainability_agent.called is False
    assert "explanation" not in result["results"]

    # Original + prétraitée + prédiction + validation uniquement.
    assert len(blockchain_agent.registered) == 4
    assert blockchain_agent.verify_calls == 2


def test_orchestrator_stops_when_ai_agent_fails(tmp_path):
    image_path = create_input_image(tmp_path)
    output_dir = tmp_path / "outputs"

    (
        orchestrator,
        _,
        explainability_agent,
        blockchain_agent,
    ) = build_orchestrator(ai_should_fail=True)

    result = orchestrator.execute(
        case_id="CASE_TEST_AI_ERROR",
        input_path=str(image_path),
        output_dir=str(output_dir),
    )

    assert result["status"] == "echoue"
    assert result["current_step"] == "ai_agent"
    assert "Erreur IA simulée" in result["error"]

    assert explainability_agent.called is False
    # Les deux premiers artefacts sont enregistrés avant l'analyse IA.
    assert len(blockchain_agent.registered) == 2
    assert blockchain_agent.verify_calls == 0


def test_orchestrator_fails_when_input_image_does_not_exist(tmp_path):
    (
        orchestrator,
        _,
        explainability_agent,
        blockchain_agent,
    ) = build_orchestrator()

    result = orchestrator.execute(
        case_id="CASE_TEST_MISSING_IMAGE",
        input_path=str(tmp_path / "missing.png"),
        output_dir=str(tmp_path / "outputs"),
    )

    assert result["status"] == "echoue"
    assert result["current_step"] == "initialisation"
    assert "Image introuvable" in result["error"]

    assert explainability_agent.called is False
    assert blockchain_agent.registered == []
