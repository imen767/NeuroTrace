
from pathlib import Path
from uuid import uuid4

from neurotrace.agents.blockchain_agent import BlockchainAgent


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

MRI_IMAGE = (
    PROJECT_ROOT
    / "datasets_preprocessed"
    / "Testing"
    / "glioma"
    / "Te-gl_1.jpg"
)


# --------------------------------------------------
# TEST D'INTEGRATION :
# STOCKAGE -> SHA-256 -> POSTGRESQL -> FABRIC
# --------------------------------------------------

def test_blockchain_artifact_storage_and_verification():

    # 1. Vérifier que l'image existe
    assert MRI_IMAGE.is_file(), (
        f"Image introuvable : {MRI_IMAGE}"
    )

    # Identifiant unique pour éviter les conflits
    case_id = f"CASE_INT_BLOCKCHAIN_{uuid4().hex[:8].upper()}"

    blockchain_agent = BlockchainAgent()

    # 2. Enregistrer l'artefact
    registration_response = blockchain_agent.register_artifact(
        case_id=case_id,
        source_path=str(MRI_IMAGE.resolve()),
        artifact_type="image_original",
        category="original",
    )

    assert registration_response.success is True, (
        f"Échec enregistrement : {registration_response.error}"
    )

    artifact = registration_response.result

    print("\n========== ARTEFACT ENREGISTRE ==========")
    print(artifact)

    # 3. Vérifier les métadonnées
    assert artifact["case_id"] == case_id
    assert artifact["artifact_id"]
    assert artifact["artifact_type"] == "image_original"

    # Vérifier le SHA-256
    sha256 = artifact["sha256"]

    assert len(sha256) == 64
    assert all(c in "0123456789abcdefABCDEF" for c in sha256)

    print("\nSHA-256 :", sha256)

    # 4. Vérifier le stockage hors blockchain
    storage_reference = artifact["storage_reference"]

    assert storage_reference, (
        "Référence de stockage absente."
    )

    stored_file = Path(storage_reference)

    assert stored_file.is_file(), (
        f"Fichier non trouvé dans le stockage local : {stored_file}"
    )

    print("\nStockage local vérifié :", stored_file)

    # 5. Vérifier l'enregistrement sur Fabric
    assert artifact["blockchain_status"] == "registered", (
        f"Artefact non enregistré sur Fabric : "
        f"{artifact['blockchain_status']} - "
        f"{artifact['blockchain_message']}"
    )

    print("\nEnregistrement Hyperledger Fabric confirmé.")

    # 6. Vérifier l'intégrité de l'artefact
    verification_response = blockchain_agent.verify_artifact(
        artifact_id=artifact["artifact_id"]
    )

    assert verification_response.success is True, (
        f"Échec vérification : {verification_response.error}"
    )

    verification = verification_response.result

    print("\n========== VERIFICATION INTEGRITE ==========")
    print(verification)

    assert verification["integrity_valid"] is True
    assert verification["status"] == "INTEGRITE_VERIFIEE"

    # 7. Vérifier également la réponse de Fabric
    blockchain_verification = verification["blockchain_verification"]

    assert blockchain_verification is not None
    assert blockchain_verification["integrityValid"] is True

    print("\nTEST POSTGRESQL + SHA-256 + FABRIC REUSSI")
