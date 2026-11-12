
"""
NeuroTrace - Validation Agent

Agent responsable de la validation des prédictions IA.

Il reçoit :
- Le résultat de l'agent IA.
- Les indicateurs de qualité de l'image.
- Le résultat de vérification de l'intégrité.

Il transmet ces informations au PredictionValidator
et retourne une réponse standardisée AgentResponse.
"""

from neurotrace.validation.validator import PredictionValidator
from neurotrace.ai.predictor import PredictionResult
from neurotrace.agents.schemas import AgentResponse, AgentError


class ValidationAgent:

    def __init__(self):
        self.validator = PredictionValidator()

    # --------------------------------------------------
    # 1. EXTRACTION DES RESULTATS D'UN AGENT
    # --------------------------------------------------

    @staticmethod
    def _extract_agent_result(response):
        """
        Accepte un AgentResponse ou un dictionnaire.

        Retourne :
        - success : état technique de l'agent.
        - result : données produites par l'agent.
        """

        if isinstance(response, AgentResponse):
            return response.success, response.result

        if not isinstance(response, dict):
            return False, {}

        success = response.get("success", False)

        if success is not True:
            return False, {}

        result = response.get("result", response)

        if not isinstance(result, dict):
            return False, {}

        return True, result

    # --------------------------------------------------
    # 2. EXTRACTION DE LA QUALITE DE L'IMAGE
    # --------------------------------------------------

    @staticmethod
    def _extract_image_quality(image_quality):
        """
        Accepte :
        - Les indicateurs quality directement.
        - Les métadonnées du prétraitement.
        - Le résultat d'un PreprocessingAgent.
        """

        if image_quality is None:
            return None

        if isinstance(image_quality, AgentResponse):

            if not image_quality.success:
                return None

            image_quality = image_quality.result

        elif isinstance(image_quality, dict):

            if image_quality.get("success") is False:
                return None

            image_quality = image_quality.get(
                "result",
                image_quality
            )

        if not isinstance(image_quality, dict):
            return None

        # Cas 1 : les indicateurs sont directement fournis
        if "quality" in image_quality:
            quality = image_quality["quality"]

            return quality if isinstance(quality, dict) else None

        # Cas 2 : les indicateurs sont dans les métadonnées
        metadata = image_quality.get("metadata", {})

        if isinstance(metadata, dict):
            quality = metadata.get("quality")

            return quality if isinstance(quality, dict) else None

        return None

    # --------------------------------------------------
    # 3. EXECUTION DE LA VALIDATION
    # --------------------------------------------------

    def execute(
        self,
        case_id: str,
        prediction: dict,
        image_quality: dict | None = None,
        integrity: dict | AgentResponse | None = None,
        attempt: int = 1
    ) -> AgentResponse:

        try:

            # ------------------------------------------
            # ETAPE 1 : VERIFICATION DE L'IDENTIFIANT
            # ------------------------------------------

            if not case_id:

                return AgentResponse(
                    agent_name="validation_agent",
                    success=False,
                    error=AgentError(
                        code="INVALID_CASE_ID",
                        message=(
                            "L'identifiant du cas est obligatoire."
                        ),
                        recoverable=False
                    ),
                    metadata={"attempt": attempt}
                )

            # ------------------------------------------
            # ETAPE 2 : EXTRACTION DE LA PREDICTION
            # ------------------------------------------

            prediction_success, prediction_data = (
                self._extract_agent_result(prediction)
            )

            if not prediction_success:

                return AgentResponse(
                    agent_name="validation_agent",
                    success=False,
                    error=AgentError(
                        code="INVALID_PREDICTION",
                        message=(
                            "Impossible de valider une prédiction échouée."
                        ),
                        recoverable=False
                    ),
                    metadata={"attempt": attempt}
                )

            # ------------------------------------------
            # ETAPE 3 : VERIFICATION DES CHAMPS
            # ------------------------------------------

            required_fields = [
                "predicted_class",
                "confidence",
                "class_scores",
                "model_id"
            ]

            missing_fields = [
                field
                for field in required_fields
                if field not in prediction_data
            ]

            if missing_fields:

                return AgentResponse(
                    agent_name="validation_agent",
                    success=False,
                    error=AgentError(
                        code="INCOMPLETE_PREDICTION",
                        message=(
                            "Informations manquantes dans la prédiction : "
                            + ", ".join(missing_fields)
                        ),
                        recoverable=False
                    ),
                    metadata={"attempt": attempt}
                )

            # ------------------------------------------
            # ETAPE 4 : RECONSTRUCTION DE LA PREDICTION
            # ------------------------------------------

            prediction_result = PredictionResult(
                predicted_class=prediction_data["predicted_class"],
                confidence=float(prediction_data["confidence"]),
                class_scores=prediction_data["class_scores"],
                model_id=prediction_data["model_id"]
            )

            # ------------------------------------------
            # ETAPE 5 : EXTRACTION DE LA QUALITE
            # ------------------------------------------

            quality_data = self._extract_image_quality(
                image_quality
            )

            # ------------------------------------------
            # ETAPE 6 : EXECUTION DE LA VALIDATION
            # ------------------------------------------

            validation = self.validator.validate(
                prediction=prediction_result,
                image_quality=quality_data,
                integrity=integrity
            )

            # ------------------------------------------
            # ETAPE 7 : REPONSE STANDARDISEE
            # ------------------------------------------

            return AgentResponse(
                agent_name="validation_agent",
                success=True,
                result={
                    "case_id": case_id,
                    "status": validation.status,
                    "is_valid": validation.is_valid,
                    "confidence": validation.confidence,
                    "reasons": validation.reasons,
                    "checks": validation.checks
                },
                metadata={
                    "attempt": attempt,
                    "quality_received": quality_data is not None,
                    "integrity_received": integrity is not None
                }
            )

        # ----------------------------------------------
        # GESTION DES ERREURS
        # ----------------------------------------------

        except Exception as error:

            return AgentResponse(
                agent_name="validation_agent",
                success=False,
                error=AgentError(
                    code="VALIDATION_ERROR",
                    message=str(error),
                    recoverable=False
                ),
                metadata={"attempt": attempt}
            )
