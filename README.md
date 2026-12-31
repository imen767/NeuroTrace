# NeuroTrace

Pour la présentation, ouvrir [NeuroTrace_Final.ipynb](NeuroTrace_Final.ipynb). Les deux autres notebooks sont des versions de travail. Les résultats sont intégrés au notebook final. Les données d’entraînement, les poids, les secrets et la base locale sont exclus du dépôt.

## Équipe du projet

| Membre | Profil GitHub |
| --- | --- |
| Imen Abdelmoula | [@imen767](https://github.com/imen767) |
| Farah Abdelhedi | [@farahabdelhedi](https://github.com/farahabdelhedi) |
| Mariem Ammar | [@mariemammar1](https://github.com/mariemammar1) |
| Meryem Ammar | [@meryemammar-svg](https://github.com/meryemammar-svg) |

L’historique reprend les huit commits du [dépôt d’origine](https://github.com/mariemammar1/Neuro_trace), avec leurs auteurs et leurs dates. La base SQLite locale a été retirée de ces révisions.

## Configuration avant le démarrage de l’API

Les routes métier exigent désormais une identité HTTP Basic. Sans configuration, elles renvoient 503. Dans le terminal PowerShell qui lancera le serveur, créer par exemple un secret individuel temporaire et le conserver pour la connexion.

```powershell
$secret = python -c "import secrets; print(secrets.token_urlsafe(32))"
$env:NEUROTRACE_USERS = @{ alice = $secret } | ConvertTo-Json -Compress
```

Utiliser alice et la valeur de `$secret` comme identifiants. Pour plusieurs utilisateurs, ajouter une entrée par compte au JSON avec un secret distinct d’au moins 16 caractères. Conserver ces secrets hors du dépôt. Utiliser HTTPS hors de la machine locale. Tous les comptes ont les mêmes droits. Pour une démo locale sur données fictives uniquement, laisser NEUROTRACE_USERS absent et définir `$env:NEUROTRACE_DEMO = "1"`. Les opérations seront alors anonymes.

## Traçabilité des images et des versions

- Chaque enregistrement d’artefact tente une transaction RegisterArtifact. Un parcours produisant sept artefacts tente donc sept transactions. Le service d’ordre Fabric constitue les blocs selon la configuration du canal (BatchSize et BatchTimeout). Un bloc peut contenir plusieurs dossiers et un dossier peut traverser plusieurs blocs. Le case_id sert à retrouver les artefacts. Les seuils effectifs dépendent du réseau déployé.
- SHA-256 couvre tous les octets du fichier stocké, en lectures de 4 096 octets, y compris le dernier morceau incomplet. Le résultat de 256 bits (32 octets) est représenté par 64 caractères hexadécimaux. Original et image prétraitée ont chacun leur empreinte. Un réencodage peut la changer même si l’image semble identique.
- Consulter les nœuds de `GET /cases/{case_id}/provenance`. Chaque enregistrement crée un fichier distinct et une ligne SQL avec date, empreinte et audit. Le champ actor identifie le compte ou le service local. previous_id pointe vers la dernière version visible du même type dans ce dossier au moment de l’écriture. parent_artifact_id décrit la dérivation entre artefacts. Deux écritures concurrentes peuvent partager le même prédécesseur.
- Le contrat neurotrace-audit conserve chaque nouvelle version confirmée. Les anciens enregistrements sans audit restent sans attribution. Une modification directe sur disque peut être détectée par comparaison des empreintes, sans identifier son auteur.

### Déployer l’audit Fabric

1. Sur le réseau de test Fabric, vérifier que le canal neurotracechannel possède déjà le chaincode neurotrace et la transaction NeuroTraceContract:RegisterArtifact acceptant le JSON d’origine. Installer les deux contrats sur les pairs qui endossent la transaction. Depuis le dossier test-network, adapter le chemin puis exécuter

   ```bash
   ./network.sh deployCC -c neurotracechannel -ccn neurotrace-audit -ccp /chemin/Neuro_trace/src/neurotrace/blockchain/audit -ccl javascript
   ```

2. Définir FABRIC_TEST_NETWORK sur le chemin absolu de test-network côté passerelle. Le contrat attend le certificat User1@org1.example.com de Org1MSP. Adapter la vérification du certificat avant déploiement si le réseau utilise une autre identité.
3. Générer un secret avec `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Configurer la même valeur dans FABRIC_GATEWAY_TOKEN pour le serveur Node et FastAPI puis redémarrer les deux. Réserver le port 3001 au backend sur un réseau privé et protéger le transport. Les lectures directes de la passerelle restent accessibles. Restreindre aussi les appels directs au contrat principal pour empêcher le contournement du journal.
4. Créer deux versions du même type dans le même dossier avec deux comptes. Dans Blockchain, ouvrir l’historique de la dernière version ou appeler `GET /cases/{case_id}/artifacts/{artifact_id}/history`. Le champ history contient l’historique natif de cette clé. Le tableau versions remonte de la version sélectionnée vers les précédentes jusqu’à la première entrée sans audit.

Chaque transaction appelle le contrat existant sur le même canal et écrit l’audit. Vérifier audit.actor (compte déclaré par l’API), audit.action, artifactType, sha256, audit.previous_sha256, timestamp (création applicative), proposedAt (heure de proposition Fabric), txId et signer (certificat de la passerelle). Le compte utilisateur ne signe pas individuellement. Utiliser des identifiants pseudonymes et éviter les données personnelles dans les noms de fichiers.

Un statut pending indique une absence de confirmation. Vérifier le registre avant toute nouvelle soumission. Les versions manquantes doivent être réconciliées dans l’ordre, sans reprise automatique. Un previous_id absent du registre au début du journal peut désigner une version SQL antérieure au déploiement. Son empreinte est alors déclarative.

## Assistant documentaire facultatif

Depuis /docs, appeler `POST /assistant` avec `{"question":"Combien de transactions par bloc Fabric ?"}`. Via le serveur frontend, utiliser `/api/assistant`. La recherche lexicale sélectionne au plus deux extraits du guide intégré dans src/neurotrace/assistant.py. Les sources indiquent les modules associés. Mettre les extraits à jour avec le code.

Pour activer la génération augmentée par recherche (RAG), installer localement le modèle avec `ollama pull qwen2.5:3b`, démarrer Ollama sur le port 11434 et définir `$env:NEUROTRACE_RAG = "1"` avant de lancer l’API. Ce modèle multilingue de petite taille a été choisi pour expliquer en français de courts extraits sur une machine locale. Ses performances sur ce projet restent à évaluer. En cas d’indisponibilité, le mode extraits reste utilisable.

Seuls la question et les extraits sont transmis au modèle local. Ne saisir aucune donnée patient. Vérifier les réponses générées dans les modules cités. ResNet50 assure la classification IRM indépendamment de cet assistant technique.

**Détection et traçabilité sécurisée des tumeurs cérébrales par Intelligence Artificielle et Blockchain**

NeuroTrace est un prototype pédagogique qui combine l'intelligence artificielle et la blockchain pour analyser des images IRM cérébrales et assurer la traçabilité des différentes étapes du traitement.

Le projet utilise un modèle ResNet50 pour classifier les images IRM en quatre catégories :
- Glioma
- Meningioma
- No Tumor
- Pituitary

## Objectifs

- Prétraiter les images IRM cérébrales.
- Effectuer une classification à l'aide d'un modèle d'intelligence artificielle.
- Évaluer le niveau de confiance de la prédiction.
- Valider les résultats selon des règles définies.
- Générer une explication visuelle avec Grad-CAM.
- Assurer progressivement la traçabilité et l'intégrité des artefacts grâce à SHA-256 et Hyperledger Fabric.

## Fonctionnalités développées

| Module | Description | État |
|---|---|---|
| Prétraitement | Validation, conversion RGB et redimensionnement des images | Développé |
| Intelligence artificielle | Intégration du modèle ResNet50 à quatre classes | Développé |
| Prédiction | Classe prédite et scores de confiance | Développé |
| Validation | Accepté, Révision requise ou Rejeté selon la confiance | Première version |
| Explicabilité | Génération de visualisations Grad-CAM | Développé |
| Sécurité SHA-256 | Hachage et vérification de l'intégrité | À développer |
| Blockchain | Traçabilité avec Hyperledger Fabric | À développer |
| Interface utilisateur | Interface de consultation et de démonstration | À développer |

## Architecture du projet

```text
NeuroTrace_AI/
├── config/
├── data/
├── datasets/
├── models/
├── scripts/
├── src/
│   └── neurotrace/
│       ├── preprocessing/
│       ├── ai/
│       ├── validation/
│       ├── explainability/
│       ├── storage/
│       ├── security/
│       ├── blockchain/
│       ├── agents/
│       └── pipeline/
├── tests/
├── artifacts/
├── docs/
├── requirements.txt
└── README.md
```

## Technologies utilisées

- Python 3.11
- PyTorch et Torchvision
- ResNet50
- Hugging Face Hub
- Pillow et OpenCV
- Grad-CAM
- Pytest

## Installation

### 1. Cloner le dépôt

```bash
git clone https://github.com/imen767/NeuroTrace.git
cd NeuroTrace
```

### 2. Créer un environnement virtuel

```bash
python -m venv venv
```

Sous Windows PowerShell :

```powershell
.\venv\Scripts\Activate.ps1
```

### 3. Installer les dépendances

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Télécharger le modèle

Le modèle ResNet50 est téléchargé depuis Hugging Face lors de son premier chargement.

Dépôt du modèle :  
https://huggingface.co/Abuzaid01/brain-tumor-resnet50-classifier

Une connexion Internet est donc nécessaire lors du premier téléchargement.

## Tests

Depuis la racine du projet, exécuter :

```bash
python -m pytest tests/ -v
```

Les tests vérifient notamment le prétraitement, la prédiction, la validation et la génération Grad-CAM.

## Données

Les jeux de données IRM ne sont pas inclus dans le dépôt GitHub. Chaque membre de l'équipe doit obtenir le jeu de données utilisé pour le projet et le placer dans la structure attendue par les scripts.

## Limites du projet

NeuroTrace est un prototype pédagogique. Il ne constitue pas un dispositif médical certifié et ne doit pas être utilisé pour établir un diagnostic clinique autonome.

Les prédictions et les visualisations Grad-CAM sont expérimentales et ne remplacent pas l'interprétation d'un professionnel de santé.

## Équipe

Projet réalisé dans le cadre d'un projet académique.


