
"""
NeuroTrace - Blockchain Agent

Agent responsable de l'enregistrement et de la vérification
des artefacts avec PostgreSQL et Hyperledger Fabric.
"""

from neurotrace.storage.artifact_service import ArtifactStorageService
from neurotrace.security.integrity_service import IntegrityService
from neurotrace.blockchain.fabric_client import fabric_client
from neurotrace.agents.schemas import AgentResponse, AgentError


class BlockchainAgent:

    def __init__(self):
        self.artifact_service = ArtifactStorageService()
        self.integrity_service = IntegrityService()

    def register_artifact(
        self,
        case_id: str,
        source_path: str,
        artifact_type: str,
        category: str,
        parent_artifact_id: str | None = None,
        model_version: str | None = None,
        attempt: int = 1
    ) -> AgentResponse:
        """
        Stocke un artefact et enregistre ses métadonnées
        sur Hyperledger Fabric.
        """

        try:
            if not case_id:
                return AgentResponse(
                    agent_name="blockchain_agent",
                    success=False,
                    error=AgentError(
                        code="INVALID_CASE_ID",
                        message="L'identifiant du cas est obligatoire.",
                        recoverable=False
                    ),
                    metadata={"attempt": attempt}
                )

            artifact = self.artifact_service.register_artifact(
                case_id=case_id,
                source_path=source_path,
                artifact_type=artifact_type,
                category=category,
                parent_artifact_id=parent_artifact_id,
                model_version=model_version
            )

            details = artifact.details or {}
            blockchain_details = details.get("blockchain", {})

            blockchain_status = blockchain_details.get(
                "status", "inconnu"
            )

            return AgentResponse(
                agent_name="blockchain_agent",
                success=True,
                result={
                    "case_id": artifact.case_id,
                    "artifact_id": artifact.artifact_id,
                    "artifact_type": artifact.artifact_type,
                    "sha256": artifact.sha256,
                    "parent_artifact_id": artifact.parent_artifact_id,
                    "storage_reference": artifact.storage_reference,
                    "blockchain_status": blockchain_status,
                    "blockchain_message": blockchain_details.get("message")
                },
                metadata={"attempt": attempt}
            )

        except Exception as error:
            return AgentResponse(
                agent_name="blockchain_agent",
                success=False,
                error=AgentError(
                    code="ARTIFACT_REGISTRATION_ERROR",
                    message=str(error),
                    recoverable=True
                ),
                metadata={"attempt": attempt}
            )

    def verify_artifact(
        self,
        artifact_id: str,
        attempt: int = 1
    ) -> AgentResponse:
        """
        Vérifie le fichier localement et compare son hash
        avec celui enregistré sur Hyperledger Fabric.
        """

        try:
            # 1. Vérification locale par rapport à PostgreSQL
            local_result = self.integrity_service.verify_artifact(
                artifact_id
            )

            actual_hash = local_result.get("actual_hash")

            if not actual_hash:
                return AgentResponse(
                    agent_name="blockchain_agent",
                    success=True,
                    result={
                        "artifact_id": artifact_id,
                        "integrity_valid": False,
                        "status": "FICHIER_INDISPONIBLE",
                        "local_verification": local_result,
                        "blockchain_verification": None
                    },
                    metadata={
                        "attempt": attempt,
                        "warning": local_result.get("error")
                    }
                )

            # 2. Vérification avec Hyperledger Fabric
            blockchain_result = fabric_client.verify_hash(
                artifact_id=artifact_id,
                sha256=actual_hash
            )

            blockchain_valid = blockchain_result.get(
                "integrityValid", False
            )

            # 3. Résultat global
            integrity_valid = (
                local_result.get("is_valid", False)
                and blockchain_valid
            )

            if integrity_valid:
                status = "INTEGRITE_VERIFIEE"
            else:
                status = "MODIFICATION_DETECTEE"

            return AgentResponse(
                agent_name="blockchain_agent",
                success=True,
                result={
                    "artifact_id": artifact_id,
                    "integrity_valid": integrity_valid,
                    "status": status,
                    "local_verification": local_result,
                    "blockchain_verification": blockchain_result
                },
                metadata={"attempt": attempt}
            )

        except Exception as error:
            return AgentResponse(
                agent_name="blockchain_agent",
                success=False,
                error=AgentError(
                    code="INTEGRITY_VERIFICATION_ERROR",
                    message=str(error),
                    recoverable=True
                ),
                metadata={"attempt": attempt}
            )

    def verify_case(
        self,
        case_id: str,
        attempt: int = 1
    ) -> AgentResponse:
        """
        Vérifie tous les artefacts d'un cas.
        """

        try:
            if not case_id:
                return AgentResponse(
                    agent_name="blockchain_agent",
                    success=False,
                    error=AgentError(
                        code="INVALID_CASE_ID",
                        message="L'identifiant du cas est obligatoire.",
                        recoverable=False
                    ),
                    metadata={"attempt": attempt}
                )

            local_results = self.integrity_service.verify_case(
                case_id
            )

            results = []

            for local_result in local_results:
                artifact_id = local_result["artifact_id"]

                verification = self.verify_artifact(
                    artifact_id=artifact_id,
                    attempt=attempt
                )

                results.append(verification.model_dump())

            all_valid = all(
                result["success"]
                and result["result"].get("integrity_valid", False)
                for result in results
            )

            return AgentResponse(
                agent_name="blockchain_agent",
                success=True,
                result={
                    "case_id": case_id,
                    "total_artifacts": len(results),
                    "all_integrity_valid": all_valid,
                    "results": results
                },
                metadata={"attempt": attempt}
            )

        except Exception as error:
            return AgentResponse(
                agent_name="blockchain_agent",
                success=False,
                error=AgentError(
                    code="CASE_VERIFICATION_ERROR",
                    message=str(error),
                    recoverable=True
                ),
                metadata={"attempt": attempt}
            )
