# flake8: noqa
"""Builds the documentation pages of this folder.

Run ``python site/build.py`` after editing the texts below.
"""

from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = "https://github.com/IGNF-Xavier/qgis_panoramax"
RELEASES = REPO + "/releases"

MENU = [
    ("Découvrir", [("index.html", "Accueil"), ("installation.html", "Installation"), ("prise-en-main.html", "Prise en main")]),
    (
        "Tutoriels",
        [
            ("modeles.html", "1. Préparer les couches"),
            ("camera.html", "2. Étalonner la hauteur de caméra"),
            ("deux-visees.html", "3. Saisir avec deux visées"),
            ("visee-unique.html", "4. Visée unique et surfaces"),
            ("fiche.html", "5. Fiche et adresse"),
            ("hauteur.html", "6. Hauteur d'un objet"),
            ("precision.html", "Réussir ses visées"),
        ],
    ),
    (
        "Références",
        [
            ("methodes.html", "Méthodes"),
            ("limites.html", "Limites connues"),
            ("developpement.html", "Développement"),
        ],
    ),
]


def video(name, legend):
    return (
        f'<figure><video controls preload="metadata" poster="assets/video/{name}.jpg">'
        f'<source src="assets/video/{name}.mp4" type="video/mp4">'
        f'<a href="assets/video/{name}.mp4">Télécharger la vidéo</a></video>'
        f"<figcaption>{legend}</figcaption></figure>"
    )


def figure(name, legend):
    return (
        f'<figure><a href="assets/img/{name}.jpg"><img src="assets/img/{name}.jpg" '
        f'alt="{legend}" loading="lazy"></a><figcaption>{legend}</figcaption></figure>'
    )


def table(head, rows):
    cells = "".join(f"<th>{c}</th>" for c in head)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows)
    return f"<table><thead><tr>{cells}</tr></thead><tbody>{body}</tbody></table>"


PAGES = {}

PAGES["index.html"] = (
    "Saisir des objets depuis les photos de rue",
    f"""
<p>Une extension QGIS pour consulter les vues immersives <a href="https://panoramax.fr">Panoramax</a>
et <strong>saisir les objets qu'elles montrent</strong> : visez un objet, l'extension calcule sa position
et son altitude, puis ouvre sa fiche à côté des photos.</p>
{video("demo", "Démonstration complète, sous-titrée.")}
<div class="cartes">
<a href="modeles.html"><strong>1. Couches prêtes</strong><span>Mobilier urbain et PCRS 2.0, ou votre modèle.</span></a>
<a href="camera.html"><strong>2. Hauteur de caméra</strong><span>Sur un passage piéton ou un objet mesuré, une fois par campagne.</span></a>
<a href="deux-visees.html"><strong>3. Deux visées</strong><span>Le même point vu de deux endroits : position et altitude.</span></a>
<a href="visee-unique.html"><strong>4. Visée unique</strong><span>Un clic au pied de l'objet, croisé avec le terrain.</span></a>
<a href="fiche.html"><strong>5. Fiche et adresse</strong><span>Type, état, statut ; adresse et code INSEE remplis seuls.</span></a>
<a href="hauteur.html"><strong>6. Hauteur d'un objet</strong><span>Un clic au sommet.</span></a>
<a href="methodes.html"><strong>Méthodes</strong><span>Calcul, budget d'erreur, champs et traitements.</span></a>
<a href="limites.html"><strong>Limites connues</strong><span>Ce qui coince, et comment le contourner.</span></a>
</div>
<blockquote><p><strong>Prototype expérimental.</strong> La précision absolue est limitée par le GNSS des photos,
souvent 3 à 5 m. Lisez <a href="precision.html">Réussir ses visées</a> avant d'exploiter les résultats.</p></blockquote>
<p>Version dérivée de <a href="https://gitlab.com/panoramax/clients/qgis-plugin">l'extension Panoramax officielle</a>,
à laquelle elle ajoute la saisie d'objets. Licence GPLv3 ou ultérieure.</p>
""",
)

PAGES["installation.html"] = (
    "Installation",
    f"""
<h2 id="installer">Installer</h2>
<ol>
<li>Téléchargez le zip depuis les <a href="{RELEASES}">releases</a>.</li>
<li>Dans QGIS : <strong>Extensions → Installer/Gérer les extensions → Installer depuis un ZIP</strong>.</li>
<li>Redémarrez QGIS si une version précédente était chargée.</li>
</ol>
<p>QGIS 3.28 ou plus récent, QGIS 4 compris. Aucune bibliothèque Python ni logiciel à ajouter : au premier usage, l'écran
de <a href="prise-en-main.html">prise en main</a> vérifie le reste.</p>
<h2 id="demarrer">Démarrer</h2>
<ol>
<li>Activez la visionneuse dans la barre d'outils : elle s'ancre sous la carte.</li>
<li>Cliquez sur la carte : la photo la plus proche s'ouvre, avec la suivante à côté.</li>
<li>Cliquez sur <strong>Saisir des objets depuis les photos</strong>.</li>
</ol>
<h2 id="gestes">Se déplacer dans les photos</h2>
""" + table(["Geste", "Effet"], [
        ["Glisser", "Tourner la vue"],
        ["Molette, <code>+</code>, <code>-</code>", "Zoomer"],
        ["<code>←</code> <code>→</code>", "Photo précédente ou suivante : les deux vues avancent d'un cran"],
        ["<code>Échap</code>", "Annuler la visée en cours"],
        ["<code>Entrée</code>", "Terminer l'objet et ouvrir sa fiche"],
        ["<code>Retour arrière</code>", "Supprimer le dernier sommet"],
    ]) + """
<h2 id="instances">Choisir l'instance Panoramax</h2>
<p>La liste de la barre d'outils choisit le serveur. Par défaut, le <strong>méta-catalogue</strong> interroge
toutes les instances publiques ; on peut ajouter une instance privée. Changer d'instance abandonne la saisie en cours.</p>
<h2 id="services">Services appelés</h2>
<p>L'altitude du terrain et l'adresse viennent de la Géoplateforme (<code>data.geopf.fr</code>), qui reçoit alors les
positions. Les options <strong>Altitude du terrain IGN</strong> et <strong>Adresse et commune (IGN)</strong> se décochent
dans le panneau.</p>
""",
)

PAGES["prise-en-main.html"] = (
    "Prise en main",
    """
<p>À la première utilisation de la saisie, un écran dit ce que fait l'extension, ce qui est prêt et ce qui manque. Il se
rouvre avec <strong>Prise en main et réglages</strong>, en haut du panneau, ou depuis le menu de l'extension.</p>
""" + figure("accueil", "L'écran de prise en main.") + """
<h2 id="installation">Votre installation</h2>
""" + table(["Ligne", "Ce que fait le bouton"], [
        ["Couches de saisie", "Crée les couches d'un modèle : <strong>Mobilier urbain</strong>, <strong>PCRS 2.0</strong>, ou <a href='modeles.html#gerer'>un autre</a>"],
        ["Fond BD ORTHO (IGN)", "Ajoute l'orthophotographie au projet, pour contrôler les positions"],
        ["Services photos, altitude et adresse", "<strong>Vérifier</strong> interroge Panoramax et la Géoplateforme"],
        ["Traitement QGIS", "L'extension Traitement, livrée avec QGIS, doit être activée"],
    ]) + """
<p><strong>Rien d'autre à installer</strong> : ni bibliothèque Python, ni logiciel externe.</p>
<h2 id="ordre">Dans quel ordre</h2>
<ol>
<li><a href="modeles.html">Créer les couches de saisie</a>, une fois par projet.</li>
<li><a href="camera.html">Étalonner la hauteur de caméra</a>, une fois par campagne de photos.</li>
<li>Saisir : <a href="deux-visees.html">deux visées</a> ou <a href="visee-unique.html">visée unique</a>.</li>
<li>Décrire l'objet dans sa <a href="fiche.html">fiche</a>, et au besoin mesurer sa <a href="hauteur.html">hauteur</a>.</li>
</ol>
<h2 id="reglages">Réglages principaux</h2>
<p>Sous la couche cible : <strong>Visée unique</strong>, <strong>Photo suivante à côté</strong> et la
<a href="camera.html"><strong>hauteur de caméra</strong></a>. Le reste (terrain IGN, adresse et commune, correction
d'inclinaison et d'azimut, trois visées par point) est dans <strong>Options</strong>.</p>
""",
)

PAGES["camera.html"] = (
    "Tutoriel 2 : la hauteur de caméra",
    video("campagne", "Nouvelle campagne : étalonnage sur une bande et un objet, hauteur imposée, saisie.") + """
<p>En <strong>visée unique</strong>, la distance d'un objet est proportionnelle à la hauteur de la caméra au-dessus du
sol : 10 % d'erreur sur la hauteur, 10 % sur la distance, et autant sur la hauteur de l'objet. Avec deux visées, la
position n'en dépend pas. <strong>Faites donc ce réglage avant de saisir.</strong></p>
<h2 id="campagne">Une hauteur par campagne</h2>
<p>Une <strong>campagne</strong> réunit les photos d'un même appareil, d'un même auteur et d'un même jour : le montage a
pu changer d'une sortie à l'autre. Quand les photos d'une nouvelle campagne s'affichent sans hauteur vérifiée,
l'extension le demande.</p>
""" + figure("campagne", "Nouvelle campagne : étalonner maintenant, ou plus tard.") + """
<h2 id="origine">D'où vient la valeur</h2>
<p>La première source disponible l'emporte ; le panneau dit toujours laquelle.</p>
""" + table(["Source", "Signalée"], [
        ["Saisie ou étalonnée pour cette campagne, sur ce poste ou dans le GeoPackage de la couche cible", "en bleu"],
        ["Métadonnées de la photo (<code>Xmp.Camera.AboveGroundAltitude</code>), rarement renseignées", "en bleu"],
        ["Autre jour, même appareil et même auteur", "en orange : à vérifier"],
        ["Valeur par défaut, 2,00 m", "en orange : à vérifier"],
    ]) + """
<h2 id="etalonner">Sur un passage piéton</h2>
<p>En France, les bandes d'un passage piéton font <strong>0,50 m</strong> de large : cela suffit à retrouver la hauteur
de la caméra, sans rien mesurer sur place.</p>
<ol>
<li>Affichez une photo montrant un passage piéton proche, puis <strong>Étalonner maintenant</strong> (ou le bouton
<strong>Étalonner...</strong> à côté de la hauteur de caméra).</li>
<li>Laissez <strong>Bande de passage piéton</strong>. Zoomez à la molette.</li>
<li>Cliquez un point sur un bord d'une bande, un autre plus loin sur le même bord, puis un point sur l'autre bord.</li>
<li>Recommencez sur d'autres bandes : trois ou plus. La médiane est retenue, avec la moitié de l'écart.</li>
<li><strong>Retenir cette hauteur</strong>.</li>
</ol>
""" + figure("etalonnage", "Deux clics sur un bord d'une bande ; le troisième ira sur l'autre bord.") + """
<h2 id="objet">Sur un objet de hauteur connue</h2>
<p>Un potelet, un banc ou un panneau <strong>que vous avez mesuré au mètre</strong> donne la même information, souvent
mieux : on le voit sous un angle plus grand qu'une bande.</p>
<ol>
<li>Dans l'étalonnage, choisissez <strong>Objet de hauteur connue</strong>.</li>
<li>Cliquez son <strong>pied</strong>, là où il touche le sol, puis son <strong>sommet</strong>, sur la même photo.</li>
<li>Saisissez sa <strong>Hauteur réelle</strong>, puis <strong>Ajouter la mesure</strong>.</li>
<li>Ajoutez d'autres objets ou des bandes, puis <strong>Retenir cette hauteur</strong>.</li>
</ol>
""" + figure("objet-connu", "Une mesure sur une bande et une sur un objet, combinées.") + """
<blockquote><p>Une hauteur « normalisée » n'est pas une mesure : les normes fixent souvent un minimum ou une plage, et les
modèles varient d'une rue à l'autre.</p></blockquote>
<h2 id="qualite">Ce qui est refusé ou signalé</h2>
<ul>
<li>Une bande trop lointaine, ou un objet vu trop petit : un pixel y change trop le résultat.</li>
<li>Un sommet qui n'est pas à l'aplomb de son pied (plus de 10° d'écart).</li>
<li>Des mesures qui s'écartent de plus de 8 % : vérifiez les dimensions, prenez des repères plus proches.</li>
<li>Évitez les dos d'âne, les bandes effacées, les objets penchés et les pieds masqués.</li>
<li>Vérifiez que c'est bien une bande de passage piéton : une autre ligne blanche (arrêt, guidage, effet de feux) n'a pas cette largeur.</li>
<li>Toute autre largeur connue sur la chaussée convient : changez <strong>Largeur réelle</strong>.</li>
</ul>
<h2 id="imposer">Imposer sa propre valeur</h2>
<p>La valeur étalonnée reste une proposition. Saisissez la vôtre dans <strong>Hauteur de caméra</strong>, au centimètre :
elle s'applique aux objets saisis ensuite. La mesure de l'étalonnage est conservée à côté, et
<strong>Revenir aux … m étalonnés</strong> la rétablit.</p>
<h2 id="conserve">Ce qui est conservé</h2>
<p>Chaque objet des couches créées porte son <code>campagne</code> (par exemple <code>20240818-B8BD</code> : le jour, puis
quatre caractères pour l'appareil et l'auteur) et la <code>hauteur_camera_m</code> utilisée pour le saisir. Le GeoPackage
reçoit une table <strong>Campagnes photos</strong>.</p>
""" + table(["Champ", "Contenu"], [
        ["<code>campagne</code>", "Code, identique d'un poste à l'autre"],
        ["<code>date_prise_de_vue</code>, <code>auteur</code>, <code>appareil</code>", "Ce qui définit la campagne"],
        ["<code>instance</code>, <code>licence</code>", "Serveur Panoramax et licence des photos"],
        ["<code>hauteur_camera_m</code>, <code>hauteur_origine</code>", "Hauteur utilisée et sa source : étalonnée, saisie…"],
        ["<code>hauteur_etalonnee_m</code>, <code>hauteur_reference</code>", "Valeur mesurée par l'étalonnage et ce qui a servi à la mesurer"],
        ["<code>hauteur_mesures</code>, <code>hauteur_ecart_m</code>", "Nombre de mesures et demi-écart"],
        ["<code>correction_cap_deg</code>", "Correction d'azimut réglée pour la campagne"],
        ["<code>mise_a_jour</code>", "Dernière écriture"],
    ]) + """
<p>Ouvert sur un autre poste, le GeoPackage redonne la hauteur étalonnée ou saisie. Changer la hauteur ne déplace pas les
objets déjà saisis : <code>hauteur_camera_m</code> permet de retrouver ceux à reprendre.</p>
""",
)

PAGES["deux-visees.html"] = (
    "Tutoriel 3 : saisir avec deux visées",
    video("deux-visees", "De l'ouverture de la visionneuse à l'enregistrement d'un point.") + """
<p>Une photo seule ne donne pas la distance d'un objet. Vu depuis deux endroits, le même point est à
l'intersection des deux directions.</p>
<h2 id="preparer">Préparer</h2>
<p>Choisissez la <strong>couche cible</strong> (elle passe en édition seule), puis <strong>Nouvel objet</strong>.
La photo courante est à gauche, la suivante à droite.</p>
""" + figure("deux-photos", "Deux photos consécutives et le panneau de saisie, sous la carte.") + """
<h2 id="premiere">Première visée</h2>
<p>Cliquez sur l'objet. La photo de droite se tourne vers le même endroit : un repère jaune
<em>attendu ici</em> et une bande orange graduée en mètres montrent où chercher.</p>
""" + figure("guide", "Après la première visée : repère attendu et bande de recherche.") + """
<p>Le repère est calculé avec le terrain et la hauteur de caméra. Il peut tomber sur un véhicule qui masque
l'objet : c'est une aide, pas une reconnaissance d'image.</p>
<h2 id="conseillee">Si la photo suivante ne convient pas</h2>
<p><strong>Voir une vue conseillée</strong> affiche une prise de vue mieux placée ; des carrés verts les situent
aussi sur la carte.</p>
""" + figure("vue-conseillee", "Une vue conseillée, avec le repère à l'endroit attendu.") + """
<h2 id="seconde">Deuxième visée</h2>
<p>Visez le même point. La position et l'altitude sont calculées. Pour un point, la fiche de la couche s'ouvre
dès que le résultat est fiable ; sans champ à remplir, l'objet est enregistré directement.</p>
""" + figure("sommet", "Le point saisi, reporté sur les photos et sur la carte.") + """
<h2 id="controle">Contrôler avec une troisième visée</h2>
<p>Deux visées se croisent toujours, même si l'une est fausse. Dans la fiche, <strong>Viser encore le même objet</strong>
ajoute une visée depuis une autre photo, autant de fois que voulu : la position est ajustée sur l'ensemble, et un
désaccord est signalé. <strong>Retirer la dernière visée</strong> revient en arrière. L'option <strong>Trois visées par
point (contrôle)</strong> demande la troisième d'office.</p>
<p>Les flèches avancent les deux photos d'un cran : on voit à chaque fois ce qui a été fait dans la photo
précédente et la suivante.</p>
""",
)

PAGES["visee-unique.html"] = (
    "Tutoriel 4 : visée unique et surfaces",
    video("visee-unique", "Quatre clics pour une surface au sol.") + """
<p>Pour un point posé au sol, une seule photo suffit : le rayon qui part de la caméra rencontre le terrain
à une seule distance.</p>
<h2 id="activer">Activer</h2>
<p>Cochez <strong>Visée unique</strong> et vérifiez la <strong>hauteur de la caméra</strong> au-dessus du sol :
<a href="camera.html">étalonnez-la</a> ou saisissez-la. Dans les options, <strong>Reprendre du sommet</strong> la déduit
aussi d'un point saisi avec deux visées.</p>
""" + figure("options", "Visée unique et hauteur de caméra.") + """
<h2 id="viser">Viser le pied</h2>
<p>Cliquez là où l'objet touche le sol. Pour une ligne ou une surface, visez chaque sommet, puis
<strong>Terminer et remplir le formulaire</strong>.</p>
""" + figure("sommets", "Les quatre coins visés au sol.") + figure("surface", "La surface en Lambert-93, avec un Z, sur la BD ORTHO.") + """
<h2 id="limites">Quand l'utiliser</h2>
<ul>
<li>Objets posés au sol, à moins de 15 m : au-delà, un avertissement s'affiche ; au-delà de 40 m, la visée est refusée.</li>
<li>Le rayon doit descendre d'au moins 2° sous l'horizontale.</li>
<li>La distance dépend de la hauteur de caméra et du relief : une bordure de trottoir la déplace de quelques décimètres.</li>
</ul>
""",
)

PAGES["fiche.html"] = (
    "Tutoriel 5 : la fiche et l'adresse",
    video("fiche", "Un arbre, puis son pied d'arbre.") + """
<p>Saisir une géométrie ne suffit pas : la fiche de la couche s'ouvre <strong>à côté des photos</strong>, qui
restent orientables et zoomables pour lire un détail.</p>
""" + figure("fiche-arbre", "La fiche d'un arbre, préremplie.") + """
<h2 id="prerempli">Ce qui est rempli seul</h2>
""" + table(["Champ", "Origine"], [
        ["Adresse, code postal, code INSEE, commune", "Géocodage inverse de la Géoplateforme"],
        ["Précision, méthode", "Calcul de la position"],
        ["Date de la photo, lien vers la photo, source", "Métadonnées Panoramax"],
        ["Hauteur", "Seulement si vous la <a href='hauteur.html'>mesurez</a>"],
    ]) + """
<p>L'adresse est retenue à moins de 50 m ; au-delà, seuls la commune et son code sont indiqués, d'après la parcelle.
Ces valeurs restent modifiables.</p>
<h2 id="enchainer">Enchaîner</h2>
<ul>
<li><strong>Enregistrer l'objet</strong> l'ajoute à la couche et prépare le suivant.</li>
<li>Les listes et cases cochées de l'objet précédent sont reproposées : une série de potelets identiques se décrit une fois. L'état, le statut et « Gêne le passage » ne le sont pas : ils s'observent sur chaque objet.</li>
<li><strong>Revenir à la saisie</strong> ferme la fiche sans perdre les sommets.</li>
<li>L'extension n'enregistre pas la couche : sauvegardez vos modifications dans QGIS.</li>
</ul>
<p>La fiche est le formulaire d'attributs de <em>votre</em> couche : listes de valeurs, contraintes et valeurs par
défaut définies dans ses propriétés s'appliquent.</p>
""",
)

PAGES["hauteur.html"] = (
    "Tutoriel 6 : la hauteur d'un objet",
    video("hauteur", "Un arceau vélos : son pied, sa fiche, puis son sommet.") + """
<h2 id="fiche">Depuis la fiche</h2>
<ol>
<li>Saisissez l'objet en visant son <strong>pied</strong>.</li>
<li>Dans la fiche, cliquez sur <strong>Mesurer la hauteur (viser le sommet)</strong>.</li>
<li>Cliquez sur le sommet, dans la photo où vous avez visé le pied.</li>
</ol>
""" + figure("hauteur", "Le repère 1 au pied, le repère de sommet avec la hauteur, et le champ rempli.") + """
<p>La valeur s'inscrit dans le champ <code>hauteur</code> (ou le <strong>Champ hauteur</strong> choisi), avec son
incertitude affichée. Pour recommencer, cliquez de nouveau sur le bouton. La géométrie reste au pied.</p>
<h2 id="z">Hauteur dans le Z</h2>
<p>Si <strong>Mesurer la hauteur (visée en plus au sommet)</strong> est coché <em>avant</em> la saisie, la visée au
sommet est demandée après chaque point et le Z devient celui du sommet.</p>
<h2 id="valeur">Ce que vaut la mesure</h2>
<p>La hauteur est proportionnelle à la distance de l'objet : une distance fausse de 10 % donne une hauteur fausse de 10 %.
C'est une estimation, à ne pas confondre avec un levé.</p>
""",
)

PAGES["modeles.html"] = (
    "Tutoriel 1 : préparer les couches de saisie",
    video("pcrs", "Le modèle PCRS 2.0 et ses listes codées.") + """
<p><strong>Créer les couches de saisie</strong> écrit dans un GeoPackage les couches d'un modèle, avec leurs listes de
choix, leurs symboles et leurs formulaires, dans le système de coordonnées du projet.</p>
<h2 id="mobilier">Mobilier urbain</h2>
""" + table(["Couche", "Géométrie"], [
        ["Mobilier, éclairage, arbres, obstacles (accessibilité), affleurants et poteaux", "Point Z"],
        ["Barrières et clôtures, murs", "Ligne Z"],
        ["Passages piétons, stationnement, parterres et espaces verts", "Surface Z"],
    ]) + """
<p>Le vocabulaire s'appuie sur le <a href="https://github.com/cnigfr/PCRS">PCRS 2.0</a> pour les affleurants et les murs, et
sur le standard CNIG d'accessibilité du cheminement en voirie (v2021-10, rév. mars 2025) pour les obstacles, les passages
piétons, le stationnement et les états.</p>
""" + figure("carte", "Les objets saisis, sur la carte.") + """
<h2 id="pcrs">PCRS 2.0</h2>
<p>17 couches, une par classe du standard : affleurants, arbres, piliers réguliers et particuliers, façades, seuils,
marches, proéminences du bâti, murs, limites de voirie, rails, quais ferroviaires et fluviaux, piles de pont, objets
génériques, numéros et noms de voirie.</p>
<p>Les listes affichent les libellés du standard et <strong>enregistrent les codes du schéma</strong> (par exemple
<code>03</code> pour « Tampon, plaque, chambre », <code>AEP</code> pour « Eau potable »). La thématique, la date du levé,
la classe de précision et l'identifiant sont remplis.</p>
""" + figure("affleurant", "La fiche d'un affleurant.") + """
<blockquote><p>Le modèle reprend le vocabulaire du PCRS, pas son format d'échange (GML). Avec une précision métrique,
ces données <strong>ne sont pas livrables comme PCRS</strong>, qui exige un levé centimétrique. Elles servent à préparer,
inventorier ou contrôler.</p></blockquote>
<h2 id="gerer">Importer ou modifier un modèle</h2>
<p><strong>Créer les couches de saisie → Importer ou modifier des modèles</strong> liste les modèles fournis et les
vôtres.</p>
""" + figure("gestionnaire", "Le gestionnaire de modèles.") + """
<ul>
<li><strong>Importer un fichier</strong> ajoute un modèle JSON reçu d'un collègue ; <strong>Exporter</strong> le partage.</li>
<li>Les modèles fournis ne se modifient pas : <strong>Dupliquer et modifier</strong> en fait une copie à vous.</li>
<li>L'éditeur ajoute ou retire des couches, des champs, des listes de valeurs et des champs communs, sans écrire de JSON.</li>
</ul>
""" + figure("editeur", "L'éditeur, ouvert sur une copie du PCRS 2.0.") + """
<p>Un modèle inutilisable n'est jamais enregistré : la raison est affichée. Le
<a href="methodes.html#format">format du fichier</a> est décrit dans les méthodes, pour qui préfère l'écrire à la main.</p>
<p>Relancée sur un fichier existant, la création <strong>ajoute ce qui manque et ne supprime rien</strong> : couches,
champs, valeurs de listes. Une nouvelle version d'un standard se traite ainsi, sans toucher au code.</p>
""".replace("{REPO}", REPO),
)

PAGES["precision.html"] = (
    "Réussir ses visées",
    """
<h2 id="placer">Placer ses visées</h2>
<p>Visez depuis un point situé avant l'objet puis un autre après, en regardant sur le côté. Deux photos rapprochées qui
regardent loin devant donnent la bonne direction mais une mauvaise distance.</p>
<h2 id="qualite">Lire la qualité</h2>
<ul>
<li><strong>Angle</strong> d'intersection : sous 20°, la position est peu fiable ; sous 12°, elle est refusée.</li>
<li><strong>Précision</strong> : estimation d'après la géométrie et la précision des prises de vue.</li>
<li><strong>Ligne rouge</strong> du tableau : survolez-la pour lire ce qui pose problème.</li>
<li><strong>Viser encore le même objet</strong> (dans la fiche) ou <strong>Viser encore le dernier point</strong> : deux visées se croisent toujours ; une erreur ne se voit qu'à partir de la troisième.</li>
</ul>
<h2 id="cap">Caler le cap</h2>
<p>Panoramax publie la direction du <strong>véhicule</strong>, pas forcément celle du centre de l'image.</p>
<p><strong>Symptôme :</strong> le rayon orange passe toujours du même côté de l'objet.
<strong>Remède :</strong> visez un objet identifiable sur la carte, puis réglez <strong>Correction d'azimut</strong>
(dans les options) jusqu'à ce que le rayon le traverse.</p>
<p>Le réglage est mémorisé par session (appareil, auteur, jour). Pour le même équipement un autre jour, la dernière valeur
est reprise et signalée en orange : à vérifier.</p>
<p>Voir aussi les <a href="limites.html">limites connues et leurs contournements</a>.</p>
""",
)

PAGES["methodes.html"] = (
    "Méthodes",
    """
<p>Comment un clic dans une photo devient un objet sur la carte : le calcul, puis les données et les traitements.</p>
<h2 id="chaine">La chaîne</h2>
<ol>
<li><a href="#image">Le pixel cliqué devient une direction</a> dans le repère de la caméra.</li>
<li><a href="#inclinaison">L'inclinaison est corrigée</a> : la direction est ramenée au repère horizontal.</li>
<li>La position vient de l'<a href="#intersection">intersection de plusieurs directions</a>, ou de la rencontre
d'<a href="#sol">une direction avec le terrain</a>.</li>
<li>La <a href="#hauteur">hauteur</a> vient d'une visée au sommet.</li>
</ol>
<p>La visée unique dépend de la <a href="#etalonnage">hauteur de la caméra</a>, qui s'étalonne sur une dimension connue.</p>
<p>Il s'agit d'intersection de directions à partir de centres de prise de vue et d'orientations <em>publiés</em> : pas
d'aérotriangulation, pas d'ajustement de faisceaux, pas d'auto-calibration.</p>
<h2 id="image">Du pixel à la direction</h2>
<p>Métadonnées utilisées : <code>view:azimuth</code> (cap <i>h</i>), <code>pers:interior_orientation.field_of_view</code>
(<i>fov</i>), <code>pers:pitch</code>, <code>pers:roll</code>.</p>
<h3 id="equi">Panorama équirectangulaire (fov ≥ 350°)</h3>
<pre><code>azimut = h + (x - W/2) · fov / W
site   =     (H/2 - y) · fov / W</code></pre>
<h3 id="stenope">Photo plane (modèle sténopé)</h3>
<pre><code>f      = (W/2) / tan(fov/2)
azimut = h + atan(dx / f)
site   = atan(dy / √(f² + dx²))</code></pre>
<p>Point principal au centre, pas de distorsion.</p>
<h2 id="inclinaison">Inclinaison de la caméra</h2>
<p>Axes caméra : x à droite, y vers l'avant, z vers le haut. Tangage positif caméra vers le haut, roulis positif côté droit
vers le bas. La direction lue dans l'image <b>c</b> devient, dans le repère horizontal :</p>
<pre><code>d = Rx(tangage) · Ry(roulis) · c</code></pre>
<p>Les valeurs publiées entre 0 et 360° sont ramenées à ±180° ; au-delà de 45°, elles sont ignorées. Sans cette
correction, le site est faux de la totalité de l'inclinaison.</p>
<p>Exemple mesuré sur une rustine de chaussée, caméra à 1,6 m : deux visées uniques indépendantes, depuis deux photos,
sur trois points, diffèrent de 0,35 à 0,53 m avec la correction et de 1,2 à 2,1 m sans.</p>
<h2 id="intersection">Intersection</h2>
<p>Calcul plan dans un repère local Est-Nord (e, n) en mètres, autour de la première prise de vue ; rayons d'origine
<b>o</b> et de direction unitaire <b>u</b> = (sin azimut, cos azimut). La notation × désigne le produit vectoriel plan,
a × b = a<sub>e</sub>·b<sub>n</sub> − a<sub>n</sub>·b<sub>e</sub>.</p>
<h3 id="deux">Deux rayons</h3>
<pre><code>Δ  = o2 - o1
d1 = (Δ × u2) / (u1 × u2)
d2 = (Δ × u1) / (u1 × u2)
σ  = √( (√((d1·σθ)² + (d2·σθ)²) / sin γ)² + σpos² )</code></pre>
<p>γ est l'angle d'intersection ; σθ vaut 1,5° par défaut (pointé et cap), σpos 4 m (GNSS).</p>
<h3 id="trois">Trois rayons et plus</h3>
<p>Moindres carrés des distances aux rayons :</p>
<pre><code>Σ (I - ui·uiᵀ) p = Σ (I - ui·uiᵀ) oi
σ = √( (d̄·σθ / (sin γ · √n))² + σpos² + rms² )</code></pre>
<p>Le résidu <i>rms</i> est le seul indice qu'une visée est fausse ; un avertissement s'affiche au-delà de
1 m + 2 % de la distance moyenne.</p>
<h2 id="sol">Visée unique : rayon et terrain</h2>
<p>La caméra est à la hauteur <i>H</i> au-dessus du terrain sous elle, d'altitude z₀. À la distance horizontale <i>s</i>,
le rayon de site α est à l'altitude</p>
<pre><code>z(s) = z0 + H + s · tan α        (α négatif : le rayon descend)</code></pre>
<p>Le terrain est échantillonné tous les 0,5 m le long du rayon, jusqu'à 40 m ; la distance est celle du premier point où
z(s) rejoint le terrain, interpolée. Sur sol plat, elle vaut H / tan(−α) : proportionnelle à H. L'incertitude radiale est obtenue en
recalculant le croisement avec H ± 0,2 m et le site ± σθ, puis combinée au terme latéral d·σθ et à σpos.</p>
<h2 id="etalonnage">Étalonnage de la hauteur de caméra</h2>
<p>Les deux méthodes comparent une dimension connue à ce que la photo en montre. Aucune position GNSS n'intervient.</p>
<h3 id="bande">Sur une bande (largeur connue)</h3>
<p>Chacune des trois visées (azimut θ, site α) est projetée sur un sol plat situé <strong>1 m</strong> sous la caméra :</p>
<pre><code>d = 1 / tan(-α)
point = (d · sin θ, d · cos θ)        → a et b sur un bord, c sur l'autre
w = |(b - a) × (c - a)| / |b - a|     distance de c à la droite (a b)
H = largeur réelle / w</code></pre>
<p>Vue depuis 1 m, la bande mesure <i>w</i> ; tout étant proportionnel à la hauteur, la caméra est à <i>largeur / w</i>
mètres. Les sites doivent être sous −4°, les points du premier bord assez écartés, et la largeur vue sous au moins 1,5°.</p>
<h3 id="objet">Sur un objet (hauteur connue)</h3>
<p>Pied et sommet, visés sur la même photo, ont les sites α<sub>p</sub> et α<sub>s</sub>. L'objet étant vertical, ils sont
à la même distance horizontale <i>d</i> :</p>
<pre><code>h = d · (tan α_s - tan α_p)     →   d = h / (tan α_s - tan α_p)
H = d · tan(-α_p) + Δz</code></pre>
<p>Δz est l'altitude du terrain au pied de l'objet moins celle sous la caméra, lue dans le modèle IGN à la distance
<i>d</i> : un trottoir ou une pente ne faussent pas le résultat. Sans terrain, Δz = 0.</p>
<p><strong>Exemple.</strong> Caméra à 1,70 m, potelet de 1,00 m à 4 m : α<sub>p</sub> = −23,0°, α<sub>s</sub> = −9,9°.
Alors d = 1,00 / (tan(−9,9°) − tan(−23,0°)) = 4,0 m et H = 4,0 × tan(23,0°) = 1,70 m.</p>
<h3 id="precision-etalonnage">Précision</h3>
<p>Un pixel d'un panorama de 5 760 px vaut 0,0625°. Dans l'exemple, un clic décalé d'un pixel change H de
<strong>0,5 %</strong> sur le potelet, vu sous 13°, et de <strong>3 %</strong> sur une bande de 0,50 m vue dans sa
profondeur à 4 m, sous 2,3°. D'où la consigne : zoomer, prendre proche, multiplier les mesures.</p>
<p>Plusieurs mesures, des deux sortes : la <strong>médiane</strong> est retenue et la demi-étendue donne la dispersion ;
au-delà de 8 % de H, l'extension signale le désaccord.</p>
<h2 id="hauteur">Hauteur d'un objet</h2>
<pre><code>h = d · (tan α_sommet - tan α_pied)</code></pre>
<p>Les deux angles viennent de la même photo : l'altitude de la caméra s'élimine. La distance <i>d</i> est celle calculée
pour le pied ; en visée unique, elle dépend de H, et la hauteur de l'objet lui est donc proportionnelle.</p>
""" + table(["Position obtenue par", "Incertitude affichée sur la hauteur"], [
        ["Visée unique", "h · σ_radial / d + d · σθ (l'erreur GNSS déplace ensemble caméra et objet)"],
        ["Deux visées ou plus", "h · σ / d + 0,5 m"],
    ]) + """
<h2 id="controle">Contrôles</h2>
""" + table(["Paramètre", "Seuil"], [
        ["Base entre deux prises de vue", "≥ 0,75 m"],
        ["Angle d'intersection", "refus sous 12°, alerte sous 20°"],
        ["Distance à l'objet", "alerte au-delà de 60 m, refus au-delà de 250 m"],
        ["Hauteur de caméra déduite de deux visées", "alerte hors de 0,8 à 4,5 m"],
        ["Visée unique", "site ≤ -2°, alerte au-delà de 15 m, refus au-delà de 40 m"],
    ]) + """
<h2 id="vues">Vues conseillées</h2>
<p>Après la première visée, les prises de vue voisines sont classées selon l'angle d'intersection qu'elles donneraient sur
la plage où l'objet se trouve vraisemblablement (5 à 30 m de la trajectoire, resserrée autour de la distance au sol quand
le terrain la donne). Au-delà de 45°, la plus proche l'emporte. Les photos à moins de 3 m de la première sont écartées.</p>
<h2 id="donnees">Données produites</h2>
<ul>
<li>Géométries dans le système de la couche cible (reprojection depuis WGS 84). Les couches créées prennent le système du projet.</li>
<li>Points, multipoints, lignes et surfaces, avec ou sans Z.</li>
<li><strong>Z</strong> : altitude du terrain au point (NGF avec les modèles IGN) ; plus la hauteur si la visée au sommet
est demandée avant la saisie. Sans terrain, Z relatif au pied de l'objet.</li>
</ul>
<h2 id="champs">Champs des couches créées</h2>
""" + table(["Champ", "Contenu"], [
        ["<code>adresse</code>, <code>code_postal</code>, <code>code_insee</code>, <code>commune</code>", "Géocodage inverse"],
        ["<code>hauteur</code>", "Hauteur mesurée, en mètres"],
        ["<code>precision_m</code>", "Précision planimétrique estimée, en mètres"],
        ["<code>methode</code>", "Visée unique ou intersection, avec le nombre de visées"],
        ["<code>date_photo</code>, <code>url_photo</code>, <code>source</code>", "Traçabilité vers les photos"],
        ["<code>campagne</code>, <code>hauteur_camera_m</code>", "<a href='camera.html#conserve'>Campagne</a> de la photo et hauteur de caméra utilisée"],
        ["PCRS : <code>precisionPlanimetrique</code>", "Classe 002, 005, 010, 040, 150 ou 999 (au-delà de 150 cm)"],
        ["PCRS : <code>thematique</code>, <code>qualiteCategorisation</code>, <code>dateLeve</code>, <code>idObjet</code>", "Valeurs par défaut de la couche, date de la photo, UUID"],
    ]) + """
<p>Ces champs sont aussi alimentés dans vos couches lorsqu'ils y existent sous le même nom.</p>
<h2 id="services">Services</h2>
""" + table(["Service", "Usage"], [
        ["API Panoramax (STAC)", "Photos, position, cap, inclinaison, champ de vue"],
        ["<code>data.geopf.fr/altimetrie</code>", "Terrain : <code>ign_lidar_hd_mnt_mono_wld</code>, puis <code>ign_rge_alti_wld</code> là où le LiDAR HD manque"],
        ["<code>data.geopf.fr/geocodage/reverse</code>", "Index <code>address</code>, puis <code>parcel</code> au-delà de 50 m"],
    ]) + """
<p>Un raster d'altitude du projet peut remplacer les modèles IGN. Hors de France, choisissez-en un ou travaillez avec deux visées.</p>
<h2 id="traitements">Traitements Processing</h2>
<p>La fenêtre de saisie lance ces mêmes algorithmes ; ils s'utilisent dans la boîte à outils, le modeleur ou en script.</p>
""" + figure("traitement-visees", "Positionner des objets à partir de visées.") + """
<h3 id="create">panoramax:create_layers</h3>
""" + table(["Paramètre", "Rôle"], [
        ["<code>MODEL</code>", "0 mobilier urbain, 1 PCRS 2.0"],
        ["<code>MODEL_FILE</code>", "Fichier JSON, qui remplace <code>MODEL</code>"],
        ["<code>CRS</code>", "Système des couches"],
        ["<code>OUTPUT</code>", "GeoPackage, complété s'il existe"],
    ]) + """
<h3 id="locate">panoramax:locate_from_aims</h3>
<p>Entrée : des points aux <em>positions de prise de vue</em>, un par visée.</p>
""" + table(["Champ d'entrée", "Contenu"], [
        ["<code>object_id</code>", "Regroupe les visées d'un même point"],
        ["<code>picture_id</code>", "Photo de la visée (deux photos différentes pour une intersection)"],
        ["<code>azimuth</code>", "Degrés depuis le nord, sens horaire"],
        ["<code>elevation</code>", "Degrés, négatif vers le bas, inclinaison corrigée"],
        ["<code>tilt_known</code>", "Facultatif : la photo déclare son inclinaison"],
        ["<code>apex_elevation</code>", "Facultatif : visée au sommet, pour la hauteur"],
    ]) + """
<p>Paramètres : <code>CAMERA_HEIGHT</code>, <code>ANGULAR_ACCURACY</code>, <code>POSITION_ACCURACY</code>,
<code>USE_IGN</code>, <code>DEM</code>. Sortie : points Z en WGS 84 avec <code>accuracy_m</code>, <code>angle</code>,
<code>distances</code>, <code>camera_height</code>, <code>ground_source</code>, <code>height</code>, <code>warnings</code>.
Un objet impossible à positionner n'a pas de géométrie et dit pourquoi dans <code>error</code>.</p>
<pre><code>import processing

resultat = processing.run("panoramax:locate_from_aims", {
    "INPUT": "visees.gpkg|layername=visees",
    "CAMERA_HEIGHT": 1.6,
    "USE_IGN": True,
    "OUTPUT": "objets.gpkg",
})</code></pre>
<h3 id="geocode">panoramax:geocode</h3>
<p>Ajoute <code>adresse</code>, <code>code_postal</code>, <code>code_insee</code> et <code>commune</code> à une couche
quelconque. <code>OVERWRITE</code> remplace les valeurs déjà présentes.</p>
<h3 id="calibrate">panoramax:calibrate_camera_height</h3>
<p>Entrée : des points avec <code>measure_id</code>, <code>azimuth</code> et <code>elevation</code>. Une largeur demande trois
points par mesure (deux sur un bord, puis un sur l'autre) et le paramètre <code>WIDTH</code>. Un objet en demande deux
(pied, puis sommet) avec une colonne <code>height</code> (hauteur réelle) et, facultativement, <code>ground</code> (Δz).
Sorties <code>CAMERA_HEIGHT</code>, <code>SPREAD</code>, <code>MEASURES</code>.</p>
<h3 id="register">panoramax:register_campaign</h3>
<p>Ajoute ou met à jour la ligne d'une campagne dans la table <code>campagnes_photos</code> d'un GeoPackage
(<code>DATABASE</code>, <code>CAMPAIGN</code>, puis les valeurs à écrire).</p>
<h2 id="format">Format d'un modèle</h2>
<pre><code>{
  "name": "Mon inventaire",
  "version": "1.0",
  "lists": { "etat": [["Bon", "1"], ["Dégradé", "2"]] },
  "common": [ { "name": "observateur", "type": "string" } ],
  "layers": [
    {
      "table": "bancs",
      "title": "Bancs",
      "geometry": "PointZ",
      "colour": "#1e88e5",
      "symbology": "etat",
      "defaults": { "etat": "1" },
      "fields": [
        { "name": "etat", "type": "string", "label": "État",
          "values": "etat", "required": true }
      ]
    }
  ]
}</code></pre>
""" + table(["Clé", "Valeurs"], [
        ["<code>type</code>", "<code>string</code>, <code>boolean</code>, <code>integer</code>, <code>number</code>, <code>date</code>"],
        ["<code>values</code>", "Nom d'une liste, ou liste en ligne ; une valeur est un texte ou un couple [libellé, code]"],
        ["<code>geometry</code>", "Point, ligne ou surface, simple ou multiple, avec ou sans Z"],
        ["<code>required</code>", "La fiche ne s'enregistre pas sans valeur"],
        ["<code>default</code>, <code>expression</code>", "Valeur fixe, ou expression QGIS"],
        ["<code>symbology</code>", "Champ à liste dont chaque valeur reçoit une couleur"],
    ]),
)

PAGES["limites.html"] = (
    "Limites connues",
    """
<p>Ce que l'extension ne sait pas faire, ce que cela change, et comment s'en sortir.</p>
<h2 id="position">Position et orientation</h2>
""" + table(["Limite", "Effet", "Contournement"], [
        ["Précision absolue : celle du GNSS des photos, souvent 3 à 5 m", "L'objet est décalé sur la carte ; ses dimensions restent bien meilleures",
         "Déplacer le point sur la BD ORTHO avec l'outil sommet de QGIS, ou choisir des photos prises avec un GNSS précis"],
        ["Cap publié : celui du véhicule, pas toujours celui de l'image", "Le rayon passe toujours du même côté de l'objet",
         "Régler <strong>Correction d'azimut</strong> sur un objet visible sur la carte, avant de commencer une série"],
        ["Caméra sur casque, sac ou guidon", "Le cap change d'une photo à l'autre", "Choisir une séquence prise depuis un véhicule"],
        ["Inclinaison absente des métadonnées", "Altitude, hauteur et visée unique faussées ; un avertissement le signale",
         "Préférer des photos qui la déclarent ; pour la seule position, viser deux fois"],
        ["Deux photos proches dont le GNSS se contredit (rue encaissée)", "Deux visées placent moins bien l'objet qu'une seule, sans avertissement",
         "Ajouter une troisième visée, ou comparer avec la visée unique et la BD ORTHO"],
        ["Pas d'ajustement de faisceaux", "Positions et orientations sont prises telles que publiées",
         "Ajouter une troisième visée : le désaccord devient visible"],
    ]) + """
<h2 id="visee-unique">Visée unique et hauteur</h2>
""" + table(["Limite", "Effet", "Contournement"], [
        ["Hauteur de caméra rarement publiée", "En visée unique, distances et hauteurs sont fausses dans la même proportion",
         "<a href='camera.html'>Étalonner</a> sur un passage piéton ou un objet mesuré, ou "
         "<strong>Reprendre du sommet</strong> après un point à deux visées"],
        ["Ni passage piéton ni objet mesuré dans la campagne", "Étalonnage impossible",
         "Utiliser une autre largeur connue sur la chaussée, saisir la hauteur si vous la connaissez, ou travailler avec deux visées"],
        ["Une campagne vaut un jour : un montage modifié en cours de journée n'est pas détecté", "Hauteur fausse sur une partie des photos",
         "Réétalonner après le changement, ou saisir la nouvelle hauteur"],
        ["La table des campagnes n'est écrite que dans un GeoPackage, pour une couche qui a le champ <code>campagne</code>",
         "Ailleurs, pas de table", "Créer les couches depuis un modèle"],
        ["Terrain lissé : bordures et petits dénivelés absents", "Un objet sur un trottoir surélevé est mal placé", "Viser deux fois"],
        ["Objet penché, ou sommet qui n'est pas à l'aplomb du pied", "Hauteur fausse", "Viser un sommet à l'aplomb du point visé au sol"],
        ["Pied ou sommet masqué dans la photo", "Pas de hauteur", "Changer de photo avec les flèches et reprendre l'objet"],
        ["Au-delà de 40 m, ou à moins de 2° sous l'horizontale", "La visée est refusée", "Choisir une photo plus proche, ou viser deux fois"],
    ]) + """
<h2 id="photos">Photos</h2>
""" + table(["Limite", "Effet", "Contournement"], [
        ["Les vues conseillées et le repère attendu ignorent les masques", "Ils peuvent désigner un véhicule ou un mur",
         "Parcourir les photos voisines avec les flèches"],
        ["Photos planes : distorsion de l'objectif non modélisée", "Erreur croissante vers les bords", "Viser près du centre"],
        ["La rue a pu changer depuis la prise de vue", "Objet disparu ou ajouté",
         "Contrôler la date (champ <code>date_photo</code>) et vérifier sur place"],
    ]) + """
<h2 id="donnees">Données</h2>
""" + table(["Limite", "Effet", "Contournement"], [
        ["Les visées ne sont pas conservées après l'enregistrement", "Un objet ne se recalcule pas après un réglage",
         "Caler le cap et la hauteur de caméra avant la série ; sinon, ressaisir l'objet à partir du champ <code>url_photo</code> "
         "(<code>hauteur_camera_m</code> repère ceux saisis avec une autre hauteur)"],
        ["Adresse la plus proche, à moins de 50 m", "Elle peut être celle d'en face", "La corriger dans la fiche"],
        ["Terrain et adresse limités à la France, et au réseau", "Champs vides, altitude relative",
         "Choisir un raster d'altitude du projet, ou viser deux fois ; décocher <strong>Adresse et commune (IGN)</strong>"],
        ["Modèle PCRS : vocabulaire seulement, précision métrique", "Les données ne sont pas un livrable PCRS",
         "Les utiliser pour préparer, inventorier ou contrôler un levé"],
        ["L'extension n'enregistre pas la couche", "Les objets restent en édition", "Enregistrer les modifications dans QGIS"],
    ]),
)

PAGES["developpement.html"] = (
    "Développement",
    f"""
<h2 id="organisation">Organisation</h2>
""" + table(["Dossier", "Contenu"], [
        ["<code>panoramax/logic/</code>", "Géométrie, terrain, déroulé de la saisie, modèles de données, calage du cap"],
        ["<code>panoramax/processing/</code>", "Traitements, appelés aussi par la fenêtre"],
        ["<code>panoramax/service/</code>", "API Panoramax, altimétrie, géocodage"],
        ["<code>panoramax/gui/</code>", "Visionneuse, panneau, affichage sur la carte"],
        ["<code>panoramax/resources/models/</code>", "Modèles de données JSON"],
        ["<code>tests/</code>", "Tests unitaires et tests avec QGIS"],
        ["<code>site/</code>", "Cette documentation (<code>build.py</code>)"],
    ]) + """
<h2 id="tests">Tests</h2>
<pre><code>&amp; "C:\\Program Files\\QGIS 4.4.0\\bin\\python-qgis.bat" -m pytest tests -o addopts=""</code></pre>
<p>Ils ne touchent pas au réseau.</p>
<h2 id="traductions">Traductions</h2>
<p>Les messages sont en anglais dans le code ; <code>panoramax_fr.ts</code> est lu au démarrage quand aucun fichier
compilé n'est fourni.</p>
<h2 id="paquet">Paquet</h2>
<pre><code>qgis-plugin-ci package 1.3.0-exp</code></pre>
<p>Retours et corrections : <a href="{REPO}/issues">tickets</a>. Code : <a href="{REPO}">dépôt</a>.</p>
""".replace("{REPO}", REPO),
)


def page(name, title, body):
    menu = ""
    for group, links in MENU:
        menu += f'<p class="group">{group}</p><ul>'
        for href, label in links:
            here = ' class="current" aria-current="page"' if href == name else ""
            menu += f'<li><a href="{href}"{here}>{label}</a></li>'
        menu += "</ul>"
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · Panoramax pour QGIS</title>
<link rel="stylesheet" href="assets/css/site.css">
</head>
<body>
<input type="checkbox" id="menu" class="menu-toggle">
<header class="topbar">
<label for="menu" class="burger" aria-label="Menu">&#9776;</label>
<a class="brand" href="index.html">Panoramax pour QGIS</a>
<a class="gh" href="{REPO}">GitHub</a>
</header>
<div class="shell">
<nav class="side">{menu}</nav>
<main class="content">
<h1>{title}</h1>
{body}
<footer>Photos des exemples : Panoramax, tdelmas, licence etalab-2.0. Orthophoto et altitudes : IGN, Géoplateforme.</footer>
</main>
</div>
<script src="assets/js/navigation.js"></script>
</body>
</html>
"""


for name, (title, body) in PAGES.items():
    (HERE / name).write_text(page(name, title, body), encoding="utf-8", newline="\n")
(HERE / ".nojekyll").touch()
print(len(PAGES), "pages")
