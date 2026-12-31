
"""
NeuroTrace - Preprocessing Agent

Agent responsable de la coordination du prétraitement
des images IRM.
"""

from pathlib import Path

from neurotrace.preprocessing.processor import MRIImageProcessor
from neurotrace.agents.schemas import AgentResponse, AgentError


class PreprocessingAgent:

    def __init__(self):
        self.processor = MRIImageProcessor()

    def execute(
        self,
        case_id: str,
        input_path: str,
        output_dir: str,
        attempt: int = 1
    ) -> AgentResponse:
        """
        Exécute le prétraitement d'une image IRM.

        Le résultat est retourné sous forme d'un objet Pydantic
        AgentResponse.
        """

        try:
            # 1. Vérifier les paramètres
            if not case_id:
                return AgentResponse(
                    agent_name="preprocessing_agent",
                    success=False,
                    error=AgentError(
                        code="INVALID_CASE_ID",
                        message="L'identifiant du cas est obligatoire.",
                        recoverable=False
                    ),
                    metadata={"attempt": attempt}
                )

            input_file = Path(input_path)
            output_directory = Path(output_dir)

            # 2. Vérifier l'existence de l'image
            if not input_file.exists() or not input_file.is_file():
                return AgentResponse(
                    agent_name="preprocessing_agent",
                    success=False,
                    error=AgentError(
                        code="IMAGE_NOT_FOUND",
                        message=f"Image introuvable : {input_path}",
                        recoverable=False
                    ),
                    metadata={"attempt": attempt}
                )

            # 3. Définir les chemins de sortie
            processed_path = output_directory / "processed.png"

            # 4. Lancer le prétraitement
            result = self.processor.process_image(
                input_path=str(input_file),
                output_path=str(processed_path)
            )

            # 5. Vérifier le résultat
            if not result.success:
                return AgentResponse(
                    agent_name="preprocessing_agent",
                    success=False,
                    error=AgentError(
                        code="PREPROCESSING_FAILED",
                        message=str(result.error or "Échec du prétraitement."),
                        recoverable=True
                    ),
                    metadata={
                        "attempt": attempt,
                        "operations": result.operations or []
                    }
                )

            # 6. Retourner le résultat à l'orchestrateur
            return AgentResponse(
                agent_name="preprocessing_agent",
                success=True,
                result={
                    "case_id": case_id,
                    "input_path": result.input_path,
                    "output_path": result.output_path,
                    "metadata_path": result.metadata_path,
                    "operations": result.operations,
                    "metadata": result.metadata
                },
                metadata={
                    "attempt": attempt
                }
            )

        except Exception as error:
            return AgentResponse(
                agent_name="preprocessing_agent",
                success=False,
                error=AgentError(
                    code="PREPROCESSING_ERROR",
                    message=str(error),
                    recoverable=False
                ),
                metadata={
                    "attempt": attempt
                }
            )
