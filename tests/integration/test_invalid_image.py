
from pathlib import Path
from uuid import uuid4

from neurotrace.agents.orchestrator import OrchestratorAgent


PROJECT_ROOT = Path(__file__).resolve().parents[2]
INVALID_IMAGE = (
    PROJECT_ROOT
    / "tests"
    / "integration"
    / "image_invalide.jpg"
)


def test_workflow_with_invalid_image():
    assert INVALID_IMAGE.is_file()

    case_id = f"CASE_INVALID_{uuid4().hex[:8].upper()}"
    output_dir = (
        PROJECT_ROOT
        / "tests"
        / "integration"
        / "outputs"
        / case_id
    )
    output_dir.mkdir(parents=True, exist_ok=True)

    orchestrator = OrchestratorAgent()

    result = orchestrator.execute(
        case_id=case_id,
        input_path=str(INVALID_IMAGE.resolve()),
        output_dir=str(output_dir.resolve()),
    )

    print("\n===== TEST IMAGE INVALIDE =====")
    print("Status :", result.get("status"))
    print("Current step :", result.get("current_step"))
    print("Error :", result.get("error"))

    assert result.get("status") == "echoue"
