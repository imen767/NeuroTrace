
from pathlib import Path
from uuid import uuid4

from neurotrace.agents.orchestrator import OrchestratorAgent


# Chemin racine du projet
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Image IRM réelle du dataset
MRI_IMAGE = (
    PROJECT_ROOT
    / "datasets"
    / "Testing"
    / "glioma"
    / "Te-gl_1.jpg"
)

VALID_STATUSES = {
    "Accepté",
    "Révision requise",
    "Rejeté",
}


def test_full_workflow_with_real_agents():
    """
    Test d'intégration complet :
    Prétraitement -> IA -> Validation -> Grad-CAM
    -> PostgreSQL -> Hyperledger Fabric -> Vérification.
    """

    # 1. Vérifier la présence de l'image
    assert MRI_IMAGE.is_file(), (
        f"Image IRM introuvable : {MRI_IMAGE}"
    )

    # Identifiant unique pour éviter les conflits en base
    case_id = f"CASE_FULL_{uuid4().hex[:8].upper()}"

    # Répertoire temporaire pour les résultats
    output_dir = PROJECT_ROOT / "tests" / "integration" / "outputs" / case_id
    output_dir.mkdir(parents=True, exist_ok=True)

    # 2. Initialiser le véritable orchestrateur
    orchestrator = OrchestratorAgent()

    # 3. Exécuter le workflow complet
    result = orchestrator.execute(
        case_id=case_id,
        input_path=str(MRI_IMAGE.resolve()),
        output_dir=str(output_dir.resolve()),
    )
    print("\n========== DEBUG WORKFLOW ==========")
    print("STATUS :", result.get("status"))
    print("CURRENT STEP :", result.get("current_step"))
    print("ERROR :", result.get("error"))

    print("\nRESULTS :")
    for step, response in result.get("results", {}).items():
        print(f"\n--- {step} ---")
        print(response)

    print("\nEXECUTION LOG :")
    for log in result.get("execution_log", []):
        print(log)

    print("====================================\n")

    # 4. Vérifier le statut général
    assert result["status"] == "termine", (
        f"Le workflow a échoué : {result.get('error')}"
    )

    assert result["current_step"] == "termine"
    assert result["error"] is None

    # 5. Vérifier les résultats des agents
    results = result["results"]

    assert "preprocessing" in results
    assert "prediction" in results
    assert "validation" in results

    # 6. Vérifier le prétraitement
    preprocessing = results["preprocessing"]["result"]

    processed_path = Path(preprocessing["output_path"])

    assert processed_path.is_file(), (
        "L'image prétraitée n'a pas été générée."
    )

    # 7. Vérifier la prédiction IA
    prediction = results["prediction"]["result"]

    assert prediction["predicted_class"] in {
        "glioma",
        "meningioma",
        "notumor",
        "pituitary",
    }

    assert 0 <= prediction["confidence"] <= 100
    assert prediction["class_scores"]
    assert prediction["model_id"]

    # 8. Vérifier la validation
    validation = results["validation"]["result"]

    assert validation["case_id"] == case_id
    assert validation["status"] in VALID_STATUSES
    assert isinstance(validation["is_valid"], bool)

    # 9. Vérifier Grad-CAM si la validation le permet
    if validation["status"] in {"Accepté", "Révision requise"}:
        assert "explanation" in results

        explanation = results["explanation"]["result"]

        for key in (
            "heatmap_path",
            "overlay_path",
            "metadata_path",
        ):
            file_path = Path(explanation[key])

            assert file_path.is_file(), (
                f"Fichier Grad-CAM introuvable : {file_path}"
            )

            assert file_path.stat().st_size > 0

    else:
        assert "explanation" not in results

    # 10. Vérifier les étapes de traçabilité
    assert "integrity_before_validation" in results
    assert "final_integrity_verification" in results

    final_integrity = results["final_integrity_verification"]["result"]

    assert final_integrity["all_integrity_valid"] is True
    assert final_integrity["total_artifacts"] == 7

    # 11. Vérifier la présence du journal d'exécution
    assert isinstance(result["execution_log"], list)
    assert len(result["execution_log"]) > 0

    print("\n========== NEUROTRACE FULL WORKFLOW ==========")
    print(f"Case ID          : {case_id}")
    print(f"Predicted class  : {prediction['predicted_class']}")
    print(f"Confidence       : {prediction['confidence']:.2f}%")
    print(f"Validation       : {validation['status']}")
    print("Preprocessing    : OK")
    print("AI prediction    : OK")
    print("Validation       : OK")
    print("Grad-CAM         : OK (si applicable)")
    print("Blockchain       : OK")
    print("Integrity        : VERIFIED")
    print("Workflow         : COMPLETED")
    print("==============================================\n")
