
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

    # ---------------------------------------------------------
    # OUTILS INTERNES
    # ---------------------------------------------------------

    def _unpack_response(self, response):
        """
        Convertit AgentResponse en dictionnaire exploitable.
        Compatible également avec les anciens dictionnaires.
        """

        if hasattr(response, "model_dump"):
            data = response.model_dump()
        elif isinstance(response, dict):
            data = response
        else:
            raise TypeError(
                f"Type de réponse agent non supporté : {type(response)}"
            )

        success = data.get("success", False)
        result = data.get("result", data)

        error = data.get("error")

        if isinstance(error, dict):
            error_message = error.get("message", "Erreur inconnue.")
        elif error is not None:
            error_message = str(error)
        else:
            error_message = "L'agent a échoué sans fournir de détail."

        return success, result, data, error_message

    def _save_json(self, path: Path, data: dict) -> str:
        """Sauvegarde un résultat au format JSON."""

        path.parent.mkdir(parents=True, exist_ok=True)

        with path.open("w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=4)

        return str(path)

    def _register(
        self,
        state: WorkflowState,
        source_path: str,
        artifact_type: str,
        category: str,
        parent_artifact_id=None,
        model_version="N/A"
    ) -> dict:
        """Enregistre un artefact dans PostgreSQL et Hyperledger Fabric."""

        response = self.blockchain_agent.register_artifact(
            case_id=state.case_id,
            source_path=source_path,
            artifact_type=artifact_type,
            category=category,
            parent_artifact_id=parent_artifact_id,
            model_version=model_version
        )

        success, result, data, error_message = (
            self._unpack_response(response)
        )

        if not success:
            raise RuntimeError(
                f"Échec d'enregistrement de {artifact_type} : "
                f"{error_message}"
            )

        blockchain_status = result.get(
            "blockchain_status", "inconnu"
        )

        # Un parent doit être présent sur Fabric avant
        # l'enregistrement de son artefact enfant.
        if blockchain_status != "registered":
            raise RuntimeError(
                f"Artefact {artifact_type} enregistré localement, "
                f"mais son enregistrement Fabric n'est pas confirmé. "
                f"Statut : {blockchain_status}"
            )

        state.log_step(
            agent="blockchain_agent",
            status="success",
            message=(
                f"{artifact_type} enregistré. "
                f"Statut Fabric : {blockchain_status}"
            )
        )

        return result

    def _extract_image_quality(self, preprocessing_result):
        """
        Extrait les indicateurs de qualité retournés
        par le PreprocessingAgent.
        """

        metadata = preprocessing_result.get("metadata", {})

        candidates = [
            preprocessing_result.get("quality"),
            preprocessing_result.get("image_quality"),
            metadata.get("quality"),
            metadata.get("image_quality"),
            metadata,
            preprocessing_result
        ]

        for candidate in candidates:
            if not isinstance(candidate, dict):
                continue

            if (
                "quality_status" in candidate
                or "quality_warnings" in candidate
            ):
                return {
                    "success": True,
                    "quality": candidate
                }

        return None

    def _verify_case(self, state, step_name):
        """Vérifie l'intégrité des artefacts d'un cas."""

        response = self.blockchain_agent.verify_case(
            case_id=state.case_id
        )

        success, result, data, error_message = (
            self._unpack_response(response)
        )

        if not success:
            raise RuntimeError(
                f"Échec de vérification d'intégrité : {error_message}"
            )

        state.results[step_name] = data

        all_valid = result.get("all_integrity_valid", False)

        state.log_step(
            agent="blockchain_agent",
            status="success" if all_valid else "warning",
            message=(
                f"Vérification d'intégrité : "
                f"{'tous les artefacts sont valides' if all_valid else 'des anomalies ont été détectées'}."
            )
        )

        return data

    # ---------------------------------------------------------
    # EXÉCUTION DU WORKFLOW
    # ---------------------------------------------------------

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
        created_explainability_agent = False

        try:
            # Vérification des entrées
            if not case_id or not case_id.strip():
                raise ValueError(
                    "L'identifiant du cas est obligatoire."
                )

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

            response = self.preprocessing_agent.execute(
                case_id=case_id,
                input_path=str(image_path),
                output_dir=str(output_directory)
            )

            success, preprocessing, data, error_message = (
                self._unpack_response(response)
            )

            if not success:
                raise RuntimeError(
                    f"Échec du prétraitement : {error_message}"
                )

            state.results["preprocessing"] = data

            state.log_step(
                "preprocessing_agent",
                "success",
                "Prétraitement de l'image terminé."
            )

            processed_path = preprocessing["output_path"]

            image_quality = self._extract_image_quality(
                preprocessing
            )

            # -------------------------------------------------
            # 2. ENREGISTREMENT IMAGE ORIGINALE
            # -------------------------------------------------

            state.current_step = "register_original"

            original_artifact = self._register(
                state=state,
                source_path=str(image_path),
                artifact_type="image_originale",
                category="original"
            )

            # -------------------------------------------------
            # 3. ENREGISTREMENT IMAGE PRÉTRAITÉE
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

            response = self.ai_agent.execute(
                case_id=case_id,
                image_path=processed_path
            )

            success, prediction, data, error_message = (
                self._unpack_response(response)
            )

            if not success:
                raise RuntimeError(
                    f"Échec de la prédiction IA : {error_message}"
                )

            state.results["prediction"] = data

            predicted_class = prediction["predicted_class"]
            model_version = prediction.get("model_id") or "N/A"

            state.log_step(
                "ai_agent",
                "success",
                f"Classe prédite : {predicted_class}"
            )

            # Sauvegarde de la prédiction
            prediction_path = self._save_json(
                output_directory / "results" / "prediction.json",
                prediction
            )

            # Enregistrement de la prédiction
            prediction_artifact = self._register(
                state=state,
                source_path=prediction_path,
                artifact_type="prediction_ia",
                category="results",
                parent_artifact_id=processed_artifact["artifact_id"],
                model_version=model_version
            )

            # -------------------------------------------------
            # 5. VÉRIFICATION AVANT VALIDATION
            # -------------------------------------------------

            state.current_step = "integrity_verification_before_validation"

            integrity_data = self._verify_case(
                state,
                "integrity_before_validation"
            )

            # -------------------------------------------------
            # 6. VALIDATION
            # -------------------------------------------------

            state.current_step = "validation_agent"

            response = self.validation_agent.execute(
                case_id=case_id,
                prediction=response,
                image_quality=image_quality,
                integrity=integrity_data
            )
            success, validation, data, error_message = (
                self._unpack_response(response)
            )

            if not success:
                raise RuntimeError(
                    f"Échec de la validation : {error_message}"
                )

            state.results["validation"] = data

            validation_status = validation["status"]

            state.log_step(
                "validation_agent",
                "success",
                f"Statut de validation : {validation_status}"
            )

            # Sauvegarde de la validation
            validation_path = self._save_json(
                output_directory / "results" / "validation.json",
                validation
            )

            # Enregistrement de la validation
            validation_artifact = self._register(
                state=state,
                source_path=validation_path,
                artifact_type="validation_ia",
                category="results",
                parent_artifact_id=prediction_artifact["artifact_id"],
                model_version=model_version
            )

            # -------------------------------------------------
            # 7. EXPLICABILITÉ CONDITIONNELLE
            # -------------------------------------------------

            if validation_status in ("Accepté", "Révision requise"):

                state.current_step = "explainability_agent"

                if self.explainability_agent is None:
                    self.explainability_agent = ExplainabilityAgent()
                    created_explainability_agent = True

                response = self.explainability_agent.execute(
                    case_id=case_id,
                    image_path=processed_path,
                    output_dir=str(
                        output_directory / "explanations"
                    ),
                    target_class=predicted_class
                )

                success, explanation, data, error_message = (
                    self._unpack_response(response)
                )

                state.results["explanation"] = data

                if success:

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
                    state.log_step(
                        "explainability_agent",
                        "warning",
                        error_message
                    )

            else:
                state.log_step(
                    "explainability_agent",
                    "skipped",
                    "Grad-CAM ignoré car la prédiction est rejetée."
                )

            # -------------------------------------------------
            # 8. VÉRIFICATION FINALE
            # -------------------------------------------------

            state.current_step = "final_integrity_verification"

            final_integrity = self._verify_case(
                state,
                "final_integrity_verification"
            )

            all_valid = final_integrity.get(
                "result", {}
            ).get("all_integrity_valid", False)

            # -------------------------------------------------
            # 9. FIN DU WORKFLOW
            # -------------------------------------------------

            state.complete()

            if not all_valid:
                state.status = "termine_avec_avertissements"

                state.log_step(
                    agent="orchestrator",
                    status="warning",
                    message=(
                        "Le workflow est terminé, mais "
                        "des problèmes d'intégrité ont été détectés."
                    )
                )

            return state.to_dict()

        except Exception as error:

            state.fail(
                step=state.current_step,
                error=str(error)
            )

            return state.to_dict()

        finally:
            if created_explainability_agent:
                try:
                    self.explainability_agent.close()
                except Exception:
                    pass
                finally:
                    self.explainability_agent = None
