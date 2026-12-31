# Panoramax2Vector - extension QGIS de saisie d'objets dans les images Panoramax

Consultez les vues immersives [Panoramax](https://panoramax.fr) dans QGIS et saisissez les objets qu'elles montrent : visez un objet sur deux prises de vue (ou une seule, à son pied), dites ce que c'est dans la liste, l'extension calcule sa position et son altitude, puis ouvre le formulaire de la couche.

Version dérivée de [l'extension Panoramax officielle](https://gitlab.com/panoramax/clients/qgis-plugin), à laquelle elle ajoute la saisie d'objets. Elle s'appelait « Panoramax » jusqu'à la version 1.7.0-exp.

**[Documentation, tutoriels et vidéos](https://ignf-xavier.github.io/Panoramax2Vector/)** · **[Cas d'usage](https://ignf-xavier.github.io/Panoramax2Vector/cas-usage.html)** · **[Méthodes et calculs](https://ignf-xavier.github.io/Panoramax2Vector/methodes.html)** · **[Contrat d'échange avec StreetCam2Panoramax](https://ignf-xavier.github.io/Panoramax2Vector/contrat.html)**

![Un panneau saisi depuis deux photos de rue : visée dans la photo, point calculé sur la carte, fiche préremplie avec les photos datées et cliquables](docs/img/apercu.jpg)

<sub>Photos : Panoramax, tdelmas, licence etalab-2.0. Orthophoto : IGN.</sub>

> ⚠️ **Prototype expérimental.** La précision absolue est limitée par le GNSS des images (un [recalage](#recaler-la-position-facultatif) peut la réduire) et le cap doit souvent être calé à la main. Lisez les [limites connues](#limites-connues) avant d'exploiter les résultats. Retours et corrections bienvenus dans les [tickets](https://github.com/IGNF-Xavier/Panoramax2Vector/issues).

## Installation

1. Téléchargez le zip depuis la [page des versions publiées](https://github.com/IGNF-Xavier/Panoramax2Vector/releases).
2. Dans QGIS : **Extensions → Installer/Gérer les extensions → Installer depuis un ZIP**.
3. Redémarrez QGIS si une version précédente était chargée.

Venant d'une version nommée « Panoramax » (1.7.0-exp ou avant) : désinstallez-la d'abord. Les réglages enregistrés sous l'ancien nom ne sont plus repris ; vos projets et vos couches de saisie restent utilisables.

Fonctionne avec QGIS 3.44 ou plus récent, QGIS 4 compris. Rien d'autre à installer. Le panneau sous la carte a cinq onglets, **Saisie**, **Campagne**, **Relevé**, **Modèles** et **Réglages** : aucune fenêtre ne s'ouvre par-dessus QGIS. **Réglages** dit ce qui est prêt (fond BD ORTHO, services, Traitement) et le complète. Des liens mènent d'un onglet à l'autre : depuis la saisie vers les réglages ou le relevé, et vers la saisie dès qu'une question sur les photos attend.

## Consulter les images

Cliquez sur le bouton **Panoramax2Vector** de la barre d'outils, puis sur la carte : l'image la plus récente à cet endroit s'ouvre **sous la carte**, avec la suivante à côté. Les flèches décalent les deux d'un cran.

**Prises de vue ici** propose les autres passages au même endroit. Quand une séquence s'arrête ou tourne, **Continuer tout droit** passe dans une autre qui poursuit la rue.

| Geste | Effet |
| :-- | :-- |
| Glisser | Tourner la vue |
| Molette, `+`, `-` | Zoomer |
| `←` `→` | Image précédente ou suivante |
| `Échap` / `Entrée` / `Retour arrière` | Annuler la visée / terminer l'objet / supprimer le dernier sommet |

**Réglages › Instance Panoramax** choisit le serveur. Par défaut, le **méta-catalogue** interroge toutes les instances publiques. **Choisir…** détaille chaque serveur et permet d'ajouter une instance privée. Changer d'instance abandonne la saisie en cours.

## Saisir des objets

Une seule image ne donne pas la distance d'un objet. Deux façons de l'obtenir : **deux visées** depuis deux endroits, ou **une visée au pied** de l'objet, croisée avec le terrain.

1. Cliquez sur le bouton **Panoramax2Vector** de la barre d'outils (il ouvre et ferme les photos et le volet de saisie ; **Photos seules** range le volet), puis cochez **ce que vous relevez** : des [modèles](#couches-prêtes-à-lemploi), un ou plusieurs, et au besoin des couches de votre projet. Puis **Commencer à relever** : seules les couches cochées reçoivent des objets. Un projet qui a déjà ses couches de saisie ne pose aucune question.
2. Affichez une image et **visez un objet**. Sur l'autre image, un repère jaune « attendu ici » et une bande orange graduée indiquent où chercher le même point.
3. **Dites ce que c'est** : la liste donne tous les types des couches cochées, rangés par modèle (chacun sa couleur), les derniers choisis en tête. S'il en manque un, **Nouveau type…** ou **Nouvelle couche…**, saisis sur place.
4. **Point** : la fiche s'ouvre à côté des photos. **Ligne ou surface** : visez les sommets suivants, puis **Terminer et remplir le formulaire**.
5. **Enregistrer l'objet** l'ajoute à la couche ; le suivant se saisit aussitôt.

Sur un projet vide, la carte ne situe rien : les couches sont créées à la première photo, en Lambert-93 en France (système officiel outre-mer, sinon zone UTM). La carte, elle, garde son système.

L'extension n'enregistre pas la couche : sauvegardez vos modifications vous-même.

### Reconnaître ses propres campagnes

Dans **Réglages**, **Mon compte Panoramax** : choisissez votre instance puis **Se connecter**. La page de connexion s'ouvre dans votre navigateur, où vous saisissez votre mot de passe ; QGIS ne le voit jamais. Vos campagnes sont alors tracées en bleu sur la carte, les autres en orange estompé, et une case du volet de saisie n'affiche que les vôtres. L'extension ne garde que le nom et le numéro du compte : le jeton d'accès est supprimé aussitôt. **Se déconnecter** les oublie.

### Retrouver les photos d'un objet

La fiche se termine par un tableau des photos visées, avec leur **date et leur heure de prise de vue**. Un lien rouvre la photo dans QGIS, tournée vers l'objet ; l'autre l'ouvre sur Panoramax. Les mêmes liens sont des actions de la couche, utilisables depuis la table d'attributs.

### Choisir la deuxième prise de vue

L'image suivante convient souvent. Sinon, la meilleure photo prend d'office sa place dans la seconde vue, tournée vers l'objet, et un menu au-dessus propose les autres campagnes qui le voient. Après la première visée, des **carrés verts** signalent sur la carte jusqu'à 8 prises de vue bien placées, pour un objet situé entre 5 et 30 m de la trajectoire. Le bouton **Voir une vue conseillée** les affiche l'une après l'autre dans la seconde vue. Ces vues sont à 30 m au plus. Le choix est purement géométrique : pour une photo plane, seules les prises de vue qui cadrent l'emplacement attendu sont proposées, mais un mur, un véhicule ou un arbre peut masquer l'objet.

### Visée unique

Cochez **Visée unique**, dans les réglages, et indiquez la **hauteur de la caméra** : un clic au pied de l'objet suffit. À réserver aux objets posés au sol, à moins de 15 m.

Pour un seul objet caché sur les autres photos, pas besoin de l'option : après la première visée, **Visible sur cette photo seulement**.

### Surface dont un coin est caché

Après trois coins, **Fermer en rectangle** ou **Fermer en parallélogramme**. Les couches de surfaces gardent leur aire dans `surface_m2`.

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
| Exiger ce contrôle | **Trois visées par point (contrôle)**, dans les réglages. |
| Mesurer une hauteur | Dans la fiche, **Mesurer la hauteur**, puis un clic au sommet de l'objet. Le point reste au pied. |
| Inscrire la hauteur dans le Z | Cochez **Mesurer la hauteur** avant la saisie : le Z devient celui du sommet. |
| Obtenir un Z absolu | **Altitude du terrain IGN** (France, activée par défaut) ou votre raster d'altitude. |
| Tracer l'origine de la mesure | **Champ source** reçoit l'instance, les images utilisées et leur date. |

> L'altitude IGN et l'adresse envoient les positions à `data.geopf.fr` (hors de France, l'adresse vient de `nominatim.openstreetmap.org`). Décochez **Altitude du terrain IGN** et **Adresse et commune** pour l'éviter.

## Objets repérés dans les photos

Certaines photos arrivent avec des cadres : panneaux détectés par l'instance Panoramax, ou objets encadrés par la personne qui les a versées. Dans **Saisie**, **Chercher les objets des photos** réunit ceux de l'emprise affichée et les présente un à un, sur place :

- les tags du cadre sont affichés tels que publiés ; **le type de l'objet est choisi par l'opérateur** dans ses couches. Seuls les panneaux détectés par l'instance reçoivent d'office le type « Panneau de signalisation » ;
- le code d'un panneau est celui que Panoramax calcule, parfois un jour ou deux après le versement. Un panneau se valide sans l'attendre : une recherche ultérieure ajoute le code à ceux déjà saisis, sans remplacer un code choisi à la main ;
- un objet encadré sur une seule photo est posé au sol ; un clic sur le même objet dans la photo de droite, le long de la bande orange, donne la deuxième visée ;
- les cadres et les repères de la carte sont cliquables.

## Recaler la position (facultatif)

La position d'une photo est souvent fausse de plusieurs mètres. Si une marque au sol visible dans la photo se retrouve sur une référence précise, l'écart se mesure et se corrige, **avant ou après** la saisie.

1. Sous la photo, **Recaler la position (facultatif)…** porte sur la campagne affichée.
2. **Visez le repère** dans la photo (bout de bande piétonne, plaque d'égout), de préférence proche.
3. **Cliquez sa vraie place** sur la carte : orthophoto très haute résolution de l'IGN, BD ORTHO, ou **votre propre couche** (PCRS, orthophoto, levé ; le clic s'accroche aux sommets d'un vecteur).
4. Au besoin, posez d'autres repères : chacun vaut à moins de 200 m et 10 min, et à partir de trois endroits l'extension les contrôle les uns par les autres.
5. **Déplacer les objets déjà saisis** : une seule modification, annulable. Les champs `recalage` et `recalage_m` le disent.

![Deux potelets saisis depuis les photos, avant le recalage dans le couloir de bus, après au bord du trottoir](docs/img/recalage.jpg)

<sub>Montreuil, trois repères : recalage de 5,3 m, contrôle croisé de 1,3 m en médiane. Photos : Panoramax, nassigny, licence etalab-2.0. Orthophoto : IGN.</sub>

Le recalage déplace les prises de vue sans les faire tourner : [calez le cap](#caler-le-cap) d'abord. [Tutoriel illustré et vidéo](https://ignf-xavier.github.io/Panoramax2Vector/recalage.html).

## Couches prêtes à l'emploi

L'onglet **Relevé** vient de lui-même quand rien ne peut recevoir d'objet. Cocher un modèle écrit ses couches dans un GeoPackage (un fichier daté `releve_AAAA-MM-JJ.gpkg` pour un nouveau relevé, ou un relevé existant que l'on continue), avec leurs listes de choix, symboles et formulaires :

| Modèle | Contenu |
| :-- | :-- |
| **Mobilier urbain** | 10 couches : mobilier, éclairage, arbres, obstacles d'accessibilité, barrières, passages piétons, stationnement, espaces verts, affleurants, murs. |
| **PCRS 2.0** | 17 couches des classes du [standard CNIG](https://github.com/cnigfr/PCRS), avec les codes du schéma. |
| **Le vôtre** | Un modèle JSON importé, ou une copie modifiée d'un modèle fourni. |

- **Plusieurs modèles à la fois** : chacun a sa couleur, son groupe de couches, et une pastille dans la liste des types pour n'afficher que les siens.
- **Doublons** : un objet connu de deux modèles (tampon, mur, arbre…) n'est proposé qu'une fois, dans le modèle le plus haut de la page (le PCRS d'office), avec une pastille bicolore.
- **Vos fichiers** : **Ouvrir des couches existantes…** charge vos GeoPackages ; décocher un modèle ne supprime rien.

La fiche est préremplie : adresse, code postal, code INSEE et commune (celles de la parcelle cadastrale en France, OpenStreetMap ailleurs), précision, méthode, date et lien vers la photo. Les visées sont gardées avec l'objet (champ `visees`), pour le recalculer ou le vérifier.

Relancée sur un fichier existant, la création **ajoute ce qui manque et ne supprime rien**.

> Le modèle PCRS reprend le vocabulaire du standard, pas son format d'échange (GML). Avec une précision métrique, les données **ne sont pas livrables comme PCRS**, qui exige un levé centimétrique.

### Adapter un modèle

L'onglet **Modèles** permet d'importer, d'exporter, de dupliquer et d'éditer un modèle (couches, champs, listes) sans écrire de JSON. Les modèles fournis restent intacts. Une nouvelle version d'un standard se traite de la même façon, sans toucher au code.

## Traitements

Disponibles dans la boîte à outils, groupe **Panoramax2Vector**, et utilisables dans le modeleur :

| Traitement | Rôle |
| :-- | :-- |
| `panoramax2vector:create_layers` | Créer les couches d'un modèle. |
| `panoramax2vector:detect_objects` | Proposer des objets à partir des cadres publiés avec les photos. |
| `panoramax2vector:locate_from_aims` | Positionner des objets à partir d'une couche de visées (azimut, site), avec leur hauteur. |
| `panoramax2vector:geocode` | Ajouter adresse et commune à une couche existante. |
| `panoramax2vector:recompute_from_aims` | Recalculer des objets à partir de leurs visées, après un étalonnage ou un calage du cap. |
| `panoramax2vector:import_lens` | Ajouter un [modèle d'objectif](https://ignf-xavier.github.io/Panoramax2Vector/methodes.html#objectif) (`cameras.json` d'OpenSfM). |
| `panoramax2vector:calibrate_camera_height` | Calculer la hauteur de caméra à partir d'une dimension connue : largeur au sol ou hauteur d'un objet. |
| `panoramax2vector:register_campaign` | Enregistrer une campagne de photos dans un GeoPackage. |
| `panoramax2vector:apply_position_fix` | Déplacer les objets selon le recalage de leur campagne. |
| `panoramax2vector:check_position_fix` | Contrôler un recalage, repère par repère. |
| `panoramax2vector:compare_positions` | Mesurer les écarts entre des objets et des points de référence. |
| `panoramax2vector:terrain_altitude` | Ajouter l'altitude IGN à des points. |
| `panoramax2vector:complete_surfaces` | Fermer les surfaces dont trois coins seulement ont été saisis. |

La saisie lance ces mêmes traitements.

## Caler le cap

Panoramax publie la direction du **véhicule**, pas forcément celle du centre de l'image. Une caméra montée de travers décale toutes les visées du même angle.

**Symptôme :** le rayon orange passe toujours du même côté de l'objet.

**Remède :** visez un objet identifiable sur la carte, puis réglez **Correction d'azimut** (dans les réglages) jusqu'à ce que le rayon le traverse.

Le réglage est mémorisé par **session** : appareil, auteur et jour de prise de vue.

| Image affichée | Correction appliquée |
| :-- | :-- |
| Session déjà calée | Sa propre valeur. |
| Même appareil et même auteur, autre jour | La dernière valeur connue, signalée en orange : à vérifier par une visée. |
| Autre appareil ou autre auteur | Celle de cet équipement s'il est connu, sinon zéro. |

Si l'erreur augmente en s'éloignant du centre de l'image, le cap n'est pas en cause : vérifiez dans le journal de QGIS (onglet `Panoramax2Vector`) qu'une image annoncée 360° est bien au format 2:1.

## Juger la qualité d'un point

- **Angle** d'intersection : sous 20°, la position est peu fiable ; sous 12°, elle est refusée.
- **Précision** : estimation, d'après la géométrie et la précision des prises de vue.
- **Ligne rouge** : survolez-la pour lire ce qui pose problème, par exemple deux visées qui ne portent sans doute pas sur le même point.

Pour un bon résultat, visez depuis un point situé avant l'objet puis un autre après, en regardant sur le côté. Deux images rapprochées qui regardent loin devant donnent la bonne direction mais une mauvaise distance.

## Limites connues

- **Précision absolue** : celle du GNSS des images, 4 à 12 m sur les [campagnes sans RTK mesurées](https://ignf-xavier.github.io/Panoramax2Vector/test-localisation.html). Les formes et dimensions sont bien meilleures, à quelques décimètres.
- **Recalage** : une translation mesurée en quelques points ; elle ne corrige pas un cap faux, dépend de la précision de la référence, et les objets déplacés gardent leur ancienne adresse.
- **Photos autour** : la recherche des autres prises de vue porte sur 25 m.
- **Cap** : une caméra portée sur un casque, un sac ou un guidon pivote d'une image à l'autre ; aucune correction fixe ne convient. Multipliez les visées.
- **Deux visées se croisent toujours** : l'extension avertit quand leurs hauteurs divergent, mais pas toujours ; la troisième reste le vrai contrôle.
- **Hauteurs** : ce sont des estimations. Sans altitude de terrain, le Z est relatif au pied de l'objet.
- **Visée unique** : la distance dépend de la hauteur de caméra et du relief ; une bordure de trottoir suffit à la déplacer de quelques décimètres.
- **Étalonnage** : une bande suppose la chaussée plate ; un montage modifié en cours de journée n'est pas détecté.
- **GNSS d'une photo à l'autre** : en rue étroite, deux photos voisines peuvent se contredire de 2 à 3 m ; deux visées placent alors moins bien l'objet qu'une seule. Contrôlez avec une troisième et l'orthophoto.
- **Images planes** : le modèle d'objectif vient de la photo (tag `camera:distortion`) ou d'un `cameras.json` importé ; quelques GoPro sont fournies. Les couches créées prennent le CRS du projet, sauf s'il est en degrés ou en Web Mercator : Lambert-93, système officiel outre-mer, sinon zone UTM. Les photos étirées (SuperView, HyperView) sont lues avec leur tag `camera:warp`. Le modèle reconnu d'après la photo est à confirmer une fois par campagne ; sans modèle, rien n'est bloqué, visez près du centre.
- **Visées de campagnes différentes** : les deux passages se trompent chacun de leur côté ; la précision annoncée en tient compte et grandit quand les visées se croisent sous un angle fermé.
- **Pas d'ajustement de faisceaux** : positions et orientations sont prises telles que publiées.

## Feuille de route

- **Correspondance des types** : elle deviendrait possible si les modèles de cette extension étaient repris à la saisie des annotations dans [StreetCam2Panoramax](https://github.com/IGNF-Xavier/StreetCam2Panoramax). Aujourd'hui les tags y sont libres, donc seulement affichés.
- **Autres objets détectés** : à terme, une détection automatique d'autres mobiliers, comme pour les panneaux aujourd'hui.

## Développement

| Dossier | Contenu |
| :-- | :-- |
| `panoramax2vector/logic/` | Photogrammétrie, déroulé de la saisie, calage du cap (sans interface). |
| `panoramax2vector/gui/` | Visionneuse, panneau de saisie, affichage sur la carte. |
| `panoramax2vector/processing/` | Algorithmes de la boîte à outils de traitements. |
| `panoramax2vector/service/` | Appels à l'API Panoramax, à l'altimétrie et au géocodage. |
| `panoramax2vector/resources/models/` | Modèles de données. |
| `tests/` | Tests unitaires et tests avec QGIS. |

Lancer les tests avec le Python de QGIS :

```powershell
& "C:\Program Files\QGIS 4.4.0\bin\python-qgis.bat" -m pytest tests -o addopts=""
```

Construire le zip d'installation, avec [qgis-plugin-ci](https://github.com/opengisch/qgis-plugin-ci) :

```powershell
qgis-plugin-ci package 1.9.0-exp
```

## Ressources utilisées

| Ressource | Usage dans l'extension |
| :-- | :-- |
| [Panoramax](https://panoramax.fr), [API du méta-catalogue](https://api.panoramax.xyz) | Photos de rue, position, cap, inclinaison, licence. |
| [LiDAR HD](https://geoservices.ign.fr/lidarhd), modèle numérique de terrain (IGN) | Altitude du terrain : visée unique, Z des objets, étalonnage. |
| [RGE ALTI](https://geoservices.ign.fr/rgealti) (IGN) | Altitude là où le LiDAR HD ne couvre pas. |
| [Service de calcul altimétrique](https://cartes.gouv.fr/aide/fr/guides-utilisateur/utiliser-les-services-de-la-geoplateforme/calcul-altimetrique/) (Géoplateforme) | Interrogation de ces deux modèles. |
| [Géocodage inversé](https://cartes.gouv.fr/aide/fr/guides-utilisateur/utiliser-les-services-de-la-geoplateforme/geocodage/), BAN-PLUS et Parcellaire Express (Géoplateforme) | Adresse, code postal, code INSEE, commune. |
| [Nominatim](https://nominatim.org) et les données © les contributeurs d'[OpenStreetMap](https://www.openstreetmap.org/copyright) (ODbL) | Adresse hors de France. |
| [BD ORTHO](https://geoservices.ign.fr/bdortho) (IGN) | Fond de carte proposé à la prise en main, référence du recalage. |
| Orthophotographies à très haute résolution (IGN, Géoplateforme) | Référence du recalage, jusqu'à 5 cm là où elles ont été levées. |
| [PCRS](https://cartes.gouv.fr) diffusé par la Géoplateforme | Référence du recalage, là où il est ouvert. |
| [Lensfun](https://lensfun.github.io), base d'objectifs ([CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/)) | Modèles d'objectif de six caméras. |
| [Standard PCRS 2.0](https://github.com/cnigfr/PCRS) (CNIG) | Modèle PCRS et couches « affleurants » et « murs » du mobilier urbain. |
| [Standard CNIG Accessibilité du cheminement en voirie](https://cnig.gouv.fr), v2021-10 rév. 2025-03 | Obstacles, passages piétons, stationnement, liste des états. |

Les photos restent sous la licence choisie par leur auteur sur Panoramax ; les données IGN sont diffusées sous [Licence Ouverte 2.0](https://github.com/etalab/licence-ouverte).

## Licence

[GPLv3 ou ultérieure](LICENSE). L'extension d'origine, d'Oslandia et de la communauté Panoramax, est sous GPLv2 ou ultérieure.
