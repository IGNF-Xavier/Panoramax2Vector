# Panoramax - extension QGIS avec saisie d'objets dans les images

Consultez les vues immersives [Panoramax](https://panoramax.fr) dans QGIS et saisissez les objets qu'elles montrent : visez un objet sur deux prises de vue, l'extension calcule sa position au sol et ouvre le formulaire de votre couche.

Version dérivée de [l'extension Panoramax officielle](https://gitlab.com/panoramax/clients/qgis-plugin), à laquelle elle ajoute la saisie d'objets.

> ⚠️ **Prototype expérimental.** La précision absolue est limitée par le GNSS des images et le cap doit souvent être calé à la main. Lisez les [limites connues](#limites-connues) avant d'exploiter les résultats. Retours et corrections bienvenus dans les [tickets](https://github.com/IGNF-Xavier/qgis_panoramax/issues).

## Installation

1. Téléchargez le zip depuis les [releases](https://github.com/IGNF-Xavier/qgis_panoramax/releases).
2. Dans QGIS : **Extensions → Installer/Gérer les extensions → Installer depuis un ZIP**.
3. Redémarrez QGIS si une version précédente était chargée.

Fonctionne avec QGIS 3.28 ou plus récent, QGIS 4 compris.

## Consulter les images

Activez la visionneuse dans la barre d'outils, puis cliquez sur la carte : l'image la plus proche s'ouvre et les flèches font défiler la séquence.

La liste déroulante de la barre d'outils choisit l'instance Panoramax. Par défaut, le **méta-catalogue** interroge toutes les instances publiques. **Choose a Panoramax instance...** détaille chaque serveur (couverture, licence) et permet d'ajouter une instance privée. Changer d'instance abandonne la saisie en cours.

## Saisir des objets

Une seule image ne donne pas la distance d'un objet : il faut deux visées, depuis deux endroits différents.

1. Affichez une image, puis cliquez sur **Digitize objects from pictures**.
2. Choisissez la couche cible (**Target layer**). Elle passe en édition automatiquement.
3. Cliquez sur **New object**, puis sur l'objet dans l'image.
4. Ouvrez une autre prise de vue, avec les flèches ou en cliquant sur la carte. Un guide orange gradué en mètres indique où chercher l'objet.
5. Visez le même point : le sommet apparaît dans le tableau et sur la carte.
6. Pour une ligne ou une surface, recommencez pour chaque sommet.
7. Cliquez sur **Finish and fill the form**.

L'extension n'enregistre pas la couche : sauvegardez vos modifications vous-même.

### Choisir la deuxième prise de vue

Après la première visée, des **carrés verts** signalent sur la carte jusqu'à 8 prises de vue bien placées. Cliquez sur l'un d'eux pour l'ouvrir.

- Ils donnent une intersection exploitable quelle que soit la position de l'objet entre 5 et 30 m de la trajectoire.
- Les meilleurs angles puis les plus proches sont retenus, à 6 m au moins les uns des autres.
- Aucune suggestion si vous visez dans l'axe de la trajectoire.
- Le choix est purement géométrique : un mur, un véhicule ou un arbre peut masquer l'objet.

### Options utiles

| Besoin | Commande |
| :-- | :-- |
| Comparer deux images côte à côte, même de séquences différentes | **Pin 2nd view** fige l'image affichée ; l'autre reste libre. |
| Vérifier ou fiabiliser un sommet | **Add an aim to last vertex** : avec trois visées ou plus, un résidu révèle une visée fausse. |
| Mesurer une hauteur | **Measure height** ajoute une visée au sommet de l'objet. **Height field** reçoit la valeur. |
| Obtenir un Z absolu | Choisissez un modèle d'élévation (**Elevation model**). |
| Tracer l'origine de la mesure | **Source field** reçoit l'instance, les images utilisées et leur date. |

## Caler le cap

Panoramax publie la direction du **véhicule**, pas forcément celle du centre de l'image. Une caméra montée de travers décale toutes les visées du même angle.

**Symptôme :** le rayon orange passe toujours du même côté de l'objet.

**Remède :** visez un objet identifiable sur la carte, puis réglez **Heading correction** (dans les options) jusqu'à ce que le rayon le traverse.

Le réglage est mémorisé par **session** : appareil, auteur et jour de prise de vue.

| Image affichée | Correction appliquée |
| :-- | :-- |
| Session déjà calée | Sa propre valeur. |
| Même appareil et même auteur, autre jour | La dernière valeur connue, signalée en orange : à vérifier par une visée. |
| Autre appareil ou autre auteur | Celle de cet équipement s'il est connu, sinon zéro. |

Si l'erreur augmente en s'éloignant du centre de l'image, le cap n'est pas en cause : vérifiez dans le journal de QGIS (onglet `Panoramax`) qu'une image annoncée 360° est bien au format 2:1.

## Juger la qualité d'un point

- **Angle** d'intersection : sous 20°, la position est peu fiable ; sous 12°, elle est refusée.
- **Accuracy** : précision estimée, d'après la géométrie et la précision des prises de vue.
- **Ligne rouge** : survolez-la pour lire ce qui pose problème, par exemple deux visées qui ne portent sans doute pas sur le même point.

Pour un bon résultat, visez depuis un point situé avant l'objet puis un autre après, en regardant sur le côté. Deux images rapprochées qui regardent loin devant donnent la bonne direction mais une mauvaise distance.

## Limites connues

- **Précision absolue** : celle du GNSS des images, souvent 3 à 5 m. Les formes et dimensions sont bien meilleures, à quelques décimètres.
- **Cap** : une caméra portée sur un casque, un sac ou un guidon pivote d'une image à l'autre ; aucune correction fixe ne convient. Multipliez les visées.
- **Deux visées ne se contredisent jamais** : une erreur ne se voit qu'à partir de la troisième.
- **Hauteurs** : ce sont des estimations. Sans modèle d'élévation, le Z est relatif au pied de l'objet.
- **Images planes** : la distorsion de l'objectif n'est pas modélisée ; visez près du centre.
- **Pas d'ajustement de faisceaux** : positions et orientations sont prises telles que publiées.

## Développement

| Dossier | Contenu |
| :-- | :-- |
| `panoramax/logic/` | Photogrammétrie, déroulé de la saisie, calage du cap (sans interface). |
| `panoramax/gui/` | Visionneuse, panneau de saisie, affichage sur la carte. |
| `panoramax/service/` | Appels à l'API Panoramax et liste des instances. |
| `tests/` | Tests unitaires et tests avec QGIS. |

Lancer les tests avec le Python de QGIS :

```powershell
& "C:\Program Files\QGIS 4.4.0\bin\python-qgis.bat" -m pytest tests -o addopts=""
```

Construire le zip d'installation, avec [qgis-plugin-ci](https://github.com/opengisch/qgis-plugin-ci) :

```powershell
qgis-plugin-ci package 1.2.1-exp
```

## Licence

[GPLv2+](LICENSE). Extension d'origine : Oslandia et la communauté Panoramax.
