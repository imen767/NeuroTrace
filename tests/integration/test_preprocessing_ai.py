
from pathlib import Path
import math

from neurotrace.agents.preprocessing_agent import PreprocessingAgent
from neurotrace.agents.ai_agent import AIAgent


PROJECT_ROOT = Path(__file__).resolve().parents[2]

MRI_IMAGE = (
    PROJECT_ROOT
    / "datasets"
    / "Testing"
    / "glioma"
    / "Te-gl_1.jpg"
)

VALID_CLASSES = {
    "glioma",
    "meningioma",
    "notumor",
    "pituitary",
}


def find_processed_image(result, excluded_path):
    """Recherche le chemin de l'image prétraitée dans le résultat."""

    candidate_keys = {
        "output_path",
        "processed_path",
        "preprocessed_path",
        "image_path",
    }

    def search(data):
        if isinstance(data, dict):
            for key, value in data.items():
                if key in candidate_keys and isinstance(value, str):
                    path = Path(value)
                    if path.is_file() and path.resolve() != excluded_path:
                        return path

                found = search(value)
                if found:
                    return found

        elif isinstance(data, (list, tuple)):
            for value in data:
                found = search(value)
                if found:
                    return found

        return None

    return search(result)


def test_preprocessing_then_ai(tmp_path):
    # 1. Vérifier l'image originale
    assert MRI_IMAGE.is_file(), (
        f"Image IRM introuvable : {MRI_IMAGE}"
    )

    case_id = "CASE_INT_TEST_001"
    output_dir = tmp_path / case_id

    # 2. Exécuter le véritable agent de prétraitement
    preprocessing_agent = PreprocessingAgent()

    preprocessing_response = preprocessing_agent.execute(
        case_id=case_id,
        input_path=str(MRI_IMAGE.resolve()),
        output_dir=str(output_dir.resolve()),
    )

    assert preprocessing_response.success is True, (
        f"Échec du prétraitement : "
        f"{preprocessing_response.error}"
    )

    processed_image = find_processed_image(
        preprocessing_response.result,
        MRI_IMAGE.resolve(),
    )

    assert processed_image is not None, (
        "Le chemin de l'image prétraitée est introuvable."
    )

    assert processed_image.is_file()
    assert processed_image.stat().st_size > 0

    # 3. Exécuter le véritable agent IA
    ai_agent = AIAgent()

    try:
        ai_response = ai_agent.execute(
            case_id=case_id,
            image_path=str(processed_image.resolve()),
        )

        assert ai_response.success is True, (
            f"Échec de la prédiction : {ai_response.error}"
        )

        prediction = ai_response.result

        # 4. Vérifier la prédiction
        assert prediction["predicted_class"] in VALID_CLASSES

        confidence = prediction["confidence"]
        assert math.isfinite(confidence)
        assert 0 <= confidence <= 100

        scores = prediction["class_scores"]

        assert set(scores.keys()) == VALID_CLASSES
        assert all(
            math.isfinite(score) and 0 <= score <= 100
            for score in scores.values()
        )

        assert prediction["model_id"]

    finally:
        if hasattr(ai_agent, "close"):
            ai_agent.close()
