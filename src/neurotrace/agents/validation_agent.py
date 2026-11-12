
"""
NeuroTrace - Validation Agent

Agent responsable de la validation des prédictions IA.
"""

from neurotrace.validation.validator import PredictionValidator
from neurotrace.ai.predictor import PredictionResult
from neurotrace.agents.schemas import AgentResponse, AgentError


class ValidationAgent:

    def __init__(self):
        self.validator = PredictionValidator()

    def execute(
        self,
        case_id: str,
        prediction: dict,
        attempt: int = 1
    ) -> AgentResponse:
        """
        Valide une prédiction produite par AIAgent.
        """

        try:
            if not case_id:
                return AgentResponse(
                    agent_name="validation_agent",
                    success=False,
                    error=AgentError(
                        code="INVALID_CASE_ID",
                        message="L'identifiant du cas est obligatoire.",
                        recoverable=False
                    ),
                    metadata={"attempt": attempt}
                )

            if not prediction.get("success"):
                return AgentResponse(
                    agent_name="validation_agent",
                    success=False,
                    error=AgentError(
                        code="INVALID_PREDICTION",
                        message="Impossible de valider une prédiction échouée.",
                        recoverable=False
                    ),
                    metadata={"attempt": attempt}
                )

            # Reconstruire l'objet PredictionResult
            prediction_result = PredictionResult(
                predicted_class=prediction["predicted_class"],
                confidence=float(prediction["confidence"]),
                class_scores=prediction["class_scores"],
                model_id=prediction["model_id"]
            )

            # Exécuter la validation
            validation = self.validator.validate(prediction_result)

            return AgentResponse(
                agent_name="validation_agent",
                success=True,
                result={
                    "case_id": case_id,
                    "status": validation.status,
                    "is_valid": validation.is_valid,
                    "confidence": validation.confidence,
                    "reasons": validation.reasons
                },
                metadata={"attempt": attempt}
            )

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
