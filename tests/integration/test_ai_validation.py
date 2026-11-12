
from pathlib import Path

from neurotrace.agents.ai_agent import AIAgent
from neurotrace.agents.validation_agent import ValidationAgent


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

MRI_IMAGE = (
    PROJECT_ROOT
    / "datasets_preprocessed"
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

VALID_STATUSES = {
    "Accepté",
    "Révision requise",
    "Rejeté",
}


# --------------------------------------------------
# TEST D'INTEGRATION : IA -> VALIDATION
# --------------------------------------------------

def test_ai_prediction_then_validation():

    # 1. Vérifier que l'image prétraitée existe
    assert MRI_IMAGE.is_file(), (
        f"Image prétraitée introuvable : {MRI_IMAGE}"
    )

    case_id = "CASE_INT_VALIDATION_001"

    # 2. Exécuter le véritable agent IA
    ai_agent = AIAgent()

    try:
        ai_response = ai_agent.execute(
            case_id=case_id,
            image_path=str(MRI_IMAGE.resolve()),
        )

        assert ai_response.success is True, (
            f"Échec IA : {ai_response.error}"
        )

        prediction = ai_response.result

        # Vérifier les données de prédiction
        assert prediction["predicted_class"] in VALID_CLASSES
        assert 0 <= prediction["confidence"] <= 100
        assert prediction["class_scores"]
        assert prediction["model_id"]

        print("\n========== PREDICTION IA ==========")
        print(prediction)

        # 3. Transmettre AgentResponse directement
        # à l'agent de validation
        validation_agent = ValidationAgent()

        validation_response = validation_agent.execute(
            case_id=case_id,
            prediction=ai_response,
        )

        # 4. Vérifier la réponse de validation
        assert validation_response.success is True, (
            f"Échec validation : {validation_response.error}"
        )

        validation = validation_response.result

        assert validation["case_id"] == case_id
        assert validation["status"] in VALID_STATUSES
        assert isinstance(validation["is_valid"], bool)
        assert validation["checks"]

        print("\n========== RESULTAT VALIDATION ==========")
        print(validation)

        print("\nTEST D'INTEGRATION IA -> VALIDATION REUSSI")

    finally:
        if hasattr(ai_agent, "close"):
            ai_agent.close()
