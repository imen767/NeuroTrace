
from typing import Any
from pydantic import BaseModel, Field


class AgentError(BaseModel):
    """Informations sur une erreur rencontrée par un agent."""

    code: str
    message: str
    recoverable: bool = False


class AgentResponse(BaseModel):
    """Structure standardisée des réponses des agents."""

    agent_name: str

    # Indique si l'agent a exécuté correctement sa tâche
    success: bool

    # Résultat produit par l'agent
    result: dict[str, Any] = Field(default_factory=dict)

    # Informations sur une éventuelle erreur
    error: AgentError | None = None

    # Informations complémentaires : tentative, durée, etc.
    metadata: dict[str, Any] = Field(default_factory=dict)
