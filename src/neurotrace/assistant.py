"""Aide documentaire technique, indépendante des dossiers IRM."""
import os
import re
import unicodedata

import requests
from fastapi import APIRouter
from pydantic import BaseModel, Field

router = APIRouter()
DOCUMENTS = {
    "security/hashing.py": "Image et empreinte SHA-256 : tous les octets du fichier sont lus par morceaux de 4096 octets. Le résultat fait 256 bits, soit 64 caractères hexadécimaux.",
    "blockchain/fabric_gateway/server.js": "Fabric reçoit une transaction par artefact. Un bloc peut contenir plusieurs transactions de différents cas. Le service d’ordre groupe les transactions selon les limites de taille, de nombre et de délai du canal.",
    "storage/artifact_service.py": "Pour retrouver l’auteur d’une modification, consulter audit.actor et audit.previous_id dans la provenance du cas. Chaque version est un nouvel artefact. Le statut pending indique une synchronisation Fabric non confirmée.",
    "ai/predictor.py": "Le modèle de classification des images IRM est ResNet50. Le LLM documentaire facultatif explique le fonctionnement de NeuroTrace sans intervenir dans la prédiction.",
}


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=400)


def terms(text):
    plain = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    return {word.rstrip("s") for word in re.findall(r"[a-z0-9]{3,}", plain)} - {
        "le", "de", "une", "par", "pour", "dan", "sur", "est", "quel", "que", "qui", "du", "comment"
    }


@router.post("/assistant")
def answer(body: Question):
    query = terms(body.question)
    scores = {key: len(query & terms(value)) for key, value in DOCUMENTS.items()}
    sources = [key for key in sorted(scores, key=scores.get, reverse=True) if scores[key]][:2]
    context = "\n".join(DOCUMENTS[key] for key in sources)
    result = {"sources": sources, "answer": context or "Information absente du guide.", "mode": "extraits"}
    if context and os.getenv("NEUROTRACE_RAG") == "1":
        try:
            with requests.Session() as client:
                client.trust_env = False
                response = client.post("http://127.0.0.1:11434/api/generate", json={
                    "model": "qwen2.5:3b", "stream": False,
                    "system": "Réponds en français uniquement à partir du guide technique. Aucun conseil médical. Si la réponse manque, indique-le.",
                    "prompt": f"Guide : {context}\nQuestion : {body.question}",
                    "options": {"temperature": 0, "num_predict": 200},
                }, timeout=(2, 30), allow_redirects=False)
                response.raise_for_status()
                data = response.json()
                if isinstance(data, dict) and isinstance(data.get("response"), str) and data["response"].strip():
                    result.update(answer=data["response"], mode="qwen2.5:3b")
        except (requests.RequestException, ValueError):
            pass  # Les extraits restent disponibles hors ligne.
    return result
