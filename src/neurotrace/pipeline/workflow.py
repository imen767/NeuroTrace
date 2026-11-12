
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class WorkflowState:
    """Conserve l'état d'exécution du pipeline NeuroTrace."""

    case_id: str
    input_path: str
    output_dir: str

    current_step: str = "initialisation"
    status: str = "en_cours"

    results: dict[str, Any] = field(default_factory=dict)
    execution_log: list[dict[str, Any]] = field(default_factory=list)

    error: str | None = None

    def log_step(
        self,
        agent: str,
        status: str,
        message: str
    ) -> None:
        """Ajoute une action au journal d'exécution."""

        self.execution_log.append({
            "agent": agent,
            "status": status,
            "message": message,
            "timestamp": datetime.now(timezone.utc).isoformat()
        })

    def fail(self, step: str, error: str) -> None:
        """Enregistre l'échec du workflow."""

        self.current_step = step
        self.status = "echoue"
        self.error = error

        self.log_step(
            agent=step,
            status="echoue",
            message=error
        )

    def complete(self) -> None:
        """Marque le workflow comme terminé."""

        self.current_step = "termine"
        self.status = "termine"

        self.log_step(
            agent="orchestrator",
            status="termine",
            message="Workflow NeuroTrace terminé."
        )

    def to_dict(self) -> dict[str, Any]:
        """Convertit l'état du workflow en dictionnaire."""

        return {
            "case_id": self.case_id,
            "current_step": self.current_step,
            "status": self.status,
            "results": self.results,
            "execution_log": self.execution_log,
            "error": self.error
        }
