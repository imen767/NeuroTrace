
from types import SimpleNamespace

from src.neurotrace.validation.validator import PredictionValidator


def create_prediction(confidence):
    remaining_score = 100 - confidence
    other_score = remaining_score / 3

    return SimpleNamespace(
        confidence=confidence,
        predicted_class="glioma",
        class_scores={
            "glioma": confidence,
            "meningioma": other_score,
            "notumor": other_score,
            "pituitary": other_score
        },
        model_id="test-model"
    )



def validate_prediction(prediction):
    validator = PredictionValidator()

    return validator.validate(
        prediction,
        image_quality={
            "quality_status": "NORMALE",
            "quality_warnings": [],
            "image_valid": True,
            "is_usable": True
        },
        integrity={
            "success": True,
            "result": {
                "all_integrity_valid": True,
                "results": []
            }
        }
    )


def test_prediction_accepted():
    prediction = create_prediction(90.63)

    result = validate_prediction(prediction)

    print("\nSTATUT :", result.status)
    print("RAISONS :", result.reasons)
    print("CONTROLES :", result.checks)

    assert result.status == "Accepté"
    assert result.is_valid is True


def test_prediction_requires_review():
    prediction = create_prediction(65.0)

    result = validate_prediction(prediction)

    assert result.status == "Révision requise"
    assert result.is_valid is False


def test_prediction_rejected():
    prediction = create_prediction(35.0)

    result = validate_prediction(prediction)

    assert result.status == "Rejeté"
    assert result.is_valid is False
