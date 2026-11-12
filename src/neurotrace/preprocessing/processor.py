
"""
NeuroTrace - MRI Image Preprocessing

Responsabilités :
- Vérifier qu'une image est lisible et valide.
- Vérifier son format et ses dimensions.
- Évaluer sa qualité technique.
- Convertir l'image en RGB.
- Redimensionner l'image à 224 x 224.
- Enregistrer l'image préparée.
- Générer les métadonnées et les indicateurs de qualité.

Les indicateurs de qualité sont expérimentaux.
Ils ne constituent pas une validation médicale.
"""

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np

from PIL import Image, UnidentifiedImageError


# ==================================================
# 1. CONFIGURATION
# ==================================================

IMAGE_SIZE = (224, 224)

SUPPORTED_FORMATS = {
    ".jpg", ".jpeg", ".png",
    ".bmp", ".tif", ".tiff"
}

# Seuils techniques expérimentaux
MIN_CONTRAST = 10.0
MIN_SHARPNESS = 20.0
MIN_PIXEL_STD = 5.0


# ==================================================
# 2. RESULTAT DU PRETRAITEMENT
# ==================================================

@dataclass
class PreprocessingResult:
    success: bool
    input_path: str
    output_path: str | None
    operations: list[str]
    metadata: dict
    error: str | None = None
    metadata_path: str | None = None


# ==================================================
# 3. CLASSE PRINCIPALE
# ==================================================

class MRIImageProcessor:

    def __init__(self, image_size=IMAGE_SIZE):
        self.image_size = image_size

    # --------------------------------------------------
    # 3.1 VALIDATION DE L'IMAGE
    # --------------------------------------------------

    def validate_image(self, image_path: Path):

        if not image_path.exists():
            raise FileNotFoundError(
                f"Image introuvable : {image_path}"
            )

        if not image_path.is_file():
            raise ValueError(
                "Le chemin fourni ne correspond pas à un fichier."
            )

        if image_path.suffix.lower() not in SUPPORTED_FORMATS:
            raise ValueError(
                f"Format non supporté : {image_path.suffix}"
            )

        with Image.open(image_path) as image:
            image.verify()

        with Image.open(image_path) as image:
            width, height = image.size

            if width <= 0 or height <= 0:
                raise ValueError(
                    "Dimensions de l'image invalides."
                )

        return width, height

    # --------------------------------------------------
    # 3.2 EVALUATION DE LA QUALITE
    # --------------------------------------------------

    def evaluate_image_quality(self, image: Image.Image) -> dict:
        """
        Calcule des indicateurs techniques sur l'image originale.

        Ces mesures sont des heuristiques et ne garantissent
        pas la qualité médicale d'une image IRM.
        """

        grayscale = np.asarray(
            image.convert("L"),
            dtype=np.uint8
        )

        # Luminosité moyenne
        brightness = float(np.mean(grayscale))

        # Contraste : écart-type des niveaux de gris
        contrast = float(np.std(grayscale))

        # Netteté : variance du Laplacien
        laplacian = cv2.Laplacian(
            grayscale,
            cv2.CV_64F
        )

        sharpness = float(laplacian.var())

        # Uniformité de l'image
        pixel_std = float(np.std(grayscale))

        warnings = []

        if contrast < MIN_CONTRAST:
            warnings.append(
                "Contraste faible : image potentiellement difficile à analyser."
            )

        if sharpness < MIN_SHARPNESS:
            warnings.append(
                "Netteté faible : image potentiellement floue."
            )

        if pixel_std < MIN_PIXEL_STD:
            warnings.append(
                "Image presque uniforme : vérifier son contenu."
            )

        return {
            "brightness_mean": round(brightness, 2),
            "contrast_std": round(contrast, 2),
            "sharpness_laplacian": round(sharpness, 2),
            "pixel_std": round(pixel_std, 2),
            "quality_warnings": warnings,
            "quality_status": (
                "A_VERIFIER" if warnings else "INDICATEURS_NORMAUX"
            ),
            "evaluation_method": "Heuristiques techniques expérimentales"
        }

    # --------------------------------------------------
    # 3.3 PRETRAITEMENT
    # --------------------------------------------------

    def process_image(
        self,
        input_path: str,
        output_path: str
    ) -> PreprocessingResult:

        input_path = Path(input_path)
        output_path = Path(output_path)

        operations = []

        try:

            # ETAPE 1 : VALIDATION

            original_width, original_height = (
                self.validate_image(input_path)
            )

            operations.append("Validation de l'image")

            # ETAPE 2 : CHARGEMENT

            with Image.open(input_path) as original_image:

                original_format = original_image.format
                original_mode = original_image.mode

                # ETAPE 3 : EVALUATION DE LA QUALITE

                quality = self.evaluate_image_quality(
                    original_image
                )

                operations.append(
                    "Evaluation technique de la qualité de l'image"
                )

                # ETAPE 4 : CONVERSION RGB

                image = original_image.convert("RGB")

                operations.append(
                    "Conversion du format couleur en RGB"
                )

                # ETAPE 5 : REDIMENSIONNEMENT

                image = image.resize(
                    self.image_size,
                    Image.Resampling.BILINEAR
                )

                operations.append(
                    f"Redimensionnement en "
                    f"{self.image_size[0]}x{self.image_size[1]}"
                )

                # ETAPE 6 : ENREGISTREMENT

                output_path.parent.mkdir(
                    parents=True,
                    exist_ok=True
                )

                image.save(
                    output_path,
                    format="PNG"
                )

                operations.append(
                    "Enregistrement de l'image prétraitée en PNG"
                )

            # ETAPE 7 : METADONNEES

            metadata = {
                "original_filename": input_path.name,
                "original_format": original_format,
                "original_color_mode": original_mode,
                "original_width": original_width,
                "original_height": original_height,
                "processed_width": self.image_size[0],
                "processed_height": self.image_size[1],
                "processed_color_mode": "RGB",
                "operations": operations,
                "quality": quality,
                "processing_date": datetime.now(
                    timezone.utc
                ).isoformat()
            }

            metadata_path = output_path.with_suffix(".json")

            metadata_path.parent.mkdir(
                parents=True,
                exist_ok=True
            )

            with open(
                metadata_path,
                "w",
                encoding="utf-8"
            ) as file:

                json.dump(
                    metadata,
                    file,
                    indent=4,
                    ensure_ascii=False
                )

            # ETAPE 8 : RESULTAT

            return PreprocessingResult(
                success=True,
                input_path=str(input_path),
                output_path=str(output_path),
                operations=operations,
                metadata=metadata,
                error=None,
                metadata_path=str(metadata_path)
            )

        except (
            FileNotFoundError,
            ValueError,
            UnidentifiedImageError,
            OSError
        ) as error:

            return PreprocessingResult(
                success=False,
                input_path=str(input_path),
                output_path=None,
                operations=operations,
                metadata={},
                error=str(error),
                metadata_path=None
            )
