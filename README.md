# Panoramax - extension QGIS avec saisie d'objets dans les images

Consultez les vues immersives [Panoramax](https://panoramax.fr) dans QGIS et saisissez les objets qu'elles montrent : visez un objet sur deux prises de vue (ou une seule, à son pied), l'extension calcule sa position et son altitude, puis ouvre le formulaire de votre couche.

Version dérivée de [l'extension Panoramax officielle](https://gitlab.com/panoramax/clients/qgis-plugin), à laquelle elle ajoute la saisie d'objets.

**[Documentation, tutoriels et vidéos](https://ignf-xavier.github.io/qgis_panoramax/)** · **[Méthodes et calculs](https://ignf-xavier.github.io/qgis_panoramax/methodes.html)**

![Un arceau vélos saisi depuis une photo de rue : visée dans la photo, point calculé sur la carte, fiche préremplie](docs/img/apercu.jpg)

<sub>Photos : Panoramax, tdelmas, licence etalab-2.0. Orthophoto : IGN.</sub>

> ⚠️ **Prototype expérimental.** La précision absolue est limitée par le GNSS des images et le cap doit souvent être calé à la main. Lisez les [limites connues](#limites-connues) avant d'exploiter les résultats. Retours et corrections bienvenus dans les [tickets](https://github.com/IGNF-Xavier/qgis_panoramax/issues).

## Installation

1. Téléchargez le zip depuis la [page des versions publiées](https://github.com/IGNF-Xavier/qgis_panoramax/releases).
2. Dans QGIS : **Extensions → Installer/Gérer les extensions → Installer depuis un ZIP**.
3. Redémarrez QGIS si une version précédente était chargée.

Fonctionne avec QGIS 3.28 ou plus récent, QGIS 4 compris. Rien d'autre à installer : au premier usage, un écran de prise en main dit ce qui est prêt (couches, fond BD ORTHO, services, Traitement) et le complète.

## Consulter les images

Activez la visionneuse dans la barre d'outils, puis cliquez sur la carte : l'image la plus proche s'ouvre **sous la carte**, avec la suivante à côté. Les flèches décalent les deux d'un cran.

| Geste | Effet |
| :-- | :-- |
| Glisser | Tourner la vue |
| Molette, `+`, `-` | Zoomer |
| `←` `→` | Image précédente ou suivante |
| `Échap` / `Entrée` / `Retour arrière` | Annuler la visée / terminer l'objet / supprimer le dernier sommet |

La liste déroulante de la barre d'outils choisit l'instance Panoramax. Par défaut, le **méta-catalogue** interroge toutes les instances publiques. **Choisir une instance Panoramax…** détaille chaque serveur et permet d'ajouter une instance privée. Changer d'instance abandonne la saisie en cours.

## Saisir des objets

Une seule image ne donne pas la distance d'un objet. Deux façons de l'obtenir : **deux visées** depuis deux endroits, ou **une visée au pied** de l'objet, croisée avec le terrain.

1. Affichez une image, puis cliquez sur **Saisir des objets depuis les photos**.
2. Choisissez la **couche cible**, ou créez des couches prêtes à l'emploi (voir ci-dessous). L'édition s'active seule.
3. Cliquez sur **Nouvel objet**, puis sur l'objet dans une image.
4. Visez le même point sur l'autre image : un repère jaune « attendu ici » et une bande orange graduée indiquent où chercher.
5. **Point** : la fiche s'ouvre à côté des photos dès que la position est fiable. **Ligne ou surface** : visez chaque sommet, puis **Terminer et remplir le formulaire**.
6. **Enregistrer l'objet** l'ajoute à la couche ; le suivant se saisit aussitôt.

L'extension n'enregistre pas la couche : sauvegardez vos modifications vous-même.

### Choisir la deuxième prise de vue

L'image suivante convient souvent. Sinon, après la première visée, des **carrés verts** signalent sur la carte jusqu'à 8 prises de vue bien placées, pour un objet situé entre 5 et 30 m de la trajectoire. Le bouton **Voir une vue conseillée** les affiche l'une après l'autre dans la seconde vue. Le choix est purement géométrique : un mur, un véhicule ou un arbre peut masquer l'objet.

### Visée unique

Cochez **Visée unique** et indiquez la **hauteur de la caméra** : un clic au pied de l'objet suffit. À réserver aux objets posés au sol, à moins de 15 m.

### Hauteur de caméra, par campagne

La distance en visée unique est proportionnelle à cette hauteur. Elle vaut pour une **campagne** (un appareil, un auteur, un jour) : à chaque nouvelle campagne sans valeur saisie ni publiée dans les métadonnées, l'extension propose de l'**étalonner**, au choix ou en combinant :

- **sur un passage piéton** : les bandes font 0,50 m de large, trois clics par bande ;
- **sur un objet de hauteur connue**, mesuré au mètre : un clic au pied, un clic au sommet.

La valeur étalonnée reste une proposition : saisissez la vôtre dans **Hauteur de caméra**, puis revenez à la mesure d'un clic si besoin.

Chaque objet porte son code de `campagne` et la hauteur utilisée ; le GeoPackage reçoit une table **Campagnes photos** (date, auteur, appareil, licence, hauteur, son origine et ses repères, correction de cap).

### Options utiles

| Besoin | Commande |
| :-- | :-- |
| Comparer avec une image éloignée ou d'une autre séquence | **Épingler cette photo** la fige dans la seconde vue ; l'autre reste libre. |
| Contrôler un point | Dans la fiche, **Viser encore le même objet**, autant de fois que voulu : avec trois visées ou plus, un désaccord révèle une visée fausse. **Retirer la dernière visée** revient en arrière. |
| Exiger ce contrôle | **Trois visées par point (contrôle)**, dans les options. |
| Mesurer une hauteur | Dans la fiche, **Mesurer la hauteur**, puis un clic au sommet de l'objet. Le point reste au pied. |
| Inscrire la hauteur dans le Z | Cochez **Mesurer la hauteur** avant la saisie : le Z devient celui du sommet. |
| Obtenir un Z absolu | **Altitude du terrain IGN** (France, activée par défaut) ou votre raster d'altitude. |
| Tracer l'origine de la mesure | **Champ source** reçoit l'instance, les images utilisées et leur date. |

> L'altitude IGN et l'adresse envoient les positions à `data.geopf.fr`. Décochez **Altitude du terrain IGN** et **Adresse et commune (IGN)** pour l'éviter.

## Couches prêtes à l'emploi

**Créer les couches de saisie** écrit dans un GeoPackage les couches d'un modèle, avec leurs listes de choix, symboles et formulaires :

| Modèle | Contenu |
| :-- | :-- |
| **Mobilier urbain** | 10 couches : mobilier, éclairage, arbres, obstacles d'accessibilité, barrières, passages piétons, stationnement, espaces verts, affleurants, murs. |
| **PCRS 2.0** | 17 couches des classes du [standard CNIG](https://github.com/cnigfr/PCRS), avec les codes du schéma. |
| **Depuis un fichier** | Votre propre modèle JSON. |

La fiche est préremplie : adresse, code postal, code INSEE et commune (Géoplateforme), précision, méthode, date et lien vers la photo.

Relancée sur un fichier existant, la création **ajoute ce qui manque et ne supprime rien**.

> Le modèle PCRS reprend le vocabulaire du standard, pas son format d'échange (GML). Avec une précision métrique, les données **ne sont pas livrables comme PCRS**, qui exige un levé centimétrique.

### Adapter un modèle

**Importer ou modifier des modèles** permet d'importer, d'exporter, de dupliquer et d'éditer un modèle (couches, champs, listes) sans écrire de JSON. Les modèles fournis restent intacts. Une nouvelle version d'un standard se traite de la même façon, sans toucher au code.

## Traitements

Disponibles dans la boîte à outils, groupe **Panoramax**, et utilisables dans le modeleur :

| Traitement | Rôle |
| :-- | :-- |
| `panoramax:create_layers` | Créer les couches d'un modèle. |
| `panoramax:locate_from_aims` | Positionner des objets à partir d'une couche de visées (azimut, site), avec leur hauteur. |
| `panoramax:geocode` | Ajouter adresse et commune à une couche existante. |
| `panoramax:calibrate_camera_height` | Calculer la hauteur de caméra à partir d'une dimension connue : largeur au sol ou hauteur d'un objet. |
| `panoramax:register_campaign` | Enregistrer une campagne de photos dans un GeoPackage. |

La fenêtre de saisie lance ces mêmes traitements.

## Caler le cap

Panoramax publie la direction du **véhicule**, pas forcément celle du centre de l'image. Une caméra montée de travers décale toutes les visées du même angle.

**Symptôme :** le rayon orange passe toujours du même côté de l'objet.

**Remède :** visez un objet identifiable sur la carte, puis réglez **Correction d'azimut** (dans les options) jusqu'à ce que le rayon le traverse.

Le réglage est mémorisé par **session** : appareil, auteur et jour de prise de vue.

| Image affichée | Correction appliquée |
| :-- | :-- |
| Session déjà calée | Sa propre valeur. |
| Même appareil et même auteur, autre jour | La dernière valeur connue, signalée en orange : à vérifier par une visée. |
| Autre appareil ou autre auteur | Celle de cet équipement s'il est connu, sinon zéro. |

Si l'erreur augmente en s'éloignant du centre de l'image, le cap n'est pas en cause : vérifiez dans le journal de QGIS (onglet `Panoramax`) qu'une image annoncée 360° est bien au format 2:1.

## Juger la qualité d'un point

- **Angle** d'intersection : sous 20°, la position est peu fiable ; sous 12°, elle est refusée.
- **Précision** : estimation, d'après la géométrie et la précision des prises de vue.
- **Ligne rouge** : survolez-la pour lire ce qui pose problème, par exemple deux visées qui ne portent sans doute pas sur le même point.

Pour un bon résultat, visez depuis un point situé avant l'objet puis un autre après, en regardant sur le côté. Deux images rapprochées qui regardent loin devant donnent la bonne direction mais une mauvaise distance.

## Limites connues

- **Précision absolue** : celle du GNSS des images, souvent 3 à 5 m. Les formes et dimensions sont bien meilleures, à quelques décimètres.
- **Cap** : une caméra portée sur un casque, un sac ou un guidon pivote d'une image à l'autre ; aucune correction fixe ne convient. Multipliez les visées.
- **Deux visées ne se contredisent jamais** : une erreur ne se voit qu'à partir de la troisième.
- **Hauteurs** : ce sont des estimations. Sans altitude de terrain, le Z est relatif au pied de l'objet.
- **Visée unique** : la distance dépend de la hauteur de caméra et du relief ; une bordure de trottoir suffit à la déplacer de quelques décimètres.
- **Étalonnage** : une bande suppose la chaussée plate ; un montage modifié en cours de journée n'est pas détecté.
- **GNSS d'une photo à l'autre** : en rue étroite, deux photos voisines peuvent se contredire de 2 à 3 m ; deux visées placent alors moins bien l'objet qu'une seule. Contrôlez avec une troisième et l'orthophoto.
- **Images planes** : la distorsion de l'objectif n'est pas modélisée ; visez près du centre.
- **Pas d'ajustement de faisceaux** : positions et orientations sont prises telles que publiées.

## Développement

| Dossier | Contenu |
| :-- | :-- |
| `panoramax/logic/` | Photogrammétrie, déroulé de la saisie, calage du cap (sans interface). |
| `panoramax/gui/` | Visionneuse, panneau de saisie, affichage sur la carte. |
| `panoramax/processing/` | Algorithmes de la boîte à outils de traitements. |
| `panoramax/service/` | Appels à l'API Panoramax, à l'altimétrie et au géocodage. |
| `panoramax/resources/models/` | Modèles de données. |
| `tests/` | Tests unitaires et tests avec QGIS. |

Lancer les tests avec le Python de QGIS :

```powershell
& "C:\Program Files\QGIS 4.4.0\bin\python-qgis.bat" -m pytest tests -o addopts=""
```

Construire le zip d'installation, avec [qgis-plugin-ci](https://github.com/opengisch/qgis-plugin-ci) :

```powershell
qgis-plugin-ci package 1.3.0-exp
```

## Ressources utilisées

| Ressource | Usage dans l'extension |
| :-- | :-- |
| [Panoramax](https://panoramax.fr), [API du méta-catalogue](https://api.panoramax.xyz) | Photos de rue, position, cap, inclinaison, licence. |
| [LiDAR HD](https://geoservices.ign.fr/lidarhd), modèle numérique de terrain (IGN) | Altitude du terrain : visée unique, Z des objets, étalonnage. |
| [RGE ALTI](https://geoservices.ign.fr/rgealti) (IGN) | Altitude là où le LiDAR HD ne couvre pas. |
| [Service de calcul altimétrique](https://cartes.gouv.fr/aide/fr/guides-utilisateur/utiliser-les-services-de-la-geoplateforme/calcul-altimetrique/) (Géoplateforme) | Interrogation de ces deux modèles. |
| [Géocodage inversé](https://cartes.gouv.fr/aide/fr/guides-utilisateur/utiliser-les-services-de-la-geoplateforme/geocodage/) (Géoplateforme, Base Adresse Nationale) | Adresse, code postal, code INSEE, commune. |
| [BD ORTHO](https://geoservices.ign.fr/bdortho) (IGN) | Fond de carte proposé à la prise en main. |
| [Standard PCRS 2.0](https://github.com/cnigfr/PCRS) (CNIG) | Modèle PCRS et couches « affleurants » et « murs » du mobilier urbain. |
| [Standard CNIG Accessibilité du cheminement en voirie](https://cnig.gouv.fr), v2021-10 rév. 2025-03 | Obstacles, passages piétons, stationnement, liste des états. |

Les photos restent sous la licence choisie par leur auteur sur Panoramax ; les données IGN sont diffusées sous [Licence Ouverte 2.0](https://github.com/etalab/licence-ouverte).

## Licence

[GPLv3 ou ultérieure](LICENSE). L'extension d'origine, d'Oslandia et de la communauté Panoramax, est sous GPLv2 ou ultérieure.
