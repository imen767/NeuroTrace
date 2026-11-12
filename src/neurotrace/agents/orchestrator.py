
import json
from pathlib import Path
from typing import Any

from neurotrace.pipeline.workflow import WorkflowState

from neurotrace.agents.preprocessing_agent import PreprocessingAgent
from neurotrace.agents.ai_agent import AIAgent
from neurotrace.agents.validation_agent import ValidationAgent
from neurotrace.agents.explainability_agent import ExplainabilityAgent
from neurotrace.agents.blockchain_agent import BlockchainAgent


class OrchestratorAgent:
    """Coordonne les agents du système NeuroTrace."""

    def __init__(
        self,
        preprocessing_agent=None,
        ai_agent=None,
        validation_agent=None,
        explainability_agent=None,
        blockchain_agent=None
    ):
        # Injection des agents pour faciliter les tests
        self.preprocessing_agent = (
            preprocessing_agent or PreprocessingAgent()
        )
        self.ai_agent = ai_agent or AIAgent()
        self.validation_agent = validation_agent or ValidationAgent()
        self.explainability_agent = explainability_agent
        self.blockchain_agent = blockchain_agent or BlockchainAgent()

    def _register(
        self,
        state: WorkflowState,
        source_path: str,
        artifact_type: str,
        category: str,
        parent_artifact_id=None,
        model_version="N/A"
    ) -> dict:
        """Enregistre un artefact dans le stockage et Fabric."""

        result = self.blockchain_agent.register_artifact(
            case_id=state.case_id,
            source_path=source_path,
            artifact_type=artifact_type,
            category=category,
            parent_artifact_id=parent_artifact_id,
            model_version=model_version
        )

        if not result.get("success"):
            raise RuntimeError(
                f"Échec d'enregistrement de {artifact_type} : "
                f"{result.get('error')}"
            )

        state.log_step(
            agent="blockchain_agent",
            status="success",
            message=(
                f"{artifact_type} enregistré. "
                f"Statut Fabric : {result.get('blockchain_status')}"
            )
        )

        return result

    def _save_json(self, path: Path, data: dict) -> str:
        """Sauvegarde un résultat au format JSON."""

        path.parent.mkdir(parents=True, exist_ok=True)

        with path.open("w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=4)

        return str(path)

    def execute(
        self,
        case_id: str,
        input_path: str,
        output_dir: str
    ) -> dict[str, Any]:

        state = WorkflowState(
            case_id=case_id,
            input_path=input_path,
            output_dir=output_dir
        )

        try:
            if not case_id:
                raise ValueError("L'identifiant du cas est obligatoire.")

            image_path = Path(input_path)

            if not image_path.exists() or not image_path.is_file():
                raise FileNotFoundError(
                    f"Image introuvable : {input_path}"
                )

            output_directory = Path(output_dir)
            output_directory.mkdir(parents=True, exist_ok=True)

            # -------------------------------------------------
            # 1. PRÉTRAITEMENT
            # -------------------------------------------------
            state.current_step = "preprocessing_agent"

            preprocessing = self.preprocessing_agent.execute(
                case_id=case_id,
                input_path=str(image_path),
                output_dir=str(output_directory)
            )

            if not preprocessing.get("success"):
                raise RuntimeError(preprocessing.get("error"))

            state.results["preprocessing"] = preprocessing

            state.log_step(
                "preprocessing_agent",
                "success",
                "Prétraitement de l'image terminé."
            )

            processed_path = preprocessing["output_path"]

            # -------------------------------------------------
            # 2. ENREGISTREMENT DE L'IMAGE ORIGINALE
            # -------------------------------------------------
            state.current_step = "register_original"

            original_artifact = self._register(
                state=state,
                source_path=str(image_path),
                artifact_type="image_originale",
                category="original"
            )

            # -------------------------------------------------
            # 3. ENREGISTREMENT DE L'IMAGE PRÉTRAITÉE
            # -------------------------------------------------
            state.current_step = "register_processed"

            processed_artifact = self._register(
                state=state,
                source_path=processed_path,
                artifact_type="image_pretraitee",
                category="processed",
                parent_artifact_id=original_artifact["artifact_id"]
            )

            # -------------------------------------------------
            # 4. ANALYSE IA
            # -------------------------------------------------
            state.current_step = "ai_agent"

            prediction = self.ai_agent.execute(
                case_id=case_id,
                image_path=processed_path
            )

            if not prediction.get("success"):
                raise RuntimeError(prediction.get("error"))

            state.results["prediction"] = prediction

            state.log_step(
                "ai_agent",
                "success",
                f"Classe prédite : {prediction['predicted_class']}"
            )

            model_version = prediction.get("model_id") or "N/A"

            # Sauvegarder la prédiction
            prediction_path = self._save_json(
                output_directory / "results" / "prediction.json",
                prediction
            )

            # Enregistrer la prédiction sur Fabric
            prediction_artifact = self._register(
                state=state,
                source_path=prediction_path,
                artifact_type="prediction_ia",
                category="results",
                parent_artifact_id=processed_artifact["artifact_id"],
                model_version=model_version
            )

            # -------------------------------------------------
            # 5. VALIDATION
            # -------------------------------------------------
            state.current_step = "validation_agent"

            validation = self.validation_agent.execute(
                case_id=case_id,
                prediction=prediction
            )

            if not validation.get("success"):
                raise RuntimeError(validation.get("error"))

            state.results["validation"] = validation

            state.log_step(
                "validation_agent",
                "success",
                f"Statut de validation : {validation['status']}"
            )

            validation_path = self._save_json(
                output_directory / "results" / "validation.json",
                validation
            )

            validation_artifact = self._register(
                state=state,
                source_path=validation_path,
                artifact_type="validation_ia",
                category="results",
                parent_artifact_id=prediction_artifact["artifact_id"],
                model_version=model_version
            )

            # -------------------------------------------------
            # 6. EXPLICABILITÉ CONDITIONNELLE
            # -------------------------------------------------
            if validation["status"] in ("Accepté", "Révision requise"):

                state.current_step = "explainability_agent"

                if self.explainability_agent is None:
                    self.explainability_agent = ExplainabilityAgent()

                explanation = self.explainability_agent.execute(
                    case_id=case_id,
                    image_path=processed_path,
                    output_dir=str(output_directory / "explanations"),
                    target_class=prediction["predicted_class"]
                )

                if explanation.get("success"):

                    state.results["explanation"] = explanation

                    state.log_step(
                        "explainability_agent",
                        "success",
                        "Explication Grad-CAM générée."
                    )

                    explanation_files = [
                        (
                            explanation["heatmap_path"],
                            "heatmap_gradcam"
                        ),
                        (
                            explanation["overlay_path"],
                            "explication_gradcam"
                        ),
                        (
                            explanation["metadata_path"],
                            "metadonnees_gradcam"
                        )
                    ]

                    explanation_artifacts = []

                    for file_path, artifact_type in explanation_files:
                        artifact = self._register(
                            state=state,
                            source_path=file_path,
                            artifact_type=artifact_type,
                            category="explanations",
                            parent_artifact_id=validation_artifact[
                                "artifact_id"
                            ],
                            model_version=model_version
                        )
                        explanation_artifacts.append(artifact)

                    state.results["explanation_artifacts"] = (
                        explanation_artifacts
                    )

                else:
                    state.results["explanation"] = explanation

                    state.log_step(
                        "explainability_agent",
                        "warning",
                        explanation.get("error", "Échec de Grad-CAM.")
                    )

            else:
                state.log_step(
                    "explainability_agent",
                    "skipped",
                    "Explication ignorée car la prédiction est rejetée."
                )

            # -------------------------------------------------
            # 7. VÉRIFICATION DE L'INTÉGRITÉ
            # -------------------------------------------------
            state.current_step = "integrity_verification"

            registered_artifacts = [
                original_artifact,
                processed_artifact,
                prediction_artifact,
                validation_artifact
            ]

            registered_artifacts.extend(
                state.results.get("explanation_artifacts", [])
            )

            verification_results = []

            for artifact in registered_artifacts:
                verification = self.blockchain_agent.verify_artifact(
                    artifact["artifact_id"]
                )

                verification_results.append(verification)

                status = (
                    "success"
                    if verification.get("integrity_valid")
                    else "warning"
                )

                state.log_step(
                    "blockchain_agent",
                    status,
                    (
                        f"Vérification de {artifact['artifact_id']} : "
                        f"{verification.get('status', 'Échec')}"
                    )
                )

            state.results["integrity_verification"] = (
                verification_results
            )

            # -------------------------------------------------
            # 8. FIN DU WORKFLOW
            # -------------------------------------------------
            state.complete()

            if any(
                not item.get("integrity_valid")
                for item in verification_results
            ):
                state.status = "termine_avec_avertissements"

            return state.to_dict()

        except Exception as error:

            state.fail(
                step=state.current_step,
                error=str(error)
            )

            return state.to_dict()

        finally:
            if self.explainability_agent is not None:
                try:
                    self.explainability_agent.close()
                except Exception:
                    pass
