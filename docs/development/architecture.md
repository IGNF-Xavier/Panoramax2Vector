# Architecture

## Vue d'ensemble

L'extension ajoute à la visionneuse Panoramax officielle la saisie d'objets depuis les photos. Elle n'a aucune
dépendance Python hors de celles de QGIS. Un seul panneau ancré sous la carte, sans fenêtre modale.

```text
clic carte / photo
      |
panoramax_map_tool ---- service/api_client ---------> instance Panoramax (STAC)
      |
panoramax_widget (deux photos, onglets)
      |
digitizing_controller ---- logic/digitizing (état de la saisie)
      |        |
      |        +---- objects_flow (annotations), position_fix_flow (recalage)
      |
processing/runner ---- processing/*.py ---- logic/* ---- service/altimetry, geocoding
      |
couches QGIS (GeoPackage)
```

## Organisation du code

| Dossier | Rôle | Règle |
| :-- | :-- | :-- |
| `panoramax2vector/gui` | Widgets et enchaînement | Aucun calcul géométrique : il est demandé à `logic` ou à un traitement |
| `panoramax2vector/logic` | Calculs, modèles de données, état de la saisie | Testable sans interface |
| `panoramax2vector/processing` | Algorithmes de la boîte à outils | L'interface lance ces mêmes classes |
| `panoramax2vector/service` | Réseau : Panoramax, altimétrie, géocodage | Un échec ne bloque pas la saisie |
| `panoramax2vector/model` | Photo, séquence, instance | Objets de valeur |
| `panoramax2vector/toolbelt` | Réglages, journal, traductions | |
| `panoramax2vector/resources` | Modèles de données, objectifs, styles, traductions | Données, pas de code |

### Composants principaux

| Module | Rôle |
| :-- | :-- |
| `plugin_main.py` | Actions, panneaux, fournisseur Processing ; libère tout dans `unload` |
| `gui/panoramax_map_tool.py` | Outil carte, chargement et cache des photos |
| `gui/panoramax_widget.py` | Les deux photos, la bande de guidage, les repères |
| `gui/digitizing_controller.py` | Relie photos, panneau et couches ; le plus gros module |
| `logic/digitizing.py` | Machine à états : visées, sommets, hauteur |
| `logic/photogrammetry.py` | Intersection de visées, précision, prise de vue conseillée |
| `logic/data_model.py`, `logic/model_layers.py` | Lecture d'un modèle JSON, création des couches et formulaires |
| `logic/capture_layers.py`, `logic/catalogue.py` | Quelles couches reçoivent des objets, et quels types elles proposent |
| `logic/detected.py` | Objets reconstruits à partir des cadres publiés avec les photos |
| `logic/shapes.py` | Quatrième coin d'une surface |
| `logic/position_fix.py`, `logic/campaigns.py` | Recalage et réglages par campagne |
| `logic/lens.py` | Modèles d'objectif (format OpenSfM, images étirées) |

## Traitements

Déclarés dans `processing/provider.py`, lancés depuis l'interface par `processing/runner.py` :

- `run_algorithm` : immédiat, pour un calcul court sur des données en mémoire ;
- `start_algorithm` : en tâche de fond (`QgsProcessingAlgRunnerTask`), pour ce qui attend le réseau ou parcourt
  beaucoup d'entités. Les paramètres et le contexte sont gardés jusqu'à la fin de la tâche.

Règle de fil d'exécution : **une couche se lit dans `prepareAlgorithm`** (fil principal), pas dans
`processAlgorithm` (fil de la tâche). La lire depuis la tâche peut faire tomber QGIS si la couche est retirée
pendant le calcul.

`panoramax2vector:compare_positions` n'est proposé que dans la boîte à outils.

## Flux d'une saisie

1. Clic sur la carte : la photo est demandée sans bloquer (`ApiClient.request_*`).
2. Clic dans la photo : la position du pixel devient un azimut et un site (objectif, inclinaison, cap).
3. Les altitudes nécessaires sont lues en tâche de fond puis gardées en mémoire.
4. `panoramax2vector:locate_from_aims` calcule la position et la précision.
5. Le type choisi désigne la couche ; l'adresse est lue en tâche de fond.
6. L'objet est ajouté à la couche en édition. **L'extension n'enregistre jamais la couche** à la place de
   l'utilisateur.

## Choix structurants

| Choix | Raison |
| :-- | :-- |
| Couches créées à la première photo quand la carte ne situe rien | Le centre d'une vue mondiale donnait une zone UTM fausse |
| Jamais de couche de saisie en Web Mercator | Longueurs et surfaces y sont fausses (environ +50 % et ×2,3 en France) |
| Modèles de données en JSON | Faire évoluer PCRS 2.0 ou ajouter un métier sans toucher au code |
| Visées gardées avec l'objet (`visees`) | Recalculer après un étalonnage ou un calage de cap |
| Traductions lues dans le `.ts` si le `.qm` manque | Fonctionne depuis les sources, sans compilation |

## Points d'extension

- **Nouveau modèle de données** : un JSON dans l'onglet Modèles ; pour un modèle fourni, `resources/models`.
- **Nouveau traitement** : classe dans `processing`, ajout dans `provider.py`, et dans `ALGORITHMS` de `runner.py`
  si l'interface le lance.
- **Nouvel objectif** : `cameras.json` par `panoramax2vector:import_lens`, ou `resources/lenses`.
- **Nouveau modèle d'altitude** : `RESOURCES` dans `service/altimetry.py`.

## Compatibilité QGIS 3 et 4

Le même code sert PyQt5 et PyQt6 :

- importer depuis `qgis.PyQt`, jamais depuis `PyQt5` ;
- écrire les énumérations en entier (`Qt.AlignmentFlag.AlignLeft`) ;
- `Qt.Alignment()` et `Qt.mightBeRichText` n'existent pas sous PyQt6 ;
- sous PyQt6, une exception non rattrapée dans une méthode surchargée de Qt **arrête le processus**.
  `tests/conftest.py` la transforme en échec de test.

## Limites techniques

- `digitizing_controller.py` concentre beaucoup de responsabilités ; `objects_flow.py` et `position_fix_flow.py`
  montrent comment en sortir un parcours complet.
- L'altimétrie, le géocodage et la lecture STAC gardent des requêtes bloquantes, appelées depuis des tâches de fond
  ou après mise en mémoire ; une donnée absente du cache peut encore faire attendre l'interface jusqu'à
  l'expiration de la requête.
- La recherche des annotations est limitée à une emprise de 1,5 km de large.

Les limites d'usage sont décrites sur la
[page des limites connues](https://ignf-xavier.github.io/Panoramax2Vector/limites.html).
