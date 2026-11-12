
"""
Tests unitaires du PredictionValidator.

Vérifie :
- Le niveau de confiance.
- La cohérence des prédictions.
- La qualité de l'image.
- L'intégrité des artefacts.
- La décision finale.
"""

from types import SimpleNamespace

from neurotrace.validation.validator import PredictionValidator


def create_prediction(confidence=85.0, class_scores=None):
    """Crée une prédiction fictive cohérente pour les tests."""

    if class_scores is None:
        remaining_score = 100.0 - confidence
        other_score = remaining_score / 3

        class_scores = {
            "glioma": confidence,
            "meningioma": other_score,
            "notumor": other_score,
            "pituitary": other_score
        }

    return SimpleNamespace(
        predicted_class="glioma",
        confidence=confidence,
        class_scores=class_scores,
        model_id="test-model"
    )

    return SimpleNamespace(
        predicted_class="glioma",
        confidence=confidence,
        class_scores=class_scores,
        model_id="test-model"
    )


def create_good_quality():
    return {
        "quality_status": "INDICATEURS_NORMAUX",
        "quality_warnings": []
    }


def create_valid_integrity():
    return {
        "success": True,
        "result": {
            "all_integrity_valid": True,
            "results": []
        }
    }


def test_prediction_accepted():

    validator = PredictionValidator()

    result = validator.validate(
        prediction=create_prediction(85.0),
        image_quality=create_good_quality(),
        integrity=create_valid_integrity()
    )

    assert result.status == "Accepté"
    assert result.is_valid is True


def test_prediction_requires_review():

    validator = PredictionValidator()

    result = validator.validate(
        prediction=create_prediction(70.0),
        image_quality=create_good_quality(),
        integrity=create_valid_integrity()
    )

    assert result.status == "Révision requise"
    assert result.is_valid is False


def test_prediction_rejected_low_confidence():

    validator = PredictionValidator()

    result = validator.validate(
        prediction=create_prediction(40.0),
        image_quality=create_good_quality(),
        integrity=create_valid_integrity()
    )

    assert result.status == "Rejeté"
    assert result.is_valid is False


def test_image_quality_requires_review():

    validator = PredictionValidator()

    image_quality = {
        "quality_status": "A_VERIFIER",
        "quality_warnings": ["Image potentiellement floue"]
    }

    result = validator.validate(
        prediction=create_prediction(90.0),
        image_quality=image_quality,
        integrity=create_valid_integrity()
    )

    assert result.status == "Révision requise"
    assert result.checks["image_quality"]["status"] == "A_VERIFIER"


def test_unusable_image_rejected():

    validator = PredictionValidator()

    image_quality = {
        "image_valid": False,
        "quality_status": "A_VERIFIER",
        "quality_warnings": ["Image inutilisable"]
    }

    result = validator.validate(
        prediction=create_prediction(90.0),
        image_quality=image_quality,
        integrity=create_valid_integrity()
    )

    assert result.status == "Rejeté"
    assert result.checks["image_quality"]["status"] == "IMAGE_INUTILISABLE"


def test_incoherent_prediction_rejected():

    validator = PredictionValidator()

    incoherent_scores = {
        "glioma": 60.0,
        "meningioma": 85.0,
        "notumor": 5.0,
        "pituitary": 5.0
    }

    result = validator.validate(
        prediction=create_prediction(
            confidence=85.0,
            class_scores=incoherent_scores
        ),
        image_quality=create_good_quality(),
        integrity=create_valid_integrity()
    )

    assert result.status == "Rejeté"
    assert result.checks["prediction_coherence"]["status"] == "INCOHERENTE"


def test_integrity_unavailable_requires_review():

    validator = PredictionValidator()

    result = validator.validate(
        prediction=create_prediction(90.0),
        image_quality=create_good_quality(),
        integrity={"success": False}
    )

    assert result.status == "Révision requise"
    assert result.checks["artifact_integrity"]["status"] == "VERIFICATION_INDISPONIBLE"


def test_tampering_detected_rejected():

    validator = PredictionValidator()

    tampered_integrity = {
        "success": True,
        "result": {
            "integrity_valid": False,
            "status": "MODIFICATION_DETECTEE"
        }
    }

    result = validator.validate(
        prediction=create_prediction(90.0),
        image_quality=create_good_quality(),
        integrity=tampered_integrity
    )

    assert result.status == "Rejeté"
    assert result.checks["artifact_integrity"]["status"] == "MODIFICATION_DETECTEE"


def test_missing_quality_and_integrity_requires_review():

    validator = PredictionValidator()

    result = validator.validate(
        prediction=create_prediction(95.0),
        image_quality=None,
        integrity=None
    )

    assert result.status == "Révision requise"
    assert result.checks["image_quality"]["status"] == "NON_EVALUEE"
    assert result.checks["artifact_integrity"]["status"] == "NON_EVALUEE"
