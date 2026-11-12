
from pathlib import Path
from PIL import Image

from neurotrace.agents.preprocessing_agent import PreprocessingAgent
from neurotrace.agents.schemas import AgentResponse


def test_preprocessing_agent_success(tmp_path):

    # Créer une image de test
    input_image = tmp_path / "test_mri.jpg"
    Image.new("RGB", (512, 512), color="white").save(input_image)

    output_dir = tmp_path / "output"

    agent = PreprocessingAgent()

    result = agent.execute(
        case_id="CASE_TEST_001",
        input_path=str(input_image),
        output_dir=str(output_dir)
    )

    assert isinstance(result, AgentResponse)
    assert result.success is True
    assert result.agent_name == "preprocessing_agent"
    assert Path(result.result["output_path"]).exists()
    assert Path(result.result["metadata_path"]).exists()
    assert result.error is None


def test_preprocessing_agent_invalid_image(tmp_path):

    agent = PreprocessingAgent()

    result = agent.execute(
        case_id="CASE_TEST_002",
        input_path=str(tmp_path / "inexistant.jpg"),
        output_dir=str(tmp_path / "output")
    )

    assert isinstance(result, AgentResponse)
    assert result.success is False
    assert result.error is not None
    assert result.error.code == "IMAGE_NOT_FOUND"
    assert result.error.recoverable is False


def test_preprocessing_agent_attempt_metadata(tmp_path):

    input_image = tmp_path / "test_mri.jpg"
    Image.new("RGB", (512, 512), color="white").save(input_image)

    agent = PreprocessingAgent()

    result = agent.execute(
        case_id="CASE_TEST_003",
        input_path=str(input_image),
        output_dir=str(tmp_path / "output"),
        attempt=2
    )

    assert result.metadata["attempt"] == 2
