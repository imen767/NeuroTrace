
"""
NeuroTrace - Explainability Agent

Agent responsable de la génération des explications
visuelles avec Grad-CAM.
"""

from pathlib import Path

from neurotrace.explainability.gradcam import GradCAM
from neurotrace.agents.schemas import AgentResponse, AgentError


class ExplainabilityAgent:

    def __init__(self):
        self.gradcam = GradCAM()

    def execute(
        self,
        case_id: str,
        image_path: str,
        output_dir: str,
        target_class: str | None = None,
        attempt: int = 1
    ) -> AgentResponse:
        """
        Génère une explication Grad-CAM pour une image IRM.
        """

        try:
            if not case_id:
                return AgentResponse(
                    agent_name="explainability_agent",
                    success=False,
                    error=AgentError(
                        code="INVALID_CASE_ID",
                        message="L'identifiant du cas est obligatoire.",
                        recoverable=False
                    ),
                    metadata={"attempt": attempt}
                )

            image_file = Path(image_path)

            if not image_file.exists() or not image_file.is_file():
                return AgentResponse(
                    agent_name="explainability_agent",
                    success=False,
                    error=AgentError(
                        code="IMAGE_NOT_FOUND",
                        message=f"Image introuvable : {image_path}",
                        recoverable=False
                    ),
                    metadata={"attempt": attempt}
                )

            output_directory = Path(output_dir)

            result = self.gradcam.generate(
                image_path=str(image_file),
                output_dir=str(output_directory),
                target_class=target_class
            )

            return AgentResponse(
                agent_name="explainability_agent",
                success=True,
                result={
                    "case_id": case_id,
                    "predicted_class": result.predicted_class,
                    "confidence": result.confidence,
                    "heatmap_path": result.heatmap_path,
                    "overlay_path": result.overlay_path,
                    "metadata_path": result.metadata_path
                },
                metadata={"attempt": attempt}
            )

        except Exception as error:
            return AgentResponse(
                agent_name="explainability_agent",
                success=False,
                error=AgentError(
                    code="EXPLAINABILITY_ERROR",
                    message=str(error),
                    recoverable=True
                ),
                metadata={"attempt": attempt}
            )

    def close(self):
        """Libère le hook Grad-CAM."""
        self.gradcam.close()
