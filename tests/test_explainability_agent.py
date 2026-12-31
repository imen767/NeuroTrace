
from pathlib import Path
from PIL import Image

from neurotrace.agents.explainability_agent import ExplainabilityAgent
from neurotrace.agents.schemas import AgentResponse


def test_explainability_agent_success(tmp_path):

    input_image = tmp_path / "test_mri.png"
    Image.new("RGB", (224, 224), color="white").save(input_image)

    output_dir = tmp_path / "explanations"

    agent = ExplainabilityAgent()

    try:
        result = agent.execute(
            case_id="CASE_EXP_001",
            image_path=str(input_image),
            output_dir=str(output_dir)
        )

        assert isinstance(result, AgentResponse)
        assert result.success is True
        assert result.agent_name == "explainability_agent"

        assert Path(result.result["heatmap_path"]).exists()
        assert Path(result.result["overlay_path"]).exists()
        assert Path(result.result["metadata_path"]).exists()

        assert result.result["predicted_class"] in [
            "glioma",
            "meningioma",
            "notumor",
            "pituitary"
        ]

        assert result.error is None
        assert result.metadata["attempt"] == 1

    finally:
        agent.close()


def test_explainability_agent_invalid_image():

    agent = ExplainabilityAgent()

    try:
        result = agent.execute(
            case_id="CASE_EXP_002",
            image_path="image_inexistante.png",
            output_dir="temp_explanations"
        )

        assert isinstance(result, AgentResponse)
        assert result.success is False
        assert result.agent_name == "explainability_agent"

        assert result.error is not None
        assert result.error.code == "IMAGE_NOT_FOUND"
        assert result.error.recoverable is False

    finally:
        agent.close()


def test_explainability_agent_attempt_metadata(tmp_path):

    input_image = tmp_path / "test_mri.png"
    Image.new("RGB", (224, 224), color="white").save(input_image)

    agent = ExplainabilityAgent()

    try:
        result = agent.execute(
            case_id="CASE_EXP_003",
            image_path=str(input_image),
            output_dir=str(tmp_path / "explanations"),
            attempt=2
        )

        assert result.success is True
        assert result.metadata["attempt"] == 2

    finally:
        agent.close()
