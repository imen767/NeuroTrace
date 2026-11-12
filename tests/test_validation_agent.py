
from neurotrace.agents.validation_agent import ValidationAgent
from neurotrace.agents.schemas import AgentResponse


def create_prediction(confidence):
    return {
        "success": True,
        "predicted_class": "glioma",
        "confidence": confidence,
        "class_scores": {
            "glioma": confidence,
            "meningioma": 10.0,
            "notumor": 5.0,
            "pituitary": 5.0
        },
        "model_id": "ResNet50-v1"
    }


def test_validation_accepted():

    agent = ValidationAgent()

    result = agent.execute(
        case_id="CASE_VAL_001",
        prediction=create_prediction(85.0),

        image_quality={
    "quality": {
        "quality_status": "INDICATEURS_NORMAUX",
        "quality_warnings": []
    }
},

        integrity={
            "success": True,
            "result": {
                "all_integrity_valid": True,
                "results": []
            }
        }
    )

    assert isinstance(result, AgentResponse)
    assert result.success is True
    assert result.agent_name == "validation_agent"

    assert result.result["status"] == "Accepté"
    assert result.result["is_valid"] is True


def test_validation_review_required():

    agent = ValidationAgent()

    result = agent.execute(
        "CASE_VAL_002",
        create_prediction(70.0)
    )

    assert isinstance(result, AgentResponse)
    assert result.success is True

    assert result.result["status"] == "Révision requise"
    assert result.result["is_valid"] is False


def test_validation_rejected():

    agent = ValidationAgent()

    result = agent.execute(
        "CASE_VAL_003",
        create_prediction(40.0)
    )

    assert isinstance(result, AgentResponse)
    assert result.success is True

    assert result.result["status"] == "Rejeté"
    assert result.result["is_valid"] is False


def test_validation_failed_prediction():

    agent = ValidationAgent()

    result = agent.execute(
        "CASE_VAL_004",
        {"success": False}
    )

    assert isinstance(result, AgentResponse)
    assert result.success is False

    assert result.error is not None
    assert result.error.code == "INVALID_PREDICTION"
    assert result.error.recoverable is False


def test_validation_attempt_metadata():

    agent = ValidationAgent()

    result = agent.execute(
        "CASE_VAL_005",
        create_prediction(85.0),
        attempt=2
    )

    assert result.success is True
    assert result.metadata["attempt"] == 2
