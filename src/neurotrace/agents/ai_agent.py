
"""
NeuroTrace - AI Agent

Agent responsable de la classification des images IRM
à l'aide du modèle ResNet50.
"""

from pathlib import Path

from neurotrace.ai.predictor import MRIPredictor
from neurotrace.agents.schemas import AgentResponse, AgentError


class AIAgent:

    def __init__(self):
        self.predictor = MRIPredictor()

    def execute(
        self,
        case_id: str,
        image_path: str,
        attempt: int = 1
    ) -> AgentResponse:
        """
        Effectue la classification d'une image IRM.
        Retourne une réponse standardisée avec Pydantic.
        """

        try:
            # 1. Vérifier l'identifiant du cas
            if not case_id:
                return AgentResponse(
                    agent_name="ai_agent",
                    success=False,
                    error=AgentError(
                        code="INVALID_CASE_ID",
                        message="L'identifiant du cas est obligatoire.",
                        recoverable=False
                    ),
                    metadata={"attempt": attempt}
                )

            # 2. Vérifier l'existence de l'image
            image_file = Path(image_path)

            if not image_file.exists() or not image_file.is_file():
                return AgentResponse(
                    agent_name="ai_agent",
                    success=False,
                    error=AgentError(
                        code="IMAGE_NOT_FOUND",
                        message=f"Image introuvable : {image_path}",
                        recoverable=False
                    ),
                    metadata={"attempt": attempt}
                )

            # 3. Effectuer la prédiction avec ResNet50
            prediction = self.predictor.predict(
                str(image_file)
            )

            # 4. Retourner les résultats à l'orchestrateur
            return AgentResponse(
                agent_name="ai_agent",
                success=True,
                result={
                    "case_id": case_id,
                    "predicted_class": prediction.predicted_class,
                    "confidence": prediction.confidence,
                    "class_scores": prediction.class_scores,
                    "model_id": prediction.model_id
                },
                metadata={
                    "attempt": attempt
                }
            )

        except Exception as error:
            return AgentResponse(
                agent_name="ai_agent",
                success=False,
                error=AgentError(
                    code="AI_PREDICTION_ERROR",
                    message=str(error),
                    recoverable=False
                ),
                metadata={
                    "attempt": attempt
                }
            )
