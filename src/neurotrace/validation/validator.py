
"""
NeuroTrace - Prediction Validator

Responsabilités :
- Vérifier le niveau de confiance de la prédiction.
- Vérifier la cohérence des scores de classification.
- Examiner les indicateurs de qualité de l'image.
- Examiner l'intégrité des artefacts précédents.
- Attribuer un statut : Accepté, Révision requise ou Rejeté.
- Expliquer la décision de validation.

Les seuils utilisés sont expérimentaux et ne constituent
pas des critères de validation médicale.
"""

from dataclasses import dataclass, field
from math import isclose, isfinite


# ==================================================
# 1. CONFIGURATION
# ==================================================

ACCEPTANCE_THRESHOLD = 80.0
REVIEW_THRESHOLD = 50.0

# Tolérance entre le score de la classe prédite
# et le niveau de confiance annoncé.
SCORE_TOLERANCE = 1.5


# ==================================================
# 2. RESULTAT DE VALIDATION
# ==================================================

@dataclass
class ValidationResult:
    status: str
    is_valid: bool
    confidence: float
    reasons: list[str]
    checks: dict = field(default_factory=dict)


# ==================================================
# 3. VALIDATEUR
# ==================================================

class PredictionValidator:

    def validate(
        self,
        prediction,
        image_quality: dict | None = None,
        integrity: dict | None = None
    ) -> ValidationResult:

        reasons = []
        checks = {}

        confidence = float(prediction.confidence)
        predicted_class = prediction.predicted_class
        class_scores = prediction.class_scores or {}

        # ------------------------------------------
        # CRITERE 1 : NIVEAU DE CONFIANCE
        # ------------------------------------------

        confidence_valid = (
            isfinite(confidence) and 0.0 <= confidence <= 100.0
        )

        checks["confidence"] = {
            "value": confidence,
            "valid": confidence_valid,
            "status": "VALIDE" if confidence_valid else "INVALIDE"
        }

        if not confidence_valid:
            reasons.append(
                "Le niveau de confiance est invalide."
            )

        elif confidence < REVIEW_THRESHOLD:
            reasons.append(
                "Le niveau de confiance est inférieur à 50 %."
            )

        elif confidence < ACCEPTANCE_THRESHOLD:
            reasons.append(
                "Le niveau de confiance nécessite une révision."
            )

        else:
            reasons.append(
                "Le niveau de confiance est supérieur ou égal à 80 %."
            )

        # ------------------------------------------
        # CRITERE 2 : COHERENCE DE LA PREDICTION
        # ------------------------------------------

        prediction_coherent = None
        coherence_message = "Scores de classification non fournis."

        if class_scores:

            if not isinstance(class_scores, dict):
                prediction_coherent = False
                coherence_message = (
                    "Le format des scores de classification est invalide."
                )

            else:
                try:
                    normalized_scores = {
                        label: float(score)
                        for label, score in class_scores.items()
                    }

                    scores_valid = all(
                        isfinite(score) and 0.0 <= score <= 100.0
                        for score in normalized_scores.values()
                    )

                    if not scores_valid or predicted_class not in normalized_scores:
                        prediction_coherent = False
                        coherence_message = (
                            "Les scores sont invalides ou la classe prédite "
                            "est absente des scores."
                        )

                    else:
                        highest_class = max(
                            normalized_scores,
                            key=normalized_scores.get
                        )

                        predicted_score = normalized_scores[predicted_class]

                        prediction_coherent = (
                            highest_class == predicted_class
                            and isclose(
                                predicted_score,
                                confidence,
                                abs_tol=SCORE_TOLERANCE
                            )
                        )

                        if prediction_coherent:
                            coherence_message = (
                                "La classe prédite correspond au score "
                                "le plus élevé et au niveau de confiance."
                            )
                        else:
                            coherence_message = (
                                "Incohérence entre la classe prédite, "
                                "les scores et le niveau de confiance."
                            )

                except (TypeError, ValueError, OverflowError):
                    prediction_coherent = False
                    coherence_message = (
                        "Impossible de vérifier les scores de classification."
                    )

        checks["prediction_coherence"] = {
            "valid": prediction_coherent,
            "status": (
                "VERIFIEE" if prediction_coherent is True
                else "INCOHERENTE" if prediction_coherent is False
                else "NON_EVALUEE"
            ),
            "message": coherence_message
        }

        if prediction_coherent is False:
            reasons.append(coherence_message)

        # ------------------------------------------
        # CRITERE 3 : QUALITE DE L'IMAGE
        # ------------------------------------------

        quality_status = "NON_EVALUEE"
        quality_warnings = []
        image_unusable = False

        if image_quality is not None:

            quality_warnings = image_quality.get(
                "quality_warnings", []
            )

            quality_status = image_quality.get(
                "quality_status", "A_VERIFIER"
            )

            image_unusable = (
                image_quality.get("image_valid") is False
                or image_quality.get("is_usable") is False
            )

            if image_unusable:
                quality_status = "IMAGE_INUTILISABLE"

            elif quality_status == "A_VERIFIER" or quality_warnings:
                quality_status = "A_VERIFIER"

            else:
                quality_status = "NORMALE"

        checks["image_quality"] = {
            "status": quality_status,
            "warnings": quality_warnings,
            "valid": (
                False if image_unusable
                else True if quality_status == "NORMALE"
                else None
            )
        }

        if image_unusable:
            reasons.append(
                "L'image est signalée comme inutilisable."
            )

        elif quality_status == "A_VERIFIER":
            reasons.append(
                "La qualité technique de l'image nécessite une vérification."
            )

        elif quality_status == "NORMALE":
            reasons.append(
                "Les indicateurs techniques de qualité de l'image sont normaux."
            )

        # ------------------------------------------
        # CRITERE 4 : INTEGRITE DES ARTEFACTS
        # ------------------------------------------

        integrity_status = "NON_EVALUEE"
        integrity_valid = None
        tampering_detected = False

        if integrity is not None:

            # Accepter un AgentResponse Pydantic
            if hasattr(integrity, "model_dump"):
                integrity = integrity.model_dump()

            # Résultat de BlockchainAgent
            if isinstance(integrity, dict):

                if integrity.get("success") is False:
                    integrity_status = "VERIFICATION_INDISPONIBLE"

                else:
                    integrity_result = integrity.get(
                        "result", integrity
                    )

                    # Résultat d'une vérification globale
                    if integrity_result.get("all_integrity_valid") is True:
                        integrity_valid = True

                    # Résultats individuels de verify_case
                    individual_results = integrity_result.get(
                        "results", []
                    )

                    if individual_results:
                        individual_validity = []

                        for item in individual_results:

                            item_result = item.get("result", item)

                            item_status = item_result.get("status")

                            if item_status == "MODIFICATION_DETECTEE":
                                tampering_detected = True

                            elif item_status == "FICHIER_INDISPONIBLE":
                                individual_validity.append(None)

                            elif item_result.get("integrity_valid") is True:
                                individual_validity.append(True)

                            elif item_result.get("integrity_valid") is False:
                                tampering_detected = True

                            else:
                                individual_validity.append(None)

                        if tampering_detected:
                            integrity_valid = False

                        elif all(v is True for v in individual_validity):
                            integrity_valid = True

                        else:
                            integrity_valid = None

                    # Résultat d'une vérification individuelle
                    elif "integrity_valid" in integrity_result:

                        integrity_valid = integrity_result.get(
                            "integrity_valid"
                        )

                        tampering_detected = (
                            integrity_result.get("status")
                            == "MODIFICATION_DETECTEE"
                        )

                    if tampering_detected:
                        integrity_status = "MODIFICATION_DETECTEE"

                    elif integrity_valid is True:
                        integrity_status = "INTEGRITE_VERIFIEE"

                    else:
                        integrity_status = "VERIFICATION_INDISPONIBLE"

        checks["artifact_integrity"] = {
            "valid": integrity_valid,
            "status": integrity_status
        }

        if tampering_detected:
            reasons.append(
                "Une modification d'un artefact a été détectée."
            )

        elif integrity_status == "INTEGRITE_VERIFIEE":
            reasons.append(
                "L'intégrité des artefacts vérifiés est confirmée."
            )

        elif integrity_status == "VERIFICATION_INDISPONIBLE":
            reasons.append(
                "L'intégrité de certains artefacts n'a pas pu être vérifiée."
            )

        # ------------------------------------------
        # 5. DECISION FINALE
        # ------------------------------------------

        rejection_conditions = (
            not confidence_valid
            or confidence < REVIEW_THRESHOLD
            or prediction_coherent is False
            or image_unusable
            or tampering_detected
        )

        review_conditions = (
            confidence < ACCEPTANCE_THRESHOLD
            or quality_status in ("A_VERIFIER", "NON_EVALUEE")
            or integrity_status in (
                "VERIFICATION_INDISPONIBLE",
                "NON_EVALUEE"
            )
    or prediction_coherent is None
)
        if rejection_conditions:

            status = "Rejeté"
            is_valid = False

        elif review_conditions:

            status = "Révision requise"
            is_valid = False

        else:

            status = "Accepté"
            is_valid = True

        reasons.append(
            f"Décision finale : {status}."
        )

        return ValidationResult(
            status=status,
            is_valid=is_valid,
            confidence=confidence,
            reasons=reasons,
            checks=checks
        )
