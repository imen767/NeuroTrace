
from pathlib import Path
from PIL import Image

from neurotrace.agents.ai_agent import AIAgent
from neurotrace.agents.schemas import AgentResponse


def test_ai_agent_success(tmp_path):

    # Créer une image de test
    input_image = tmp_path / "test_mri.png"
    Image.new("RGB", (224, 224), color="white").save(input_image)

    agent = AIAgent()

    result = agent.execute(
        case_id="CASE_AI_001",
        image_path=str(input_image)
    )

    assert isinstance(result, AgentResponse)
    assert result.success is True
    assert result.agent_name == "ai_agent"

    assert result.result["case_id"] == "CASE_AI_001"

    assert result.result["predicted_class"] in [
        "glioma",
        "meningioma",
        "notumor",
        "pituitary"
    ]

    assert 0 <= result.result["confidence"] <= 100
    assert len(result.result["class_scores"]) == 4
    assert result.result["model_id"] is not None

    assert result.error is None
    assert result.metadata["attempt"] == 1


def test_ai_agent_invalid_image():

    agent = AIAgent()

    result = agent.execute(
        case_id="CASE_AI_002",
        image_path="image_inexistante.png"
    )

    assert isinstance(result, AgentResponse)
    assert result.success is False
    assert result.agent_name == "ai_agent"

    assert result.error is not None
    assert result.error.code == "IMAGE_NOT_FOUND"
    assert result.error.recoverable is False
