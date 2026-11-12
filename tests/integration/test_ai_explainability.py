
from pathlib import Path

from neurotrace.agents.ai_agent import AIAgent
from neurotrace.agents.explainability_agent import ExplainabilityAgent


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


# --------------------------------------------------
# TEST D'INTEGRATION : IA -> GRAD-CAM
# --------------------------------------------------

def test_ai_prediction_then_explainability(tmp_path):

    # 1. Vérifier que l'image existe
    assert MRI_IMAGE.is_file(), (
        f"Image prétraitée introuvable : {MRI_IMAGE}"
    )

    case_id = "CASE_INT_EXPLAINABILITY_001"

    output_dir = tmp_path / "explainability"
    output_dir.mkdir(parents=True, exist_ok=True)

    ai_agent = AIAgent()
    explainability_agent = ExplainabilityAgent()

    try:
        # 2. Exécuter l'agent IA
        ai_response = ai_agent.execute(
            case_id=case_id,
            image_path=str(MRI_IMAGE.resolve()),
        )

        assert ai_response.success is True, (
            f"Échec IA : {ai_response.error}"
        )

        prediction = ai_response.result
        predicted_class = prediction["predicted_class"]

        print("\n========== PREDICTION IA ==========")
        print(prediction)

        # 3. Transmettre la classe prédite à Grad-CAM
        explainability_response = explainability_agent.execute(
            case_id=case_id,
            image_path=str(MRI_IMAGE.resolve()),
            output_dir=str(output_dir.resolve()),
            target_class=predicted_class,
        )

        # 4. Vérifier la réponse de l'agent Grad-CAM
        assert explainability_response.success is True, (
            f"Échec Grad-CAM : {explainability_response.error}"
        )

        explanation = explainability_response.result

        print("\n========== RESULTAT GRAD-CAM ==========")
        print(explanation)

        # 5. Vérifier que les visualisations ont été générées
        generated_files = [
            path for path in output_dir.rglob("*")
            if path.is_file()
        ]

        assert generated_files, (
            "Aucun fichier Grad-CAM n'a été généré."
        )

        for file in generated_files:
            assert file.stat().st_size > 0

        print("\n========== FICHIERS GENERES ==========")

        for file in generated_files:
            print(file)

        print("\nTEST D'INTEGRATION IA -> GRAD-CAM REUSSI")

    finally:
        if hasattr(explainability_agent, "close"):
            explainability_agent.close()

        if hasattr(ai_agent, "close"):
            ai_agent.close()
