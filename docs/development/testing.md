# Testing the plugin

Tests are written in 2 separate folders:

- `tests/unit`: testing code which is independent of QGIS API
- `tests/qgis`: testing code which depends on QGIS API

## Requirements

- QGIS 3.44 ou plus récent, QGIS 4 compris

```bash
python -m pip install -U -r requirements/testing.txt
```

## Run unit tests

```bash
# run all tests with PyTest and Coverage report
python -m pytest

# run only unit tests with pytest launcher (disabling pytest-qgis)
python -m pytest -p no:qgis tests/unit

# run only QGIS tests with pytest launcher
python -m pytest tests/qgis

# run a specific test module using standard unittest
python -m unittest tests.unit.test_plg_metadata

# run a specific test function using standard unittest
python -m unittest tests.unit.test_plg_metadata.TestPluginMetadata.test_version_semver
```

## Sous Windows, avec le Python de QGIS

Un module à la fois évite qu'un plantage masque les suivants. Sans écran (`offscreen`), dans PowerShell :

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
```

```powershell
& "C:\Program Files\QGIS 3.44.16\bin\python-qgis-ltr.bat" -m pytest tests/qgis/test_survey.py -o addopts=
```

Remplacez le chemin par `C:\Program Files\QGIS 4.4.0\bin\python-qgis.bat` pour QGIS 4 : **les deux sont à
passer**, des erreurs n'apparaissent que sous PyQt6.

- `test_pair_view.py`, `test_suggestion_trigger.py` et `test_translation.py` demandent que QGIS soit démarré avant
  la collecte (`qgis.testing.start_app()` puis `pytest.main`).
- Un `PermissionError` sur `user-history.db` à la sortie vient du dossier temporaire et ne compte pas.
- Supprimez `symbology-style.db` s'il apparaît à la racine.

## Essai dans un vrai QGIS

Les tests ne remplacent pas un essai à l'écran, avec un profil séparé pour ne rien changer au vôtre
(`qgis-ltr-bin.exe --profiles-path <dossier> --noversioncheck`) :

1. projet vide, onglet Relevé, **Commencer**, clic sur une rue : les couches naissent dans un système métrique ;
2. deux visées, choix du type, enregistrement de l'objet ;
3. une visée puis **Visible sur cette photo seulement** ;
4. **Annotations Panoramax**, **Charger les annotations** ;
5. étalonnage sur un passage piéton, ouverture du recalage ;
6. désactiver puis réactiver l'extension, fermer QGIS ;
7. vérifier le journal (onglets `Panoramax` et `Python`) : aucune erreur.
