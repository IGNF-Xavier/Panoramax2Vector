# flake8: noqa
"""Builds the documentation pages of this folder.

Run ``python site/build.py`` after editing the texts below.
"""

import html
import re
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = "https://github.com/IGNF-Xavier/Panoramax2Vector"
RELEASES = REPO + "/releases"

MENU = [
    ("Découvrir", [("index.html", "Accueil"), ("installation.html", "Installation"), ("prise-en-main.html", "Prise en main"), ("parcours.html", "De la vidéo à la carte"), ("cas-usage.html", "Cas d'usage")]),
    (
        "Tutoriels",
        [
            ("modeles.html", "1. Ce que je relève"),
            ("camera.html", "2. Étalonner la hauteur de caméra"),
            ("deux-visees.html", "3. Viser, puis nommer"),
            ("visee-unique.html", "4. Visée unique et surfaces"),
            ("fiche.html", "5. Fiche, photos et adresse"),
            ("hauteur.html", "6. Hauteur d'un objet"),
            ("parcourir.html", "7. Rues et campagnes"),
            ("recalage.html", "8. Recaler la position"),
            ("annotations.html", "9. Annotations des photos"),
            ("precision.html", "Réussir ses visées"),
        ],
    ),
    (
        "Tests",
        [("test-localisation.html", "1. Gain de localisation"), ("essai-terrain.html", "2. Hauteurs sur le terrain")],
    ),
    (
        "Références",
        [
            ("methodes.html", "Méthodes"),
            ("contrat.html", "Contrat d'échange"),
            ("api-panoramax.html", "API Panoramax"),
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


def inline(text):
    """Code, bold and links of one line of markdown."""
    text = html.escape(text, quote=False)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    return re.sub(
        r"\[([^\]]+)\]\(([^)]+)\)",
        lambda m: '<a href="%s">%s</a>' % (m[2].replace(SITE, "") or "index.html", m[1]),
        text,
    )


def markdown(text):
    """The few constructs contrat/CONTRAT.md is written with, its title left out."""
    out, block, lines = [], [], text.splitlines() + [""]
    index = 0
    while index < len(lines):
        line = lines[index]
        if line.startswith("```"):
            end = lines.index("```", index + 1)
            out.append("<pre><code>%s</code></pre>" % html.escape("\n".join(lines[index + 1:end]), quote=False))
            index = end
        elif line.startswith("#"):
            level = len(line) - len(line.lstrip("#"))
            title = line[level:].strip()
            if level > 1:
                plain = unicodedata.normalize("NFKD", title.lower()).encode("ascii", "ignore").decode()
                slug = re.sub(r"[^a-z0-9]+", "-", plain).strip("-")
                out.append(f'<h{level} id="{slug}">{inline(title)}</h{level}>')
        elif line.startswith("|"):
            rows = []
            while lines[index].startswith("|"):
                rows.append([inline(cell.strip()) for cell in lines[index].strip("|").split("|")])
                index += 1
            out.append(table(rows[0], rows[2:]))
            continue
        elif line.strip():
            block.append(line.strip())
            if not lines[index + 1].strip() or lines[index + 1].startswith(("|", "#", "```")):
                out.append("<p>%s</p>" % inline(" ".join(block)))
                block = []
        index += 1
    return "\n".join(out)


SITE = "https://ignf-xavier.github.io/Panoramax2Vector/"
PAGES = {}

# heights computed by the plugin and measured on site with a tape, Montreuil:
# (number on the field sheet, object, computed, measured) in meters
FIELD_TEST = [
    (1, "Conteneur à déchets enterré", "1,29", "1,35"),
    (2, "Conteneur à déchets enterré", "0,99", "1,01"),
    (3, "Conteneur à déchets enterré", "1,03", "1,01"),
    (4, "Potelet", "1,11", "1,18"),
    (6, "Panneau d'information", "3,27", "3,30"),
    (7, "Corbeille", "0,91", "0,91"),
    (8, "Panneau de signalisation", "2,89", "2,89"),
    (10, "Corbeille", "0,97", "0,91"),
    (13, "Corbeille", "0,94", "0,91"),
    (15, "Potelet", "1,11", "1,185"),
    (16, "Potelet", "0,83", "0,835"),
    (17, "Potelet", "0,85", "0,835"),
    (18, "Banc", "0,77", "0,77"),
    (19, "Potelet", "0,84", "0,835"),
    (20, "Corbeille", "0,93", "0,91"),
]


def field_rows():
    rows = []
    for number, kind, computed, measured in FIELD_TEST:
        gap = (float(computed.replace(",", ".")) - float(measured.replace(",", "."))) * 100
        gap = "0" if abs(gap) < 0.05 else f"{gap:+.1f}".replace(".0", "").replace(".", ",").replace("-", "−")
        name = f"terrain/montreuil/o_mtr{number:02d}.jpg"
        photo = (
            f'<a href="{name}"><img src="{name}" alt="{kind} n° {number}, pied et sommet pointés" '
            f'loading="lazy" style="width:72px;height:auto;margin:0"></a>'
        )
        rows.append([str(number), photo, kind, f"{computed}&nbsp;m", f"{measured}&nbsp;m", f"{gap}&nbsp;cm"])
    return rows

# position test: true position of pictures, measured on orthophotos
# (campaign, meters travelled, picture, time, lon, lat, gap east, gap north, gap,
#  published position ahead along the track, gap across, speed m/s,
#  left after landmarks of the other places, left after one clock delay per campaign)
LOCATION_TEST = [
    ('montreuil', 142, '91f4756d-d833-4cc8-936e-9c7c560f1dd7', '2026-08-11T11:28:02', 2.4402, 48.8732603, -0.31, 5.18, 5.19, 5.02, 1.33, 3.97, 0.9, 1.64),
    ('montreuil', 177, 'e5f0a6f2-7ebf-46b6-bc33-67a419457e01', '2026-08-11T11:28:10', 2.440128, 48.8729506, -0.18, 6.07, 6.07, 6.0, 0.91, 4.53, 0.32, 1.54),
    ('montreuil', 290, 'b78439c7-fd57-441a-81d7-cae07eacd922', '2026-08-11T11:28:32', 2.4397951, 48.8719572, -0.43, 7.47, 7.48, 7.18, 2.12, 5.41, 3.0, 2.62),
    ('montreuil', 409, '7e425d12-22f9-4a7b-8a92-4a3f687e1eb6', '2026-08-11T11:28:54', 2.4398618, 48.8709272, -5.32, 6.14, 8.12, 7.69, 2.62, 6.47, 3.81, 2.68),
    ('montreuil', 592, 'b2b11169-6d11-48e4-83e5-3b8e1445381a', '2026-08-11T11:29:18', 2.440832, 48.8694111, -5.22, 10.52, 11.74, 11.72, 0.72, 11.86, 4.81, 2.39),
    ('montreuil', 1266, '71701ada-56e8-40a6-807c-0cf00925700c', '2026-08-11T11:30:38', 2.4420321, 48.8639542, 3.19, 5.91, 6.72, 6.71, 0.15, 6.77, None, 0.75),
    ('montreuil', 1844, 'ef99e52a-f62d-4046-ae77-e5affd26c46c', '2026-08-11T11:32:09', 2.4383629, 48.85951, 3.41, 4.5, 5.65, 5.62, 0.54, 5.84, 1.8, 6.23),
    ('montreuil', 1868, '2208e94f-f9cf-481f-adfd-0a11bc137b17', '2026-08-11T11:32:14', 2.4381579, 48.8593488, 2.11, 5.8, 6.17, 5.96, 1.61, 5.93, 1.84, 1.68),
    ('niort', 261, 'b7c27a07-f785-41c3-a58f-7003a550ce87', '2022-05-07T08:42:35', -0.4660952, 46.3276273, 9.58, -2.55, 9.91, 9.86, 1.04, 6.91, 3.95, 0.5),
    ('niort', 330, '2303ca23-30ae-4d66-9c8d-83b3101b001d', '2022-05-07T08:42:47', -0.4669946, 46.3275858, 6.68, 0.13, 6.68, 6.64, 0.72, 4.19, 1.88, 0.4),
    ('niort', 395, 'be50a615-a194-4976-a438-039a557ccfa1', '2022-05-07T08:43:01', -0.4672971, 46.3270845, 1.02, 6.63, 6.71, 6.71, 0.19, 5.15, 8.88, 0.68),
    ('niort', 632, 'd25da00f-b95a-4bdb-99de-acdb2be50db7', '2022-05-07T08:43:51', -0.4681986, 46.3259313, -1.61, -6.76, 6.95, 6.86, 1.11, 5.52, 13.65, 0.38),
    ('niort', 1640, '9c7d69d3-4fb6-4c12-9cd8-9c5e64f139a0', '2022-05-07T08:55:43', -0.4697111, 46.3245974, 3.86, -1.16, 4.03, 3.87, 1.12, 3.21, 0.28, 1.06),
    ('niort', 1657, '3b1bdaa3-6764-460a-89b9-446540d8a08c', '2022-05-07T08:55:49', -0.4699414, 46.3245974, 4.08, -0.99, 4.2, 4.05, 1.1, 3.02, 0.76, 0.67),
    ('niort', 2055, '9954f377-9edb-4e2e-a0a7-f47f86eb6255', '2022-05-07T08:57:19', -0.472908, 46.3240479, -2.2, -5.91, 6.31, 5.29, 3.43, 2.81, None, 2.31),
    ('rennes', 63, '80b17a6a-7084-4519-b991-8903d05f4e13', '2024-12-16T13:00:20', -1.6734923, 48.1038441, -0.65, 1.09, 1.27, -1.2, 0.41, 0.12, None, None),
    ('rennes', 1635, '160dd1b9-b888-4edb-96db-61c22c45561e', '2024-12-16T13:20:12', -1.673343, 48.1020892, 0.34, 0.13, 0.36, 0.27, 0.24, 1.38, None, None),
    ('paris', 1770, 'c202c9a2-234c-421a-8deb-4c6ab3118e05', '2026-07-07T13:53:21', 2.3394504, 48.8109525, 0.59, -0.25, 0.64, 0.52, 0.38, 5.23, None, None),
    ('paris', 2831, 'd785b959-c65d-495c-b829-cbb3b533991f', '2026-07-07T13:57:57', 2.3296577, 48.8104194, -0.58, 0.42, 0.72, -0.54, 0.47, 6.29, None, None),
]


def fr(value, digits=1):
    return "–" if value is None else f"{value:.{digits}f}".replace(".", ",").replace("-", "−")


def lead_chart():
    """How far ahead the published position is, against the speed."""
    left, right, top, bottom = 64, 700, 16, 372

    def x(speed):
        return left + speed / 13 * (right - left)

    def y(lead):
        return bottom - (lead + 2) / 14 * (bottom - top)

    out = [
        '<svg viewBox="0 0 720 420" role="img" style="width:100%;max-width:720px;height:auto;font:13px Segoe UI,system-ui,sans-serif" '
        'aria-label="Avance de la position publiée selon la vitesse : proche de 1,3 seconde de trajet sans RTK, nulle avec RTK">'
    ]
    for lead in range(-2, 13, 2):
        out.append(f'<line x1="{left}" x2="{right}" y1="{y(lead):.1f}" y2="{y(lead):.1f}" stroke="{"#9aa5b4" if lead == 0 else "#e6e9ee"}"/>')
        out.append(f'<text x="{left - 8}" y="{y(lead) + 4:.1f}" text-anchor="end" fill="#5b6776">{lead}</text>'.replace(">-", ">−"))
    for speed in range(0, 13, 2):
        out.append(f'<text x="{x(speed):.1f}" y="{bottom + 18}" text-anchor="middle" fill="#5b6776">{speed}</text>')
    out.append(f'<line x1="{x(0):.1f}" y1="{y(0):.1f}" x2="{x(12 / 1.3):.1f}" y2="{y(12):.1f}" stroke="#5b6776" stroke-dasharray="6 5"/>')
    out.append(f'<text x="{x(12 / 1.3) + 8:.1f}" y="{y(12) + 12:.1f}" fill="#1d2733">retard de 1,3 s</text>')
    for row in LOCATION_TEST:
        name, lead, speed, rtk = row[0].capitalize(), row[9], row[11], row[0] in ("rennes", "paris")
        cx, cy = x(speed), y(lead)
        if rtk:
            mark = f'<rect x="{cx - 5:.1f}" y="{cy - 5:.1f}" width="10" height="10" fill="#f47230" stroke="#fff" stroke-width="2"/>'
        else:
            mark = f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="6" fill="#257de0" stroke="#fff" stroke-width="2"/>'
        tip = f"{name}, {row[1]} m : {fr(lead)} m d’avance à {fr(speed)} m/s"
        out.append(f'<g><title>{tip}</title>{mark}<circle cx="{cx:.1f}" cy="{cy:.1f}" r="11" fill="transparent"/></g>')
    out.append(f'<circle cx="{left + 20}" cy="{top + 12}" r="6" fill="#257de0"/><text x="{left + 32}" y="{top + 16}" fill="#1d2733">sans RTK (Montreuil, Niort)</text>')
    out.append(f'<rect x="{left + 15}" y="{top + 27}" width="10" height="10" fill="#f47230"/><text x="{left + 32}" y="{top + 37}" fill="#1d2733">RTK (Rennes, Paris)</text>')
    out.append(f'<text x="{(left + right) / 2}" y="{bottom + 40}" text-anchor="middle" fill="#1d2733">Vitesse au moment de la photo (m/s)</text>')
    out.append(f'<text transform="translate(18 {(top + bottom) / 2}) rotate(-90)" text-anchor="middle" fill="#1d2733">Avance de la position publiée (m)</text>')
    out.append("</svg>")
    return "<figure>" + "".join(out) + "<figcaption>Chaque point est une photo mesurée. Sans RTK, l’avance grandit avec la vitesse : la position publiée est celle que la caméra occupait environ 1,3 s plus tard.</figcaption></figure>"


def location_rows():
    return [
        [r[0].capitalize(), f"{r[1]}&nbsp;m", f"{fr(r[8])}&nbsp;m", f"{fr(r[9])}&nbsp;m", f"{fr(r[10])}&nbsp;m",
         f"{fr(r[11])}&nbsp;m/s", "–" if r[12] is None else f"{fr(r[12])}&nbsp;m", "–" if r[13] is None else f"{fr(r[13])}&nbsp;m"]
        for r in LOCATION_TEST
    ]


def location_csv():
    head = "campagne;distance_m;photo;heure;lon_publiee;lat_publiee;ecart_est_m;ecart_nord_m;ecart_m;avance_m;travers_m;vitesse_m_s;apres_reperes_m;apres_retard_m"
    lines = [head] + [
        ";".join("" if v is None else (str(v).replace(".", ",") if isinstance(v, float) else str(v)) for v in row)
        for row in LOCATION_TEST
    ]
    (HERE / "assets" / "data").mkdir(parents=True, exist_ok=True)
    (HERE / "assets" / "data" / "essai-localisation.csv").write_text("\n".join(lines) + "\n", encoding="utf-8-sig", newline="\n")


PAGES["index.html"] = (
    "Saisir des objets depuis les photos de rue",
    f"""
<p><strong>Panoramax2Vector</strong> est une extension QGIS pour consulter les vues immersives <a href="https://panoramax.fr">Panoramax</a>
et <strong>saisir les objets qu'elles montrent</strong> : visez un objet, dites ce que c'est dans la liste,
l'extension calcule sa position et son altitude, puis ouvre sa fiche à côté des photos.</p>
{video("demo", "Démonstration complète, sous-titrée.")}
<ol>
<li><strong>Cliquez sur la carte</strong> : la photo la plus récente s'ouvre, avec la suivante à côté.</li>
<li><strong>Visez un objet</strong> dans deux photos, ou une seule fois à son pied.</li>
<li><strong>Dites ce que c'est</strong>, vérifiez la fiche, enregistrez.</li>
</ol>
<div class="cartes">
<a href="modeles.html"><strong>1. Ce que je relève</strong><span>Mobilier urbain, PCRS 2.0, votre modèle : un ou plusieurs à la fois.</span></a>
<a href="camera.html"><strong>2. Hauteur de caméra</strong><span>Sur un passage piéton ou un objet mesuré, une fois par campagne.</span></a>
<a href="deux-visees.html"><strong>3. Viser, puis nommer</strong><span>Deux visées, puis toute la liste des types.</span></a>
<a href="visee-unique.html"><strong>4. Visée unique</strong><span>Un clic au pied de l'objet, croisé avec le terrain.</span></a>
<a href="fiche.html"><strong>5. Fiche et photos</strong><span>Adresse remplie seule ; les photos visées, datées et cliquables.</span></a>
<a href="hauteur.html"><strong>6. Hauteur d'un objet</strong><span>Un clic au sommet.</span></a>
<a href="parcourir.html"><strong>7. Rues et campagnes</strong><span>Changer de date, continuer dans une autre rue.</span></a>
<a href="recalage.html"><strong>8. Recaler la position</strong><span>Facultatif : un repère au sol corrige le décalage du GNSS.</span></a>
<a href="annotations.html"><strong>9. Annotations</strong><span>Les objets déjà encadrés sur les photos, présentés un à un.</span></a>
<a href="test-localisation.html"><strong>Test 1 : localisation</strong><span>Erreur des photos et gain du recalage, avec et sans RTK.</span></a>
<a href="essai-terrain.html"><strong>Test 2 : hauteurs</strong><span>15 objets mesurés au mètre : 2 cm d'écart médian.</span></a>
<a href="methodes.html"><strong>Méthodes</strong><span>Calcul, budget d'erreur, champs et traitements.</span></a>
<a href="limites.html"><strong>Limites connues</strong><span>Ce qui coince, et comment le contourner.</span></a>
</div>
<blockquote><p><strong>Prototype expérimental.</strong> La précision absolue est limitée par le GNSS des photos,
4 à 12 m sur les <a href="test-localisation.html">campagnes sans RTK mesurées</a>, qu'un <a href="recalage.html">recalage sur un repère au sol</a> peut réduire.
Lisez <a href="precision.html">Réussir ses visées</a> avant d'exploiter les résultats.</p></blockquote>
<p>Version dérivée de <a href="https://gitlab.com/panoramax/clients/qgis-plugin">l'extension Panoramax officielle</a>,
à laquelle elle ajoute la saisie d'objets. Licence GPLv3 ou ultérieure.</p>
""",
)

# -- use cases (user stories), written as those of StreetCam2Panoramax ---------

SC_SITE = "https://ignf-xavier.github.io/StreetCam2Panoramax/"

PROFILES = [
    ("Collectivité ou association", "inventorier ce qui se voit sur la voirie et le tenir à jour"),
    ("Réutilisateur", "tirer des objets géolocalisés des photos publiées"),
    ("Contributeur", "exploiter ses propres prises de vue"),
    ("Photogrammètre", "savoir ce que valent les mesures, et les améliorer"),
    ("Géomaticien", "adapter le modèle de données, justifier et automatiser"),
]

# (part, [(who, title, wish, purpose, starting point, steps, done when, page, label)])
CASES = [
    ("Commencer", [
        ("collectivité ou association", "préparer mon relevé",
         "choisir une fois ce que je relève et où l'enregistrer", "ne voir ensuite que mes types d'objets",
         "un projet QGIS",
         ["Cliquer le bouton Panoramax2Vector de la barre d'outils.",
          "Cocher un ou plusieurs modèles, ou des couches du projet.",
          "Vérifier le fichier d'enregistrement, puis « Commencer à relever »."],
         "les couches cochées sont dans le projet, prêtes à recevoir des objets. Aucun fichier existant n'est écrasé.",
         "modeles.html", "Ce que je relève"),
        ("réutilisateur", "parcourir une rue en photos",
         "voir la rue et ses différents passages", "repérer les objets sans me déplacer",
         "la carte",
         ["Cliquer une rue : la photo la plus récente s'ouvre, avec la suivante à côté.",
          "Avancer avec les flèches, « Continuer tout droit » quand la séquence s'arrête.",
          "« Prises de vue ici » pour voir un autre passage."],
         "l'objet cherché est à l'écran.",
         "parcourir.html", "Rues et campagnes"),
    ]),
    ("Saisir", [
        ("réutilisateur", "saisir un objet depuis deux photos",
         "viser le même point sur deux photos", "obtenir sa position sans levé sur place",
         "deux photos qui voient l'objet",
         ["Viser l'objet sur la photo de gauche.",
          "Viser le même point à droite, près du repère « attendu ici ». La photo la mieux placée vient d'elle-même.",
          "Choisir le type, compléter la fiche, enregistrer."],
         "l'objet est dans sa couche avec son adresse et les photos visées. Une visée trop parallèle est refusée.",
         "deux-visees.html", "Viser, puis nommer"),
        ("réutilisateur", "saisir un objet vu sur une seule photo",
         "viser son pied au sol", "ne pas laisser de côté ce qu'une seule photo montre",
         "une photo et une hauteur de caméra",
         ["Cocher « Visée unique » dans les Réglages, ou, après une première visée, « Visible sur cette photo seulement ».",
          "Viser le pied de l'objet, puis choisir le type."],
         "le point est posé, avec une précision annoncée qui tient compte de la méthode.",
         "visee-unique.html", "Visée unique"),
        ("collectivité ou association", "dessiner une ligne ou une surface",
         "enchaîner les sommets, même si un coin est caché", "relever murs, limites et emplacements",
         "un objet qui n'est pas ponctuel",
         ["Viser le premier sommet et choisir un type de ligne ou de surface.",
          "Viser les sommets suivants, puis « Terminer et remplir le formulaire ».",
          "Après trois coins, « Fermer en rectangle » ou « Fermer en parallélogramme » si le quatrième est masqué."],
         "la géométrie est dans sa couche ; une surface porte sa valeur <code>surface_m2</code>.",
         "visee-unique.html#trois-coins", "Quand le quatrième coin est caché"),
        ("réutilisateur", "mesurer la hauteur d'un objet",
         "viser son sommet", "renseigner sa hauteur",
         "la fiche de l'objet",
         ["« Mesurer la hauteur (viser le sommet) ».",
          "Cliquer le sommet sur la photo où le pied a été visé, le long du repère d'aplomb."],
         "la hauteur est dans son champ, avec son incertitude.",
         "hauteur.html", "Hauteur d'un objet"),
        ("réutilisateur", "partir des annotations des photos",
         "passer en revue les panneaux détectés et les objets encadrés", "ne pas les chercher un à un",
         "une zone de 1,5 km de large au plus",
         ["« Annotations Panoramax », puis « Charger les annotations ».",
          "Pour chaque objet, choisir le type et cliquer son pied, puis son sommet."],
         "les objets proposés sont saisis ou passés ; ceux déjà présents dans mes couches ne reviennent pas.",
         "annotations.html", "Annotations des photos"),
    ]),
    ("Adapter à mes données", [
        ("géomaticien", "adapter le modèle de données",
         "partir d'un modèle fourni et le modifier sans écrire de code", "suivre le vocabulaire de ma structure",
         "le mobilier urbain ou le PCRS 2.0",
         ["Onglet Modèles : « Adapter » sous un modèle fourni.",
          "Ajouter ou retirer des couches, des champs, des listes de valeurs.",
          "« Exporter… » pour le partager, « Importer un fichier… » chez un collègue."],
         "le modèle apparaît dans l'onglet Relevé. Un modèle inutilisable n'est pas enregistré, et la raison est affichée.",
         "modeles.html#gerer", "Importer ou modifier un modèle"),
        ("collectivité ou association", "saisir dans mes propres couches",
         "compléter les couches que j'ai déjà", "ne pas tenir deux jeux de données",
         "un projet avec ses couches",
         ["Onglet Relevé : cocher les couches du projet.",
          "Au besoin, onglet Campagne : « Les enregistrer avec cette couche » pour y ajouter les attributs de campagne."],
         "les nouveaux objets arrivent dans mes couches ; les données déjà présentes ne changent pas.",
         "modeles.html", "Ce que je relève"),
    ]),
    ("Améliorer la qualité", [
        ("photogrammètre", "savoir ce que vaut une campagne",
         "voir objectif, inclinaison, hauteur et recalage, avec leur origine", "décider ce qu'il reste à mesurer",
         "une photo affichée",
         ["Onglet Campagne : lire « Ce que l'on sait, et d'où ».",
          "« Compléter ou modifier » pour ce qui manque."],
         "chaque valeur a une origine connue, ou vous savez laquelle manque.",
         "camera.html#onglet-campagne", "L'onglet Campagne"),
        ("photogrammètre", "étalonner la hauteur de caméra",
         "la retrouver sur un passage piéton", "ne pas dépendre d'une valeur supposée",
         "une photo montrant des bandes proches",
         ["« Étalonner la hauteur ».",
          "Cliquer deux points d'un bord d'une bande et un de l'autre, sur trois bandes ou plus.",
          "« Retenir cette hauteur »."],
         "la campagne affiche sa hauteur étalonnée. Les mesures incohérentes sont signalées.",
         "camera.html", "Étalonner la hauteur de caméra"),
        ("photogrammètre", "recaler la position des photos",
         "pointer des repères au sol sur une orthophoto ou un plan", "placer les objets mieux que le GNSS seul",
         "une référence précise",
         ["« Recaler la position (facultatif)… ».",
          "Viser une marque au sol, puis cliquer sa vraie place sur la carte ; recommencer aux jalons conseillés.",
          "« Prévisualiser le recalcul », puis déplacer les objets déjà saisis."],
         "les jalons utiles sont couverts et chaque objet dit de combien il a été recalé.",
         "recalage.html", "Recaler la position"),
        ("photogrammètre", "recalculer après un étalonnage",
         "rejouer les visées avec de meilleures valeurs", "ne rien ressaisir",
         "des objets déjà saisis",
         ["Boîte à outils : « Recalculer des objets à partir de leurs visées ».",
          "Indiquer la campagne concernée et ses nouvelles valeurs."],
         "les objets sont recalculés depuis le pixel cliqué à la saisie.",
         "methodes.html#recompute", "Le traitement"),
    ]),
    ("Retrouver, justifier, passer à l'échelle", [
        ("contributeur", "retrouver mes prises de vue",
         "me connecter à mon instance", "distinguer mes campagnes de celles des autres",
         "mon compte Panoramax",
         ["Réglages → Mon compte Panoramax → « Se connecter », puis valider dans le navigateur.",
          "Au besoin, « Ne montrer que les miennes sur la carte »."],
         "mes campagnes sont en bleu sur la carte. Aucun mot de passe ne passe par QGIS.",
         "parcourir.html#miennes", "Reconnaître ses propres campagnes"),
        ("contributeur", "reprendre les calibrations publiées avec mes photos",
         "que la saisie lise ce que StreetCam2Panoramax a publié", "ne pas mesurer deux fois",
         "une campagne publiée avec ses tags",
         ["Ouvrir une photo de la campagne.",
          "Onglet Campagne : vérifier les lignes remplies."],
         "objectif, inclinaison, hauteur et recalage sont lus ; un tag illisible est écarté avec sa raison.",
         "contrat.html", "Contrat d'échange"),
        ("géomaticien", "justifier une donnée",
         "retrouver les photos qui ont donné un objet", "la vérifier ou la défendre",
         "un objet de ma couche",
         ["Ouvrir sa fiche.",
          "« Voir dans QGIS » ou « Sur le web » sur une des photos visées."],
         "la photo s'ouvre tournée vers l'objet, avec sa date et sa campagne.",
         "fiche.html#photos", "Les photos visées"),
        ("géomaticien", "automatiser les calculs",
         "lancer les mêmes algorithmes que la saisie", "les intégrer à mes chaînes",
         "des visées ou un GeoPackage de saisie",
         ["Boîte à outils de traitements, modeleur ou script : algorithmes <code>panoramax2vector:…</code>."],
         "la chaîne tourne sans le panneau.",
         "methodes.html#traitements", "Traitements Processing"),
    ]),
]


def use_cases() -> str:
    numbered, number = [], 0
    for part, cases in CASES:
        rows = []
        for case in cases:
            number += 1
            rows.append((number, *case))
        numbered.append((part, rows))
    body = (
        "<p>Cette page part de ce que vous voulez faire. Chaque récit dit qui a le besoin, le chemin à suivre et à "
        f'quoi l\'on reconnaît que c\'est fait. La publication des photos est l\'affaire de <a href="{SC_SITE}">StreetCam2Panoramax</a>.</p>'
        '<h2 id="profils">Les profils</h2>'
        + table(["Profil", "Ce qu'il cherche"], [[f"<strong>{who}</strong>", what] for who, what in PROFILES])
        + '<h2 id="vue">Vue d\'ensemble</h2>'
        + table(
            ["N°", "Je veux", "Je pars de"],
            [
                [f'<a href="#us{n}">{n}</a>', title, start]
                for _, rows in numbered
                for n, _who, title, _wish, _purpose, start, *_ in rows
            ],
        )
    )
    for index, (part, rows) in enumerate(numbered, start=1):
        body += f'<h2 id="partie-{index}">{part}</h2>'
        for n, who, title, wish, purpose, _start, steps, done, link, label in rows:
            body += (
                f'<h3 id="us{n}">US {n} : {title}</h3>'
                f"<p><strong>En tant que</strong> {who}, <strong>je veux</strong> {wish}, "
                f"<strong>afin de</strong> {purpose}.</p>"
                "<ol>" + "".join(f"<li>{step}</li>" for step in steps) + "</ol>"
                f'<p><strong>C\'est fait quand</strong> {done} <a href="{link}">{label}</a></p>'
            )
    return body


PAGES["cas-usage.html"] = ("Cas d'usage (user stories)", use_cases())

PAGES["installation.html"] = (
    "Installation",
    f"""
<h2 id="installer">Installer</h2>
<ol>
<li>Téléchargez le zip depuis les <a href="{RELEASES}">releases</a>.</li>
<li>Dans QGIS : <strong>Extensions → Installer/Gérer les extensions → Installer depuis un ZIP</strong>.</li>
<li>Redémarrez QGIS si une version précédente était chargée.</li>
</ol>
<p>Venant d'une version nommée « Panoramax » (1.7.0-exp ou avant) : désinstallez-la d'abord. Les réglages enregistrés
sous l'ancien nom ne sont plus repris ; vos projets et vos couches de saisie restent utilisables.</p>
<p>QGIS 3.44 ou plus récent, QGIS 4 compris. Aucune bibliothèque Python ni logiciel à ajouter : l'onglet
<a href="prise-en-main.html">Réglages</a> vérifie le reste à la demande.</p>
<h2 id="demarrer">Démarrer</h2>
<ol>
<li>Cliquez sur le bouton <strong>Panoramax2Vector</strong> de la barre d'outils : les photos et le panneau s'ancrent sous la carte.</li>
<li>Cochez <a href="modeles.html">ce que vous relevez</a>, puis <strong>Commencer à relever</strong>.</li>
<li>Cliquez sur la carte : la photo la plus récente à cet endroit s'ouvre, avec la suivante à côté.</li>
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
<p>L'onglet <strong>Réglages</strong> choisit le serveur. Par défaut, le <strong>méta-catalogue</strong> interroge
toutes les instances publiques. <strong>Choisir…</strong> ouvre la liste des instances dans un volet à droite de QGIS ;
on peut y ajouter une instance privée par son adresse. Changer d'instance abandonne la saisie en cours.</p>
<h2 id="services">Services appelés</h2>
<p>L'altitude du terrain et l'adresse viennent de la Géoplateforme (<code>data.geopf.fr</code>), qui reçoit alors les
positions. Les options <strong>Altitude du terrain IGN</strong> et <strong>Adresse et commune (IGN)</strong> se décochent
dans l'onglet <strong>Réglages</strong>.</p>
""",
)

PAGES["prise-en-main.html"] = (
    "Prise en main",
    """
<p>Le panneau sous la carte a cinq onglets : <strong>Saisie</strong>, <strong>Campagne</strong>,
<strong>Relevé</strong>, <strong>Modèles</strong> et <strong>Réglages</strong>. Aucune fenêtre ne s'ouvre par-dessus QGIS. Quand rien ne peut
encore recevoir d'objet, l'onglet <strong>Relevé</strong> vient de lui-même ; sinon on passe directement à la saisie.
Quand une nouvelle campagne demande un étalonnage ou un objectif, l'onglet <strong>Saisie</strong> revient et porte une
pastille orange ; pendant l'édition d'un modèle ou le choix du relevé, un lien au-dessus des onglets y mène. L'onglet
<strong>Saisie</strong> dit aussi comment on vise (deux visées, visée unique…), avec un lien vers les réglages.</p>
""" + figure("accueil", "L'onglet Réglages.") + """
<h2 id="installation">Votre installation</h2>
<p>L'onglet <strong>Réglages</strong> rappelle le geste, choisit l'instance Panoramax, ajoute la BD ORTHO, vérifie
l'accès à Panoramax et à la Géoplateforme et l'extension Traitement, et porte les options.
<strong>Rien d'autre à installer</strong> : ni bibliothèque Python, ni logiciel externe.</p>
<h2 id="cas">Selon ce que vous avez déjà</h2>
""" + table(["Vous avez", "Ce qui se passe"], [
        ["Un projet avec des couches de saisie", "Aucune question : on vise"],
        ["Des couches, mais il en manque", "Le panneau le signale ; l'onglet <strong>Relevé</strong> puis <strong>Commencer à relever</strong> les ajoute à côté des autres"],
        ["Des GeoPackages, mais aucun projet", "<strong>Ouvrir des couches existantes…</strong>, puis cochez au besoin d'autres modèles"],
        ["Rien", "Le mobilier urbain est proposé coché : <strong>Commencer à relever</strong> suffit (<a href='modeles.html'>autres modèles</a>)"],
        ["Rien, et une carte encore vide", "<strong>Commencer à relever</strong>, puis un clic sur une rue : les couches sont créées à la première photo, dans le système de coordonnées du lieu"],
    ]) + figure("commencer-sans-lieu", "Projet vide : le panneau attend la première photo.") + figure("premiere-photo", "À la première photo, les couches sont créées en Lambert-93.") + """
<h2 id="systeme">Système de coordonnées</h2>
<p>La carte reste dans le système du projet, souvent le Web Mercator avec les fonds en ligne. Les couches de saisie, elles,
ne sont pas créées en Web Mercator, qui allonge les longueurs d'environ 50 % en France : Lambert-93, système officiel
outre-mer, sinon zone UTM. Un projet déjà dans un système métrique adapté le garde.</p>
<h2 id="ordre">Dans quel ordre</h2>
<ol>
<li><a href="modeles.html">Cocher ce que vous relevez</a>, une fois : c'est retenu.</li>
<li><a href="deux-visees.html">Viser un objet, puis dire ce que c'est</a>.</li>
<li>Quand une nouvelle campagne de photos apparaît, <a href="camera.html">étalonner la hauteur de caméra</a>, ou
remettre à plus tard.</li>
<li>Décrire l'objet dans sa <a href="fiche.html">fiche</a>, et au besoin mesurer sa <a href="hauteur.html">hauteur</a>.</li>
</ol>
<h2 id="reglages">Réglages principaux</h2>
<p>Avec chaque photo, le panneau montre sa campagne, la <a href="camera.html"><strong>hauteur de caméra</strong></a> et,
pour une photo plane, l'<a href="methodes.html#objectif"><strong>objectif</strong></a>. Le reste (visée unique, photo
suivante à côté, terrain IGN, adresse et commune, correction d'inclinaison et d'azimut, trois visées par point) est dans
les <strong>Options</strong> de l'onglet <strong>Réglages</strong>.</p>
<h2 id="onglets">Passer d'un onglet à l'autre</h2>
""" + table(["Sur l'onglet", "Un lien ou un bouton", "Mène à"], [
        ["Saisie", "« Je relève … » : <strong>Changer…</strong>", "Relevé"],
        ["Saisie", "« Deux visées · Modifier dans les réglages… »", "Réglages"],
        ["Saisie", "« Rien ne reçoit encore les objets : choisissez ce que vous relevez »", "Relevé"],
        ["Relevé", "<strong>Importer ou modifier des modèles…</strong>", "Modèles"],
        ["Relevé, Modèles, Réglages", "« Une question sur ces photos attend : y répondre »", "Saisie"],
    ]) + """
<p>Les boutons et les liens évitent de chercher : on peut aussi cliquer directement sur un onglet.</p>
""",
)

PAGES["camera.html"] = (
    "Tutoriel 2 : la hauteur de caméra",
    video("campagne", "Nouvelle campagne : étalonnage sur une bande et sur un objet.") + """
<p>En <strong>visée unique</strong>, la distance d'un objet est proportionnelle à la hauteur de la caméra au-dessus du
sol : 10 % d'erreur sur la hauteur, 10 % sur la distance, et autant sur la hauteur de l'objet. Avec deux visées, la
position n'en dépend pas. <strong>Faites donc ce réglage avant de saisir.</strong></p>
<h2 id="campagne">Une hauteur par campagne</h2>
<p>Une <strong>campagne</strong> réunit les photos d'un même appareil, d'un même auteur et d'un même jour : le montage a
pu changer d'une sortie à l'autre. Quand les photos d'une nouvelle campagne s'affichent sans hauteur vérifiée,
l'extension le demande, sur l'onglet <strong>Saisie</strong>, qui porte alors une pastille orange. Depuis un autre
onglet, un lien y ramène.</p>
""" + figure("campagne", "Nouvelle campagne : étalonner maintenant, ou plus tard.") + figure("question-en-attente", "La question attend : un lien au-dessus des onglets y ramène.") + """
<h2 id="onglet-campagne">L'onglet Campagne</h2>
<p>Il dit ce que l'on sait de la campagne de la photo affichée, et d'où vient chaque valeur : objectif, tangage et
roulis, hauteur de caméra, recalage. Ce qui manque se complète de là : saisir les valeurs d'un objectif, mesurer
tangage et roulis sur deux arêtes verticales (cliquez le bas puis le haut de chacune), étalonner la hauteur, poser des
repères. Les photos publiées avec leur calibration par StreetCam2Panoramax arrivent avec ces lignes remplies.</p>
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
    "Tutoriel 3 : viser, puis dire ce que c'est",
    video("deux-visees", "Deux visées, puis le choix du type.") + """
<p>Une photo seule ne donne pas la distance d'un objet. Vu depuis deux endroits, le même point est à
l'intersection des deux directions.</p>
<h2 id="preparer">Rien à choisir d'avance</h2>
<p>La photo courante est à gauche, la suivante à droite. Il suffit de viser : la couche et le type se choisissent après.</p>
""" + figure("deux-photos", "Deux photos consécutives et le panneau, sous la carte.") + """
<h2 id="premiere">Première visée</h2>
<p>Cliquez sur l'objet. La photo de droite se tourne vers le même endroit : un repère jaune
<em>attendu ici</em> et une bande orange graduée en mètres montrent où chercher.</p>
""" + figure("guide", "Après la première visée : repère attendu et bande de recherche.") + """
<p>Le repère est calculé avec le terrain et la hauteur de caméra. Il peut tomber sur un véhicule qui masque
l'objet : c'est une aide, pas une reconnaissance d'image.</p>
<h2 id="conseillee">Si la photo suivante ne convient pas</h2>
<p>Quand la photo suivante voit mal l'objet, la mieux placée prend sa place d'elle-même. Elle est prise à 30 m au
plus de l'endroit attendu ; la vue d'un panorama 360° se tourne aussi vers l'arrière. Un menu, sur la photo de droite,
dit de quelle campagne elle vient et propose les autres qui voient l'objet, ou annonce qu'aucune ne le voit bien.</p>
<p><strong>Voir une vue conseillée</strong> affiche une prise de vue mieux placée ; des carrés verts les situent
aussi sur la carte. Celles de la même campagne que la première visée sont proposées d'abord. Pour une photo plane, seules celles qui cadrent l'emplacement attendu le sont ; un obstacle peut tout de même masquer l'objet.</p>
""" + figure("vue-conseillee", "Une vue conseillée.") + """
<h2 id="seconde">Deuxième visée</h2>
<p>Visez le même point : la position et l'altitude sont calculées.</p>
""" + figure("sommet", "L'objet positionné, reporté sur les photos et sur la carte.") + """
<h2 id="nommer">Qu'est-ce que c'est ?</h2>
<p>Le panneau liste <strong>tous les types de toutes les couches relevées</strong>, rangés par modèle puis par couche,
chaque <a href="modeles.html#plusieurs">modèle avec sa couleur</a>. Les derniers choisis sont en tête ; la recherche ne
fait que réduire la liste. Une ligne ou une surface est signalée : continuez
de viser ses sommets, puis <strong>Terminer et remplir le formulaire</strong>. Un type absent se crée avec
<a href="modeles.html#manque">Nouveau type…</a>.</p>
""" + figure("liste", "Toute la liste des types.") + """
<h2 id="controle">Contrôler avec une troisième visée</h2>
<p>Deux visées se croisent toujours, même si l'une est fausse. <strong>Viser encore le même objet</strong>
ajoute une visée depuis une autre photo, autant de fois que voulu : la position est ajustée sur l'ensemble, et un
désaccord est signalé. <strong>Retirer la dernière visée</strong> revient en arrière. L'option <strong>Trois visées par
point (contrôle)</strong> demande la troisième d'office.</p>
<p>Les flèches avancent les deux photos d'un cran : on voit à chaque fois ce qui a été fait dans la photo
précédente et la suivante.</p>
""",
)

PAGES["visee-unique.html"] = (
    "Tutoriel 4 : visée unique et surfaces",
    video("visee-unique", "Un pied d'arbre : quatre clics pour une surface.") + """
<p>Pour un point posé au sol, une seule photo suffit : le rayon qui part de la caméra rencontre le terrain
à une seule distance.</p>
<h2 id="activer">Activer</h2>
<p>Cochez <strong>Visée unique</strong>, dans l'onglet <strong>Réglages</strong> (le lien « Modifier dans les réglages » de
la saisie y mène), et vérifiez la <strong>hauteur de la caméra</strong> au-dessus du sol :
<a href="camera.html">étalonnez-la</a> ou saisissez-la. Après un point saisi avec deux visées,
<strong>La reprendre du dernier sommet</strong>, sous la hauteur de caméra, la déduit.</p>
""" + figure("options", "Visée unique et les autres options, dans l'onglet Réglages.") + """
<h2 id="viser">Viser le pied</h2>
<p>Cliquez là où l'objet touche le sol, puis dites ce que c'est. Pour une ligne ou une surface, visez les sommets
suivants, puis <strong>Terminer et remplir le formulaire</strong>.</p>
""" + figure("sommets", "Les quatre coins visés au sol.") + figure("surface", "La surface en Lambert-93, avec un Z, sur la BD ORTHO.") + """
<h2 id="trois-coins">Quand le quatrième coin est caché</h2>
<p>Après trois coins d'une surface, deux boutons la ferment : <strong>Fermer en rectangle</strong> ou <strong>Fermer en parallélogramme</strong>.
Le rectangle impose les angles droits et conserve le côté entre les deux premiers coins. Si une même photo montre les
trois coins, la forme est calculée depuis cette photo seule : ses points s'accordent mieux entre eux que ceux de photos
différentes, dont les positions GNSS diffèrent. <strong>Garder les 3 coins</strong> laisse un triangle.</p>
<p>Les couches de surfaces reçoivent le champ <code>surface_m2</code>, recalculé quand la géométrie change. Le traitement
<strong>Fermer les surfaces à partir de trois coins</strong> fait la même chose sur une couche déjà saisie.</p>
<h2 id="une-photo">Visible sur une seule photo</h2>
<p>Après une première visée, <strong>Visible sur cette photo seulement</strong> pose le point au sol sans seconde photo,
pour cet objet seulement. La précision affichée en tient compte.</p>
""" + figure("fiche-photo-seule", "Un objet posé depuis une seule photo, et sa fiche.") + """
<h2 id="limites">Quand l'utiliser</h2>
<ul>
<li>Objets posés au sol, à moins de 15 m : au-delà, un avertissement s'affiche ; au-delà de 40 m, la visée est refusée.</li>
<li>Le rayon doit descendre d'au moins 2° sous l'horizontale.</li>
<li>La distance dépend de la hauteur de caméra et du relief : une bordure de trottoir la déplace de quelques décimètres.</li>
</ul>
""",
)

PAGES["annotations.html"] = (
    "Tutoriel 9 : les objets annotés sur les photos",
    """
<p>Certaines photos arrivent avec des cadres : des panneaux détectés par l'instance Panoramax, ou des objets encadrés
par la personne qui les a versées. Le plugin les rassemble et les présente un à un, sans quitter l'onglet
<strong>Saisie</strong>.</p>
<h2 id="charger">Charger</h2>
<p>Affichez la zone sur la carte (1,5 km de large au plus), cliquez <strong>Annotations Panoramax</strong>, puis
<strong>Charger les annotations</strong>. La recherche se fait en arrière-plan.</p>
""" + figure("annotations", "Cinq panneaux trouvés : cadres sur les photos, repères sur la carte, vignettes dans le panneau.") + """
<h2 id="saisir">Saisir un objet</h2>
<p>La photo se tourne vers l'objet, et la photo de droite en montre une autre qui le voit aussi. Le cadre ne sert qu'à
retrouver l'objet : la position vient de vos clics. Cliquez son <strong>pied</strong> au sol puis son <strong>sommet</strong>
pour un objet ponctuel, chacun de ses points pour une ligne ou une surface.</p>
""" + table(["Touche", "Effet"], [
        ["<kbd>Entrée</kbd>", "Saisir l'objet présenté"],
        ["<kbd>→</kbd>", "Passer au suivant sans rien décider"],
        ["<kbd>X</kbd>", "Écarter : mis de côté avec son motif, sans être proposé de nouveau"],
    ]) + """
<h2 id="types">Type et code</h2>
<p>Les tags d'un cadre sont affichés tels que publiés : <strong>le type est choisi par vous</strong> parmi ceux de vos
couches. Seuls les panneaux détectés par l'instance reçoivent d'office le type « Panneau de signalisation ». Leur code est
calculé par Panoramax, parfois un jour ou deux après le versement : validez sans l'attendre, une recherche ultérieure
l'ajoute aux panneaux déjà saisis, sans remplacer un code choisi à la main.</p>
<h2 id="deja">Objets déjà saisis</h2>
<p>Un objet déjà présent dans vos couches n'est pas reproposé, et le panneau dit combien ont été reconnus.</p>
""",
)

PAGES["parcours.html"] = (
    "De la vidéo à la carte",
    """
<p>Deux extensions QGIS indépendantes se suivent. <a href="https://github.com/IGNF-Xavier/StreetCam2Panoramax">StreetCam2Panoramax</a>
publie les images ; <strong>Panoramax2Vector</strong>, décrite ici, en tire des objets cartographiés. Chacune s'utilise
seule : Panoramax2Vector lit les photos de n'importe quel contributeur.</p>
""" + table(["Étape", "Où", "Ce qui est produit"], [
        ["1. Filmer la rue", "Caméra d'action, 360 ou appareil photo", "Vidéo ou photos, avec le GPS"],
        ["2. Extraire, trier, envoyer", "StreetCam2Panoramax", "Photos sur Panoramax, avec le modèle de l'objectif"],
        ["3. Annoter (facultatif)", "StreetCam2Panoramax ou le site Panoramax", "Cadres et tags sur les photos"],
        ["4. Traitements du serveur", "Panoramax", "Floutage des visages et des plaques, détection des panneaux"],
        ["5. Étalonner et recaler", "Panoramax2Vector : <a href='camera.html'>hauteur</a>, <a href='recalage.html'>position</a>", "Des distances et des positions plus justes, pour la campagne"],
        ["6. Saisir", "Panoramax2Vector : <a href='annotations.html'>annotations</a> ou <a href='deux-visees.html'>nouveaux objets</a>", "Objets dans vos couches, avec photos, dates et précision"],
    ]) + """
<h2 id="passe">Ce qui passe d'une extension à l'autre</h2>
<p>Rien d'autre que les photos et leurs tags, lus sur Panoramax. Le modèle de l'objectif suit la photo
(<code>camera:distortion</code>, ou <code>camera:warp</code> pour une image étirée) et s'applique sans réglage. Les objets
encadrés à l'envoi reviennent comme <a href="annotations.html">annotations</a> ; leurs tags sont informatifs.</p>
<h2 id="conseils">Pour des photos faciles à exploiter</h2>
<ul>
<li>Une photo tous les quelques mètres : deux visées ont besoin de deux points de vue rapprochés mais distincts.</li>
<li>Caméra fixe et droite : une hauteur et un cap constants s'étalonnent une fois par campagne.</li>
<li>En rue, un passage sur chaque trottoir aide à voir les objets masqués.</li>
<li>Les images 360 permettent de viser aussi vers l'arrière.</li>
</ul>
""",
)

PAGES["fiche.html"] = (
    "Tutoriel 5 : la fiche, les photos et l'adresse",
    video("fiche", "La fiche, le tableau des photos et la réouverture d'une photo.") + """
<p>Saisir une géométrie ne suffit pas : la fiche de la couche s'ouvre <strong>à côté des photos</strong>, qui
restent orientables et zoomables pour lire un détail.</p>
""" + figure("fiche", "La fiche, préremplie.") + """
<h2 id="prerempli">Ce qui est rempli seul</h2>
""" + table(["Champ", "Origine"], [
        ["Adresse, code postal, code INSEE, commune", "Parcelle cadastrale et Base Adresse Nationale (Géoplateforme) ; OpenStreetMap hors de France"],
        ["Précision, méthode", "Calcul de la position"],
        ["Date de la photo, lien vers la photo, source, photos sources", "Métadonnées Panoramax"],
        ["Campagne, hauteur de caméra, objectif", "Photo visée et réglages de sa campagne"],
        ["Hauteur", "Seulement si vous la <a href='hauteur.html'>mesurez</a>"],
    ]) + """
<p>L'adresse est celle de la <strong>parcelle</strong> devant laquelle se trouve l'objet : un potelet reçoit ainsi
l'adresse de son côté de la rue, et non celle d'en face. Sans parcelle adressée à moins de 20 m, l'adresse la plus proche
est retenue à moins de 50 m ; au-delà, seuls la commune et son code sont indiqués. Ces valeurs restent modifiables.</p>
<h2 id="photos">Les photos visées</h2>
<p>Au bas de la fiche, un tableau donne chaque photo ayant servi à l'objet, avec la <strong>date et l'heure de prise de
vue</strong> et deux liens :</p>
<ul>
<li><strong>Voir dans QGIS</strong> ouvre la photo dans la visionneuse, tournée vers l'objet ;</li>
<li><strong>Sur le web</strong> l'ouvre sur Panoramax.</li>
</ul>
""" + figure("photos", "Les photos sources, datées et cliquables.") + """
<p>Le tableau se retrouve dans le formulaire de l'objet ouvert depuis QGIS, et les mêmes liens sont des actions de la
couche, utilisables depuis la table d'attributs. Le champ <code>photos_sources</code> les conserve sous forme de liste
d'adresses.</p>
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
<li>Saisissez l'objet en visant son <strong>pied</strong>, et dites ce que c'est.</li>
<li>Dans la fiche, cliquez sur <strong>Mesurer la hauteur (viser le sommet)</strong>.</li>
<li>Cliquez sur le sommet, dans la photo où vous avez visé le pied.</li>
</ol>
<p>Un <strong>repère d'aplomb</strong> s'affiche alors au-dessus du pied : une verticale en pointillés, graduée en mètres
d'après la distance calculée. Le sommet d'un objet droit est sur cette ligne ; s'il s'en écarte, l'objet penche (la
hauteur lue est alors sa hauteur vue de face) ou le détail visé n'est pas le bon.</p>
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

PAGES["parcourir.html"] = (
    "Tutoriel 7 : les rues et les campagnes",
    video("parcourir", "Les prises de vue d'un même lieu, et le changement de campagne.") + """
<p>On ne sait quelles photos existent qu'en parcourant le réseau : plusieurs personnes, plusieurs jours, des rues
couvertes par les uns et pas par les autres.</p>
<h2 id="dates">Les prises de vue d'un lieu</h2>
<p>Un clic sur la carte ouvre la photo <strong>la plus récente</strong>. La liste <strong>Prises de vue ici</strong>
propose les autres passages au même endroit, la plus proche de chaque campagne : pratique quand un matériel a disparu,
ou qu'un véhicule le masquait.</p>
""" + figure("dates", "Les prises de vue d'un même lieu.") + """
<h2 id="continuer">Continuer dans la rue</h2>
<p>Les flèches suivent la séquence. Quand elle s'arrête, ou qu'elle tourne, le bouton <strong>Continuer tout
droit</strong> passe dans une autre séquence qui poursuit la rue ; en fin de séquence, la flèche fait de même. La date
de la nouvelle campagne est annoncée.</p>
<h2 id="miennes">Reconnaître ses propres campagnes</h2>
<p>Dans <strong>Réglages → Mon compte Panoramax</strong>, <strong>Se connecter</strong> ouvre la page de votre instance
(IGN ou OpenStreetMap France) dans le navigateur. Vos campagnes sont alors en bleu sur la carte, les autres en orange
estompé, et <strong>Ne montrer que les miennes sur la carte</strong> les isole.</p>
<p>Seuls le nom et l'identifiant du compte sont gardés : le jeton créé pour les lire est supprimé aussitôt, et aucun
mot de passe ne passe par QGIS. Si le navigateur est déjà connecté, le rattachement se fait sans demander de
confirmation : sur un poste partagé, c'est le compte ouvert dans le navigateur qui est pris.</p>
""" + figure("mes-campagnes", "Sur la carte : ma campagne en bleu, celles des autres en orange.") + """
<h2 id="campagne">Ce qui change avec la campagne</h2>
<p>Le panneau montre la campagne de la photo affichée, sa <a href="camera.html">hauteur de caméra</a> et son objectif.
Une campagne sans hauteur vérifiée est signalée.</p>
""" + figure("campagne-autre", "D'autres photos, une autre campagne.") + """
<p>Si les deux visées d'un même point viennent de campagnes différentes, l'extension le signale et n'ouvre pas la fiche
d'office : l'objet a pu être déplacé entre les deux passages.</p>
""",
)

PAGES["modeles.html"] = (
    "Tutoriel 1 : ce que je relève",
    video("dossier", "Cocher ce que l'on relève, puis commencer.") + """
<h2 id="releve">L'onglet « Relevé »</h2>
<p>Il vient de lui-même quand rien ne peut encore recevoir d'objet ; ensuite, on y va quand on veut. On y coche des <strong>modèles</strong> et, s'il y en a, des <strong>couches du
projet</strong>. Rien ne change avant <strong>Commencer à relever</strong> ; <strong>Annuler</strong> laisse tout en l'état.
Chaque modèle dit ce qu'il couvre, et <strong>Voir les couches</strong> les liste.</p>
""" + figure("dossier", "L'onglet Relevé : les modèles cochés, leur couleur, et le fichier des nouvelles couches.") + """
<ul>
<li><strong>Un nouveau relevé</strong> va dans un fichier daté (<code>releve_AAAA-MM-JJ.gpkg</code>), qui n'écrase
rien ; <strong>Choisir un autre nom ou dossier</strong> le change.</li>
<li><strong>Continuer un relevé existant</strong> reprend le dernier, ou un fichier à désigner.</li>
<li><strong>Ouvrir des couches existantes…</strong> charge vos GeoPackages et les coche.</li>
<li><strong>Décocher</strong> un modèle ne supprime rien : ses couches restent dans le projet et ne reçoivent plus
d'objets.</li>
<li>Seules les couches cochées reçoivent des objets : les autres couches du projet ne risquent rien. Le choix est retenu
d'une session à l'autre.</li>
</ul>
<h2 id="plusieurs">Plusieurs modèles à la fois</h2>
<p>Des modèles qui se complètent se cochent ensemble. Chacun a sa <strong>couleur</strong>, son groupe de couches dans
QGIS, et son nom en tête de ses couches dans la liste des types. Au-dessus de la liste, une pastille par modèle n'affiche
que les siens ; <strong>Tout</strong> les réunit.</p>
<p>Le mobilier urbain et le PCRS 2.0 connaissent tous deux certains objets (tampon, avaloir, mur, arbre…). Ils ne sont
proposés qu'<strong>une fois</strong>, dans le modèle le plus haut de l'onglet (le PCRS d'office, ▲ change l'ordre), avec
une pastille <strong>bicolore</strong>. Pour le ranger dans l'autre, filtrez sur l'autre modèle.</p>
""" + figure("liste-modeles", "La liste avec deux modèles : couleurs, filtre et doublons.") + """
<h2 id="couches">Ce qui est créé</h2>
<p>Les couches d'un modèle, avec leurs listes de choix, leurs symboles et leurs formulaires, dans le système de
coordonnées du projet. Si ce système est en degrés ou en Web Mercator : Lambert-93 en métropole, le système officiel
outre-mer, sinon la zone UTM.</p>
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
""" + video("pcrs", "Ajouter le PCRS 2.0 et saisir un affleurant.") + """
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
<h2 id="manque">Un type ou une couche manque</h2>
""" + video("nouveau", "Un nouveau type, puis une nouvelle couche, sans quitter la saisie.") + """
<p>Sous la liste des types, deux boutons, après avoir visé l'objet. Chacun ouvre son formulaire à la place de la
liste, sans fenêtre ; <kbd>Échap</kbd> ou <strong>Annuler</strong> y revient.</p>
<ul>
<li><strong>Nouveau type…</strong> ajoute une valeur à la liste d'une couche, et l'attribue à l'objet visé.</li>
<li><strong>Nouvelle couche…</strong> crée à côté des autres une couche de points, de lignes ou de surfaces, avec un
type, un état et une observation. Elle n'est d'aucun modèle : elle apparaît sous <strong>Mes couches</strong>.</li>
</ul>
""" + figure("nouveau-type", "Le nouveau type se saisit dans le panneau, à la place de la liste.") + figure("nouvelle-couche", "Une couche que le modèle n'avait pas.") + """
<h2 id="gerer">Importer ou modifier un modèle</h2>
<p>L'onglet <strong>Modèles</strong> liste les modèles fournis et les vôtres ;
<strong>Relever avec ce modèle</strong> le coche. L'éditeur s'ouvre dans le même onglet, que le panneau élargit.</p>
""" + video("modeles", "L'onglet Modèles : dupliquer un modèle et ouvrir l'éditeur.") + figure("gestionnaire", "L'onglet Modèles.") + """
<ul>
<li><strong>Importer un fichier</strong> ajoute un modèle JSON reçu d'un collègue ; <strong>Exporter</strong> le partage.</li>
<li>Les modèles fournis ne se modifient pas : <strong>Adapter</strong> en fait une copie à vous.</li>
<li>L'éditeur ajoute ou retire des couches, des champs, des listes de valeurs et des champs communs, sans écrire de JSON.</li>
</ul>
""" + figure("editeur", "L'éditeur, ouvert sur une copie du PCRS 2.0.") + """
<p>Un modèle inutilisable n'est jamais enregistré : la raison est affichée. Le
<a href="methodes.html#format">format du fichier</a> est décrit dans les méthodes, pour qui préfère l'écrire à la main.</p>
<p>Relancée sur un fichier existant, la création <strong>ajoute ce qui manque et ne supprime rien</strong> : couches,
champs, valeurs de listes. Une nouvelle version d'un standard se traite ainsi, sans toucher au code.</p>
""".replace("{REPO}", REPO),
)

PAGES["recalage.html"] = (
    "Tutoriel 8 : recaler la position",
    video("recalage", "Recaler la position d'une campagne, sous-titré.") + """
<p>La position d'une photo vient du GNSS de l'appareil : elle est souvent fausse de plusieurs mètres, et tous les objets
saisis depuis cette photo le sont avec elle. Si l'on voit dans la photo une marque au sol que l'on retrouve sur une
orthophoto ou un plan précis, l'écart entre les deux se mesure et se corrige.</p>
<blockquote><p><strong>Rien n'est obligatoire.</strong> La saisie fonctionne sans recalage, et le recalage peut se faire
<strong>après coup</strong> : les objets déjà saisis le suivent.</p></blockquote>
<h2 id="lancer">1. Lancer le recalage</h2>
<p>Sous la photo affichée, la ligne <strong>Position du cliché</strong> dit ce que vaut la position publiée. Le bouton
<strong>Recaler la position (facultatif)…</strong> porte sur la <a href="camera.html#conserve">campagne</a> de cette
photo.</p>
""" + figure("recalage-bouton", "Le bouton de recalage, sous la position du cliché.") + """
<h2 id="viser">2. Viser un repère au sol</h2>
<p>Dans la photo, visez une marque nette et proche : bout d'une bande de passage piéton, plaque d'égout, angle d'un
marquage. La viser aussi dans l'autre vue croise les deux visées et rend le point plus sûr.</p>
<p><strong>Pointer sur</strong> choisit la donnée qui fait foi :</p>
""" + table(["Référence", "Remarque"], [
        ["Orthophoto très haute résolution (IGN)", "Jusqu'à 5 cm là où elle a été levée ; proposée d'office"],
        ["BD ORTHO (IGN)", "Partout en France, moins fine"],
        ["Une couche de votre projet", "Votre PCRS, votre orthophoto ou un levé, avec vos droits d'accès dans QGIS ; sur une couche vecteur, le clic s'accroche au sommet le plus proche"],
        ["PCRS public de la Géoplateforme", "Là où il est diffusé seulement"],
    ]) + figure("recalage-viser", "Étape 1 sur 2 : viser le repère dans la photo, l'orthophoto en référence.") + """
<h2 id="pointer">3. Cliquer sa vraie place sur la carte</h2>
<p>La croix orange montre où les photos situent le repère. Cliquez sur la carte là où il est réellement : l'écart
devient le recalage. Un point à plus de 30 m de la croix est refusé : ce n'est pas la même marque.</p>
""" + figure("recalage-pointer", "Étape 2 sur 2 : la croix orange est la position calculée depuis la photo.") + """
<h2 id="plusieurs">4. Poser plusieurs repères</h2>
<p>L'erreur du GNSS dérive avec le temps : un repère ne vaut qu'à moins de <strong>200 m et 10 min</strong> de sa photo,
et entre deux repères le décalage passe de l'un à l'autre au fil des heures de prise de vue. Avec des repères à
<strong>trois endroits</strong>, chacun est retrouvé à partir des autres : c'est l'ordre de grandeur de ce qui reste.</p>
""" + figure("recalage-controle", "Trois repères, leur contrôle croisé, et deux potelets saisis avant le recalage, encore dans le couloir de bus.") + """
<p><strong>Sur cet exemple</strong> (boulevard Rouget de Lisle à Montreuil, trois marques au sol sur environ 180 m) :
recalage de 5,3 m (+2,6 m vers l'est, +4,6 m vers le nord), contrôle croisé de 1,3 m en médiane et 1,7 m au pire.</p>
<h2 id="appliquer">5. Déplacer les objets déjà saisis</h2>
<p><strong>Déplacer les objets déjà saisis</strong> recalcule leur position, en une seule modification : enregistrez-la,
ou annulez-la. Chaque objet dit ensuite ce qui lui a été fait, dans les champs <code>recalage</code>
(<em>non recalé</em>, <em>recalé</em>, <em>recalé en partie</em>, <em>RTK</em>) et <code>recalage_m</code>.
<strong>Supprimer le recalage</strong>, puis <strong>Remettre les objets à leur place d'avant</strong>, revient en arrière.
Les objets saisis ensuite sont recalés d'emblée.</p>
""" + figure("recalage-apres", "Après : les deux potelets sont au bord du trottoir.") + """
<h2 id="parcours">Suivre le parcours</h2>
<p>Dans la partie <strong>Recalage</strong> de l'onglet <strong>Campagne</strong>, le parcours de la séquence est dessiné
sur la carte, coloré selon ce qui le couvre : entre deux repères, d'un seul côté, ou non recalé. Des
<strong>jalons</strong> disent où poser les repères, aux deux bouts, tous les 175 m environ et après un virage. La liste
des repères permet de les <strong>repointer</strong>, de les <strong>désactiver</strong> ou de les supprimer ; un repère
en désaccord avec les autres est signalé à vérifier. <strong>Prévisualiser le recalcul</strong> montre l'effet avant de
l'appliquer.</p>
<h2 id="conseils">Conseils</h2>
<ul>
<li><a href="camera.html">Étalonnez la hauteur de caméra</a> d'abord, ou croisez deux visées sur le repère.</li>
<li><a href="precision.html#cap">Calez le cap</a> d'abord : le recalage déplace les prises de vue, il ne les fait pas tourner.</li>
<li>Posez des repères au début, au milieu et à la fin de la rue relevée, à moins de 100 m des objets : voir le
<a href="test-localisation.html">test de localisation</a>.</li>
<li>L'adresse n'est pas recalculée par le déplacement : pour la mettre à jour, lancez
<a href="methodes.html#geocode">panoramax2vector:geocode</a> avec <code>OVERWRITE</code>.</li>
</ul>
<p>Le calcul est détaillé dans les <a href="methodes.html#recalage">méthodes</a>, ses limites dans les
<a href="limites.html#position">limites connues</a>.</p>
""",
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
(onglet <strong>Réglages</strong>) jusqu'à ce que le rayon le traverse.</p>
<p>Le réglage est mémorisé par session (appareil, auteur, jour). Pour le même équipement un autre jour, la dernière valeur
est reprise et signalée en orange : à vérifier.</p>
<p>Voir aussi les <a href="limites.html">limites connues et leurs contournements</a>.</p>
""",
)

PAGES["test-localisation.html"] = (
    "Test 1 : gain de localisation",
    """
<p>De combien la position d’une photo Panoramax est-elle fausse, et que gagne-t-on à la <a href="recalage.html">recaler</a> ?
Quatre campagnes, avec et sans RTK, comparées aux orthophotos très haute résolution et aux PCRS de la Géoplateforme.</p>
<blockquote><p><strong>Sans RTK, les photos mesurées sont à 4 à 12 m de leur vraie place</strong> (médiane 6,7 m), toutes
en avance sur leur trajet. Des repères proches ramènent l’erreur médiane à <strong>2 à 3 m</strong>. Avec RTK, il n’y a rien à corriger.</p></blockquote>
<h2 id="plan">Plan d’essai</h2>
<ol>
<li><strong>Vérité</strong> : retrouver la vraie position de photos réparties le long de chaque campagne.</li>
<li><strong>Contrôle</strong> : appliquer la même méthode à des campagnes RTK, justes à quelques centimètres, pour connaître sa précision.</li>
<li><strong>Erreur publiée</strong> : comparer position publiée et position retrouvée.</li>
<li><strong>Gain</strong> : recaler avec le calcul de l’extension, en se servant des autres lieux comme repères, et mesurer ce qui reste.</li>
<li><strong>Référence</strong> : mesurer ce que change le choix de l’orthophoto.</li>
</ol>
""" + table(["Campagne", "Date et auteur", "Prise de vue (GoPro Max)", "GNSS", "Référence", "Lieux"], [
        ["Montreuil (93)", "11/08/2026, nassigny", "Sur un casque, 2 km", "Sans RTK", "Ortho THR", "8"],
        ["Niort (79)", "07/05/2022, Cayenne17", "Casque de cycliste, 11 km", "Sans RTK", "PCRS", "7"],
        ["Rennes (35)", "16/12/2024, Carto'Cité", "2 km", "RTK", "PCRS", "2"],
        ["Sud de Paris", "07/07/2026, Pierre Beyssac", "Sur une voiture, 8 km", "RTK fixe", "Ortho THR", "2"],
    ]) + """
<h2 id="methode">La méthode</h2>
<p>Chaque photo 360° est projetée sur le sol, vue d’en haut, nord en haut, centrée sur sa position publiée. On pointe les mêmes
marques (bandes de passage piéton, plaques, lettres peintes, bordures) dans cette vue et dans l’orthophoto ; un ajustement
par moindres carrés donne la position, le cap et la hauteur de caméra qui les superposent au mieux. La superposition en damier
sert de contrôle.</p>
""" + figure("essai-methode", "À gauche la photo projetée au sol, au milieu l’orthophoto au même endroit, à droite la photo déplacée jusqu’à coïncider : le trait va de la position publiée à la position retrouvée.") + """
<p><strong>Précision de la méthode :</strong> sur les quatre lieux RTK, elle retrouve la position publiée à 0,4, 0,6, 0,7 et 1,3 m.
Les valeurs de cette page se lisent donc <strong>à environ un mètre près</strong>.</p>
<h2 id="publiee">L’erreur de la position publiée</h2>
""" + table(["Campagne", "Erreur médiane", "De – à", "Écart au cap publié (médian, maximal)"], [
        ["Montreuil, sans RTK", "<strong>6,4 m</strong>", "5,2 à 11,7 m", "5°, 14°"],
        ["Niort, sans RTK", "<strong>6,7 m</strong>", "4,0 à 9,9 m", "17°, 90°"],
        ["Rennes, RTK", "0,8 m", "0,4 à 1,3 m", "3°, 5°"],
        ["Sud de Paris, RTK", "0,7 m", "0,6 à 0,7 m", "2°, 3°"],
    ]) + """
<p>Sans RTK, l’erreur dépasse la précision de 4 m annoncée par les métadonnées, et le cap publié peut être très faux à certains endroits.</p>
<h2 id="reperes">Ce que gagne le recalage par repères</h2>
<h3 id="un">Un seul repère, selon la distance</h3>
""" + table(["Distance au repère", "Erreur avant (médiane)", "Après", "Cas améliorés"], [
        ["Moins de 100 m", "6,1 m", "<strong>1,8 m</strong>", "8 sur 10"],
        ["100 à 200 m", "7,5 m", "4,7 m", "8 sur 12"],
        ["200 à 500 m", "6,8 m", "7,3 m", "8 sur 18"],
    ]) + """
<p>Au-delà de 200 m un repère n’apporte plus rien : l’extension ne l’applique d’ailleurs pas.</p>
<h3 id="plusieurs">Tous les autres lieux comme repères</h3>
<p>Chaque lieu est à son tour mis de côté et retrouvé à partir des autres, avec le calcul de l’extension.</p>
""" + table(["Campagne", "Lieux à portée", "Erreur médiane avant", "Après", "Effet"], [
        ["Montreuil", "7 sur 8", "6,2 m", "<strong>1,8 m</strong>", "7 améliorés"],
        ["Niort", "6 sur 7", "6,7 m", "<strong>2,9 m</strong>", "4 améliorés, 2 dégradés (8,9 et 13,7 m)"],
    ]) + """
<p>À Niort, le cycliste a changé de direction entre les deux lieux dégradés et leurs voisins. Or l’erreur suit la direction
de marche : une translation reprise d’une autre rue pointe alors du mauvais côté.</p>
<h3 id="extension">Contre-épreuve avec des repères posés dans l’extension</h3>
<p>Les trois repères de la <a href="recalage.html">vidéo du tutoriel</a>, posés dans QGIS indépendamment de ces mesures,
appliqués à deux lieux voisins : <strong>5,7 m → 0,8 m</strong> et <strong>6,2 m → 0,8 m</strong>.</p>
<h2 id="retard">D’où vient l’erreur : un retard dans le temps</h2>
<p>Sur les deux campagnes sans RTK, l’écart est presque entièrement <strong>dans l’axe du trajet</strong> (4 à 12 m, toujours
en avance) et peu en travers (1,1 m en médiane, 3,4 m au plus).</p>
""" + lead_chart() + """
<p>Rapportée à la vitesse, cette avance vaut 1,0 à 1,9 s sur les 15 lieux, à 3 comme à 12 m/s. Sur les campagnes RTK elle est
nulle. La cause n’est pas établie ; tout se passe comme si l’horloge des photos et celle des positions
étaient décalées.</p>
<p>Corriger par <strong>un seul retard par campagne</strong>, en reculant chaque photo sur sa trace, donne :</p>
""" + table(["Erreur médiane (maximale)", "Montreuil", "Niort"], [
        ["Position publiée", "6,4 m (11,7)", "6,7 m (9,9)"],
        ["Retard ajusté sur tous les lieux (1,05 s et 1,35 s)", "2,0 m (6,2)", "0,7 m (2,3)"],
        ["Retard mesuré en un seul lieu, appliqué aux autres", "2,4 m (8,0)", "0,9 m (4,8)"],
    ]) + """
<p>Les heures des photos sont à la seconde près ; en lissant la vitesse sur quelques secondes on obtient 1,3 et 1,4 m.
Cette correction <strong>n’est pas dans l’extension</strong>, qui recale par translation. Elle ne s’applique pas à l’aveugle :
le retard de Montreuil appliqué à la campagne RTK du sud de Paris y créerait 5,7 m d’erreur.</p>
<h2 id="reference">Le choix de la référence</h2>
""" + table(["Comparaison", "Écart de position", "Médiane"], [
        ["BD ORTHO et ortho THR (Montreuil)", "0,1 à 1,5 m", "0,7 m"],
        ["BD ORTHO et PCRS (Niort)", "0,1 à 0,2 m", "0,1 m"],
        ["Ensemble des 14 lieux où la comparaison est nette", "0 à 1,5 m", "0,2 m"],
    ]) + """
<p>L’écart entre références reste bien inférieur à l’erreur GNSS : n’importe laquelle améliore une campagne sans RTK.
Pour viser le sous-mètre, prendre l’orthophoto très haute résolution ou le PCRS, plus nets.</p>
<h2 id="conclusion">En pratique</h2>
<ul>
<li><strong>Préférer une campagne RTK</strong> quand elle existe.</li>
<li>Sinon, <a href="recalage.html">recaler</a> avec des repères <strong>à moins de 100 m</strong> des objets à relever, au moins un par rue,
et un de plus après chaque changement de direction.</li>
<li>Lire le <strong>contrôle croisé</strong> : s’il est mauvais, rapprocher les repères.</li>
<li><a href="precision.html#cap">Caler le cap</a> avant : le recalage ne fait pas tourner les photos.</li>
</ul>
<p>Cet essai porte sur peu de lieux, un seul modèle de caméra et deux campagnes sans RTK ; les marques ont été pointées à
l’écran, pas levées sur le terrain.</p>
<h2 id="mesures">Toutes les mesures</h2>
<p><em>Avance</em> et <em>Travers</em> décomposent l’erreur le long du trajet et en travers ; <em>Repères</em> et <em>Retard</em> disent
ce qui reste après chacune des deux corrections. <a href="assets/data/essai-localisation.csv">Télécharger le tableau (CSV)</a>.</p>
""" + table(["Campagne", "Distance", "Erreur", "Avance", "Travers", "Vitesse", "Repères", "Retard"], location_rows()) + """
<p><small>Photos : Panoramax ; nassigny (licence etalab-2.0) ; Cayenne17, Carto'Cité et Pierre Beyssac (CC-BY-SA 4.0), y compris les
images qui en sont tirées. Orthophotos et PCRS : IGN et partenaires, Géoplateforme.</small></p>
""",
)
location_csv()

PAGES["essai-terrain.html"] = (
    "Test 2 : hauteurs sur le terrain",
    """
<p>Les hauteurs calculées par l'extension depuis les photos, comparées à un mètre sur place : <strong>boulevard Rouget
de Lisle à Montreuil (93)</strong>, sur du mobilier urbain.</p>
<blockquote><p><strong>2 cm d'écart médian</strong> avec le mètre, et les 15 objets à moins de 8 cm.</p></blockquote>
<h2 id="protocole">Comment</h2>
<ul>
<li>Photos 360° du 11/08/2026, déjà publiées sur Panoramax.</li>
<li>Pour chaque objet, le <strong>pied</strong> et le <strong>sommet</strong> sont pointés sur une seule photo ;
l'extension en déduit la hauteur avec le terrain LiDAR HD.</li>
<li>Hauteur de caméra : <strong>1,70 m</strong>, déduite d'un passage piéton, sans mesure sur les objets contrôlés.</li>
<li>Objets à une distance de 2 à 6 m de la caméra, puis mesurés au mètre sur place.</li>
</ul>
<h2 id="mesures">Les mesures</h2>
""" + table(["N°", "Pointé", "Objet", "Extension", "Au mètre", "Écart"], field_rows()) + """
<p>Les numéros sont ceux de la <a href="terrain/montreuil/">fiche de terrain</a>. Les autres objets de la campagne ne
sont pas retenus : trois n'ont pas pu être observés sur place, un abribus avait ses repères mal placés, et un panneau de
plus de 3 m ne pouvait pas être mesuré de façon fiable au mètre.</p>
<h2 id="conclusion">Conclusion</h2>
<p><strong>La mesure dans les photos est fiable.</strong> Depuis une seule photo, l'extension donne la hauteur du
mobilier urbain à quelques centimètres près :</p>
""" + table(["Sur les 15 objets", "Écart avec le mètre"], [
        ["Écart médian", "<strong>2 cm</strong> (2 %)"],
        ["À 5 cm ou moins", "11 objets sur 15"],
        ["Plus grand écart", "7,5 cm (moins de 7 %)"],
        ["Tendance à surestimer ou sous-estimer", "aucune (moins de 1 cm en moyenne)"],
    ]) + """
<p>C'est largement suffisant pour <strong>inventorier du mobilier, dresser un état des lieux ou préparer une
visite</strong>. Un simple passage piéton suffit à régler la hauteur de caméra, et la prise en compte du relief avec le
LiDAR HD ramène l'écart médian de 5 cm (sol supposé plat) à 2 cm.</p>
<p><small>Photos : Panoramax, nassigny, licence etalab-2.0. Terrain : IGN, Géoplateforme.</small></p>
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
<li>Facultatif : un <a href="#recalage">recalage</a> corrige les positions de prise de vue.</li>
</ol>
<p>La visée unique dépend de la <a href="#etalonnage">hauteur de la caméra</a>, qui s'étalonne sur une dimension connue.</p>
<p>Il s'agit d'intersection de directions à partir de centres de prise de vue et d'orientations <em>publiés</em> : pas
d'aérotriangulation, pas d'ajustement de faisceaux, pas d'auto-calibration.</p>
<h2 id="restitution">Préparer la restitution</h2>
<p>Extraire des objets de ces photos est une <strong>restitution photogrammétrique par intersection</strong> de
directions : il n'y a pas de vision stéréoscopique. On prépare les mêmes choses qu'en photogrammétrie.</p>
""" + table(["Étape", "Ce que c'est ici", "Voir"], [
        ["Orientation interne", "Le modèle de l'objectif pour une photo plane ; rien à faire en 360°", "<a href='#objectif'>Objectif</a>, <a href='#etirees'>images étirées</a>"],
        ["Orientation externe", "Position et cap publiés, inclinaison, hauteur de la caméra", "<a href='#inclinaison'>Inclinaison</a>, <a href='#etalonnage'>étalonnage</a>"],
        ["Stéréopréparation", "Les points d'appui : des repères au sol pointés sur une orthophoto ou un plan", "<a href='#recalage'>Recalage</a>"],
        ["Contrôle", "Troisième visée, contrôle croisé des repères", "<a href='#controle'>Contrôles</a>"],
    ]) + """
<p>Les valeurs publiées avec les photos par StreetCam2Panoramax arrivent prêtes : voir le
<a href="contrat.html">contrat d'échange</a>.</p>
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
<p>Point principal au centre, pas de distorsion. Ce modèle n'est employé que si aucun modèle d'objectif ne convient.</p>
<h3 id="objectif">Photo plane avec un modèle d'objectif</h3>
<p>Un objectif grand angle ne dessine pas comme un sténopé : sur une HERO11 en champ Large (champ horizontal réel
109°), le modèle précédent, avec le champ de 102° publié par la photo, se trompe jusqu'à 3°. Un <strong>modèle
d'objectif</strong> est au format des caméras d'<a href="https://opensfm.org/docs/geometry.html">OpenSfM</a>
(<code>cameras.json</code>), aussi écrit par OpenDroneMap. Projections lues : <code>perspective</code>,
<code>brown</code>, <code>fisheye</code> et <code>fisheye_opencv</code>. Les panoramas 360° sont assemblés par
l'appareil : ils n'ont pas besoin de modèle.</p>
<p>Le modèle est pris, dans cet ordre :</p>
<ol>
<li>celui choisi à la ligne <strong>Objectif</strong> du panneau (ou <em>Sans correction</em>) ;</li>
<li>celui <strong>envoyé avec la photo</strong>, dans son tag <code>camera:distortion</code> (ce que fait
<a href="https://github.com/IGNF-Xavier/StreetCam2Panoramax">StreetCam2Panoramax</a> depuis sa version 0.9) ;
une photo étirée porte à la place un tag <code>camera:warp</code>, décrit ci-dessous ;</li>
<li>un modèle local (importé ou fourni) fait pour cet appareil et ces proportions d'image, <strong>après votre
confirmation</strong>.</li>
</ol>
<p>La confirmation est demandée une fois par <strong>campagne</strong> (appareil, auteur, jour) : un même appareil a pu
être réglé autrement un autre jour. L'encadré rappelle ce que disent les photos (appareil, taille, focale, zoom
numérique) ; tant que vous n'avez pas répondu, aucun modèle n'est appliqué et aucune visée n'est prise sur ces photos.
<strong>Sans modèle reconnu, rien n'est bloqué</strong> : continuez, ou importez un <code>cameras.json</code>. Chaque
objet garde dans son champ <code>objectif</code> le modèle appliqué, « Sans correction » ou « Aucun modèle d'objectif
reconnu ».</p>
<h3 id="etirees">Photos étirées : SuperView, HyperView</h3>
<p>Une image étirée ne suit aucune de ces projections. À partir de sa version 1.0.1, StreetCam2Panoramax lui joint un tag
<code>camera:warp</code> : le plugin défait l'étirement par le polynôme du tag, puis applique la caméra de l'image non
étirée. Rien n'est à choisir ; <em>Sans correction</em> reste possible à la ligne <strong>Objectif</strong>. Sans tag
lisible, aucun modèle n'est appliqué et l'objet le dit.</p>
<h3 id="importer">Importer un modèle, modèles fournis</h3>
<p>Pour des photos sans tag, <strong>Importer…</strong> ajoute un <code>cameras.json</code> à votre profil QGIS et
l'associe à l'appareil affiché ; l'association ne remplace pas le modèle que d'autres photos portent. Les objectifs
importés dans StreetCam2Panoramax sur le même ordinateur sont aussi proposés.</p>
<p>Modèles fournis : GoPro HERO11 Black en vidéo 16:9, champ Large, HyperSmooth actif ; et, en photo 4:3, les GoPro HD2,
HERO4 Silver et Black, HERO5 Black, HERO10 Black et la GitUp Git2, tirés de <a href="https://lensfun.github.io">Lensfun</a>
(CC BY-SA 3.0), approximatifs surtout dans les coins. Les photos ne disent pas leur champ de vue réel : en mode
Linéaire, ou en SuperView sans tag <code>camera:warp</code>, choisissez <em>Sans correction</em> ou un autre modèle.
StreetCam2Panoramax 0.9.0 joignait à ces images étirées un modèle radial, qui ne les décrit pas : il est ignoré.</p>
<pre><code>{
  "gopro hero11 black 1920 1080 fisheye_opencv": {
    "projection_type": "fisheye_opencv", "width": 1920, "height": 1080,
    "focal_x": 0.4985, "focal_y": 0.4985, "c_x": 0.0, "c_y": 0.0,
    "k1": 0.0354, "k2": 0.0561, "k3": -0.0509, "k4": 0.016,
    "make": "GoPro", "camera_model": "HERO11 Black"
  }
}</code></pre>
<p>Focales et point principal sont des fractions du plus grand côté de l'image, l'axe y vers le bas. La clé
<code>name</code>, facultative, donne le nom affiché.</p>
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
<p>γ est l'angle d'intersection ; σθ vaut 1,5° par défaut (pointé et cap). σpos est la précision publiée avec la photo
(<code>quality:horizontal_accuracy</code>), la moins bonne des photos visées ; à défaut, la valeur du panneau, 4 m. La
ligne <strong>Position du cliché</strong> du panneau la montre, et signale un RTK fixé, qui donne quelques centimètres.</p>
<p><strong>Visées de campagnes différentes.</strong> Les photos d'une même campagne se trompent ensemble : leur erreur
compte une fois. Deux campagnes se trompent chacune de leur côté, et σpos devient :</p>
<pre><code>Pi    = somme des (I − u·uᵀ) des rayons de la campagne i ;   P = somme des Pi
σpos² = Σ σi² / 2 · ‖P⁻¹·Pi‖²</code></pre>
<p>σi est la précision la moins bonne de la campagne i. À angle droit, rien ne change ; à 30°, l'erreur double. Le
résultat n'est jamais meilleur que la moins bonne des précisions.</p>
<h3 id="contradiction">Deux visées qui se contredisent</h3>
<p>Deux rayons se croisent toujours sur la carte. Mais chacun dit aussi à quelle altitude passe le détail visé :</p>
<pre><code>z = altitude du terrain sous la prise de vue + H + d · tan α</code></pre>
<p>La hauteur de caméra H est la même pour les deux photos d'un même appareil et disparaît de la différence. Au-delà de
<strong>0,35 m</strong>, ou de deux écarts-types quand la géométrie est moins favorable, l'extension avertit que les deux
visées ne portent sans doute pas sur le même détail. Ce contrôle ne voit pas tout : deux potelets voisins de même
hauteur ne se distinguent pas.</p>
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
<h2 id="recalage">Recalage de la position</h2>
<p>Un repère donne un décalage en mètres : sa place pointée sur la référence, moins sa place calculée depuis la position
<em>publiée</em> (une visée avec le terrain, ou deux visées croisées). Ce décalage est ajouté aux positions de prise de
vue ; cap et inclinaison ne changent pas.</p>
<pre><code>Δ = P_référence - P_calculée          (est, nord)
S_recalée = S_publiée + Δ(heure)</code></pre>
""" + table(["Situation de la photo", "Décalage appliqué"], [
        ["Entre deux repères (à moins de 10 min)", "Interpolation linéaire selon l'heure de prise de vue ; les repères d'un même arrêt (10 s, 30 m) sont moyennés"],
        ["D'un seul côté des repères", "Celui du repère le plus proche dans le temps"],
        ["Sans heure de prise de vue", "Moyenne pondérée par l'inverse du carré de la distance"],
        ["Aucun repère à moins de 200 m et 10 min", "Aucun : la position publiée est gardée"],
        ["Position RTK fixée", "Aucun"],
    ]) + """
<p><strong>Contrôle croisé.</strong> À partir de trois endroits, chacun est retiré à son tour, son décalage prédit par
les autres, et l'écart avec sa mesure donne la médiane et le maximum affichés. C'est une indication, pas une précision
garantie : la <code>precision_m</code> des objets reste celle annoncée avec les photos.</p>
<p>Les repères sont gardés dans la table <code>campagnes_photos</code> (<code>recalage_reperes</code>,
<code>recalage_reference</code>, <code>decalage_est_m</code>, <code>decalage_nord_m</code>,
<code>recalage_mesures</code>), et chaque visée déplacée garde son <code>decalage</code> : le recalage peut être refait
ou retiré sans cumul.</p>
<h2 id="adresse">Adresse</h2>
<ol>
<li>Les parcelles cadastrales à moins de 20 m de l'objet, de la plus proche à la plus lointaine (trois au plus).</li>
<li>Les adresses que la BAN-PLUS rattache à la parcelle, de la <strong>même commune</strong> qu'elle (les liens sont tracés à la proximité et traversent la rue là où elle fait limite) ; la plus proche de l'objet, à moins de 50 m.</li>
<li>À défaut, le géocodage inverse de la Géoplateforme ; hors de France, Nominatim, sans code INSEE.</li>
</ol>
<p>Les couches sont interrogées par emprise, en trois requêtes d'environ 0,2 s : les filtrer par identifiant prend
plusieurs secondes.</p>
<h2 id="hauteur">Hauteur d'un objet</h2>
<pre><code>h = d · (tan α_sommet - tan α_pied)</code></pre>
<p>Les deux angles viennent de la même photo : l'altitude de la caméra s'élimine. La distance <i>d</i> est celle calculée
pour le pied ; en visée unique, elle dépend de H, et la hauteur de l'objet lui est donc proportionnelle. Un avertissement
s'affiche quand le sommet visé s'écarte de l'aplomb du pied de plus de 15 cm, ou de 8 % de la hauteur.</p>
""" + table(["Position obtenue par", "Incertitude affichée sur la hauteur"], [
        ["Visée unique", "h · σ_radial / d + d · σθ (l'erreur GNSS déplace ensemble caméra et objet)"],
        ["Deux visées ou plus", "h · σ / d + 0,5 m"],
    ]) + """
<h2 id="controle">Contrôles</h2>
""" + table(["Paramètre", "Seuil"], [
        ["Base entre deux prises de vue", "≥ 0,75 m"],
        ["Angle d'intersection", "refus sous 12°, alerte sous 20°"],
        ["Distance à l'objet", "alerte au-delà de 60 m, refus au-delà de 250 m"],
        ["Hauteur de caméra déduite de deux visées", "alerte au-delà de 4,5 m : le point serait sous le sol"],
        ["Visée unique", "site ≤ -2°, alerte au-delà de 15 m, refus au-delà de 40 m"],
    ]) + """
<h2 id="vues">Vues conseillées</h2>
<p>Après la première visée, les prises de vue voisines sont classées selon l'angle d'intersection qu'elles donneraient sur
la plage où l'objet se trouve vraisemblablement (5 à 30 m de la trajectoire, resserrée autour de la distance au sol quand
le terrain la donne). Au-delà de 45°, la plus proche l'emporte. Les photos à moins de 3 m de la première sont écartées.</p>
<h2 id="campagnes">Quelle photo d'abord</h2>
<p>Autour de la photo affichée (25 m), la liste des prises de vue retient la plus proche de chaque campagne, la plus
récente en tête. <strong>Continuer tout droit</strong> cherche, entre 1,5 et 25 m et à 45° au plus du cap suivi, une
photo d'une autre séquence.</p>
<h2 id="donnees">Données produites</h2>
<ul>
<li>Géométries dans le système de la couche cible (reprojection depuis WGS 84). Les couches créées prennent le système du projet.</li>
<li>Points, multipoints, lignes et surfaces, avec ou sans Z.</li>
<li><strong>Z</strong> : altitude du terrain au point (NGF avec les modèles IGN) ; plus la hauteur si la visée au sommet
est demandée avant la saisie. Sans terrain, Z relatif au pied de l'objet.</li>
</ul>
<h2 id="cibles">Quelles couches reçoivent les objets</h2>
<ul>
<li>Une couche reçoit des objets quand elle est <strong>cochée</strong> ; sans choix de votre part, quand elle est faite
pour la saisie (elle a un champ <code>url_photo</code>). Le choix est gardé dans le projet (propriété de couche
<code>panoramax/target</code>).</li>
<li>Son <strong>modèle</strong> se lit au nom de sa table dans le GeoPackage : renommer la couche dans QGIS ne change
rien.</li>
<li>Deux types sont des <strong>doublons</strong> quand ils ont le même libellé (accents et casse ignorés) et la même
géométrie dans deux modèles différents : le modèle le plus haut l'emporte. Les couches d'aucun modèle ne sont jamais
masquées.</li>
<li>Les couches à créer vont dans le GeoPackage de celles déjà relevées ; à défaut dans <code>releve_AAAA-MM-JJ.gpkg</code>, à côté
du projet, ou dans <code>Documents/Panoramax</code> si le projet n'est pas enregistré.</li>
</ul>
<h2 id="champs">Champs des couches créées</h2>
""" + table(["Champ", "Contenu"], [
        ["<code>adresse</code>, <code>code_postal</code>, <code>code_insee</code>, <code>commune</code>", "<a href='#adresse'>Adresse de la parcelle</a> ; OpenStreetMap hors de France"],
        ["<code>hauteur</code>", "Hauteur mesurée, en mètres"],
        ["<code>precision_m</code>", "Précision planimétrique estimée, en mètres"],
        ["<code>methode</code>", "Visée unique ou intersection, avec le nombre de visées"],
        ["<code>date_photo</code>, <code>url_photo</code>, <code>source</code>", "Traçabilité vers les photos"],
        ["<code>photos_sources</code>", "<a href='fiche.html#photos'>Toutes les photos visées</a> : adresse, date et heure, direction, en JSON"],
        ["<code>campagne</code>, <code>hauteur_camera_m</code>", "<a href='camera.html#conserve'>Campagne</a> de la photo et hauteur de caméra utilisée"],
        ["<code>objectif</code>", "Photos planes : <a href='#objectif'>modèle d'objectif</a> appliqué, ou son absence"],
        ["<code>recalage</code>, <code>recalage_m</code>", "Ce que le <a href='#recalage'>recalage</a> a fait à l'objet, et de combien"],
        ["<code>campagne_*</code>", "Attributs de la campagne joints à l'objet"],
        ["<code>calcul_campagnes</code>", "Réglages de chaque campagne, quand les visées viennent de plusieurs"],
        ["<code>visees</code>", "<a href='#visees'>Les visées</a> qui ont donné l'objet, en JSON"],
        ["PCRS : <code>precisionPlanimetrique</code>", "Classe 002, 005, 010, 040, 150 ou 999 (au-delà de 150 cm)"],
        ["PCRS : <code>thematique</code>, <code>qualiteCategorisation</code>, <code>dateLeve</code>, <code>idObjet</code>", "Valeurs par défaut de la couche, date de la photo, UUID"],
    ]) + """
<p>Ces champs sont aussi alimentés dans vos couches lorsqu'ils y existent sous le même nom. Une couche d'un GeoPackage
créé avec une version précédente reçoit les champs <code>objectif</code>, <code>visees</code>,
<code>photos_sources</code>, <code>recalage</code> et <code>recalage_m</code> à la première saisie.</p>
<h2 id="visees">Les visées conservées</h2>
<p>Le champ <code>visees</code> garde, pour chaque sommet de la géométrie, les visées et le sommet mesuré : photo, position
de prise de vue, azimut, site, précision ; et pour l'objet la hauteur de caméra, la correction de cap et l'objectif.</p>
<p>Il garde aussi le pixel cliqué, ce qui permet de tout recalculer avec de meilleures valeurs. Le format (version 2)
est décrit dans le <a href="contrat.html#champ-visees-version-2">contrat d'échange</a>.</p>
<p>Le champ n'a pas de longueur limitée dans un GeoPackage. Un shapefile le tronquerait à 254 caractères.</p>
<h2 id="services">Services</h2>
""" + table(["Service", "Usage"], [
        ["API Panoramax (STAC)", "Photos, position, cap, inclinaison, champ de vue"],
        ["<code>data.geopf.fr/altimetrie</code>", "Terrain : <code>ign_lidar_hd_mnt_mono_wld</code>, puis <code>ign_rge_alti_wld</code> là où le LiDAR HD manque"],
        ["<code>data.geopf.fr/wfs/ows</code>", "Adresse : parcelles <code>PARCELLAIRE_EXPRESS</code>, liens <code>BAN-PLUS:lien_adresse_parcelle</code>, adresses <code>BAN.DATA.GOUV:ban</code>"],
        ["<code>data.geopf.fr/wmts</code>, <code>data.geopf.fr/wms-r/wms</code>", "Orthophoto très haute résolution, BD ORTHO et PCRS public, comme références du recalage"],
        ["<code>data.geopf.fr/geocodage/reverse</code>", "Index <code>address</code>, puis <code>parcel</code>, quand aucune parcelle adressée n'est trouvée"],
        ["<code>nominatim.openstreetmap.org</code>", "Hors de France. Une requête par seconde au plus ; données © les contributeurs d'OpenStreetMap, licence ODbL"],
    ]) + """
<p>Un raster d'altitude du projet peut remplacer les modèles IGN. Hors de France, choisissez-en un ou travaillez avec deux visées.</p>
<p>Altitude et adresse sont lues en arrière-plan. Quand un service de la Géoplateforme ne répond pas, l'extension le
dit, le laisse de côté une minute et la saisie continue : deux visées se passent du terrain, l'adresse se complète
ensuite.</p>
<h2 id="traitements">Traitements Processing</h2>
<p>La saisie lance ces mêmes algorithmes ; ils s'utilisent dans la boîte à outils, le modeleur ou en script.</p>
""" + figure("traitement-visees", "Positionner des objets à partir de visées.") + """
<h3 id="create">panoramax2vector:create_layers</h3>
""" + table(["Paramètre", "Rôle"], [
        ["<code>MODEL</code>", "0 mobilier urbain, 1 PCRS 2.0"],
        ["<code>MODEL_FILE</code>", "Fichier JSON, qui remplace <code>MODEL</code>"],
        ["<code>CRS</code>", "Système des couches"],
        ["<code>OUTPUT</code>", "GeoPackage, complété s'il existe"],
    ]) + """
<h3 id="locate">panoramax2vector:locate_from_aims</h3>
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

resultat = processing.run("panoramax2vector:locate_from_aims", {
    "INPUT": "visees.gpkg|layername=visees",
    "CAMERA_HEIGHT": 1.6,
    "USE_IGN": True,
    "OUTPUT": "objets.gpkg",
})</code></pre>
<h3 id="geocode">panoramax2vector:geocode</h3>
<p>Ajoute <code>adresse</code>, <code>code_postal</code>, <code>code_insee</code> et <code>commune</code> à une couche
quelconque. <code>OVERWRITE</code> remplace les valeurs déjà présentes.</p>
<h3 id="recompute">panoramax2vector:recompute_from_aims</h3>
<p>Recalcule la géométrie et la hauteur des objets à partir de leur champ <code>visees</code>, après un étalonnage ou un
calage du cap. La couche en entrée n'est pas modifiée.</p>
<pre><code>processing.run("panoramax2vector:recompute_from_aims", {
    "INPUT": "saisie.gpkg|layername=mobilier",
    "CAMERA_HEIGHT": 1.72,      # absent : la hauteur gardée avec chaque objet
    "HEADING_SHIFT": 0.0,       # degrés ajoutés aux azimuts
    "USE_IGN": True,
    "OUTPUT": "TEMPORARY_OUTPUT",
})</code></pre>
<h3 id="import-lens">panoramax2vector:import_lens</h3>
<p>Ajoute les caméras d'un <code>cameras.json</code> (<code>INPUT</code>) aux <a href='#objectif'>modèles d'objectif</a> du profil QGIS.</p>
<h3 id="calibrate">panoramax2vector:calibrate_camera_height</h3>
<p>Entrée : des points avec <code>measure_id</code>, <code>azimuth</code> et <code>elevation</code>. Une largeur demande trois
points par mesure (deux sur un bord, puis un sur l'autre) et le paramètre <code>WIDTH</code>. Un objet en demande deux
(pied, puis sommet) avec une colonne <code>height</code> (hauteur réelle) et, facultativement, <code>ground</code> (Δz).
Sorties <code>CAMERA_HEIGHT</code>, <code>SPREAD</code>, <code>MEASURES</code>.</p>
<h3 id="register">panoramax2vector:register_campaign</h3>
<p>Ajoute ou met à jour la ligne d'une campagne dans la table <code>campagnes_photos</code> d'un GeoPackage
(<code>DATABASE</code>, <code>CAMPAIGN</code>, puis les valeurs à écrire).</p>
<h3 id="fix">panoramax2vector:apply_position_fix</h3>
<p>Déplace les objets selon le recalage de leur campagne, à partir des champs <code>campagne</code> et
<code>visees</code>. La couche en entrée n'est pas modifiée ; relancer le traitement sur son résultat ne change rien.</p>
<pre><code>processing.run("panoramax2vector:apply_position_fix", {
    "INPUT": "saisie.gpkg|layername=mobilier",
    "CAMPAIGNS": "saisie.gpkg",   # la table des campagnes et ses repères
    "OUTPUT": "TEMPORARY_OUTPUT",
})</code></pre>
<h3 id="check">panoramax2vector:check_position_fix</h3>
<p>Le contrôle croisé d'une campagne (<code>CAMPAIGNS</code> et <code>CAMPAIGN</code>) : un point par endroit mesuré, et
les sorties <code>STOPS</code>, <code>CHECKED</code>, <code>MEDIAN</code>, <code>MAX</code>.</p>
<h3 id="compare">panoramax2vector:compare_positions</h3>
<p>Compare des objets à des points de référence (un levé, des points pris sur le PCRS) : un trait par paire, l'écart
médian, le plus grand, le décalage commun et la dispersion qui reste une fois celui-ci retiré. Les paires se font par
un champ commun (<code>FIELD</code>) ou au plus près (<code>REACH</code>).</p>
<h3 id="terrain">panoramax2vector:terrain_altitude</h3>
<p>Ajoute à des points leur altitude IGN et le modèle qui l'a donnée.</p>
<h3 id="detect">panoramax2vector:detect_objects</h3>
<p>Propose des objets à partir des cadres publiés avec les photos d'une emprise (<code>EXTENT</code>,
<code>INSTANCE</code>). <code>CAMPAIGNS</code> désigne un GeoPackage de saisie, pour reprendre la hauteur de caméra,
le cap et le recalage de chaque campagne. <code>MIN_VIEWS</code> et <code>MIN_CONFIDENCE</code> écartent les
détections isolées ou incertaines. Un objet cadré sur une seule photo est placé par son pied, de façon approchée :
ces positions sont des propositions à vérifier.</p>
<h3 id="surfaces">panoramax2vector:complete_surfaces</h3>
<p>Ajoute le quatrième coin aux polygones qui n'en ont que trois, en rectangle (angles droits, premier côté
conservé) ou en parallélogramme (<code>SHAPE</code>). Les autres polygones sont recopiés ; la couche d'entrée n'est pas
modifiée.</p>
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
        ["Précision absolue : celle du GNSS des photos, 4 à 12 m sur les <a href='test-localisation.html'>campagnes sans RTK mesurées</a>", "L'objet est décalé sur la carte ; ses dimensions restent bien meilleures",
         "<a href='recalage.html'>Recaler la position</a> sur un repère au sol ; préférer des photos levées en RTK"],
        ["Recalage : une translation, mesurée en quelques points", "Elle ne corrige ni un cap faux, ni les écarts entre deux repères ; une erreur de visée ou de pointé du repère se reporte sur tous les objets",
         "Caler le cap avant, poser au moins trois repères et lire le contrôle croisé"],
        ["Recalage : la référence a sa propre précision et sa propre date", "Une orthophoto n'est pas un plan topographique ; un marquage a pu être refait",
         "Pointer sur un PCRS quand vous en avez un, et choisir des marques stables"],
        ["Objets déplacés par le recalage", "Leur adresse reste celle de l'ancienne position", "Lancer <code>panoramax2vector:geocode</code> avec <code>OVERWRITE</code>"],
        ["Cap publié : celui du véhicule, pas toujours celui de l'image", "Le rayon passe toujours du même côté de l'objet",
         "Régler <strong>Correction d'azimut</strong> sur un objet visible sur la carte, avant de commencer une série"],
        ["Caméra sur casque, sac ou guidon", "Le cap change d'une photo à l'autre", "Choisir une séquence prise depuis un véhicule"],
        ["Inclinaison absente des métadonnées", "Altitude, hauteur et visée unique faussées ; un avertissement le signale",
         "Préférer des photos qui la déclarent ; pour la seule position, viser deux fois"],
        ["Deux photos proches dont le GNSS se contredit (rue encaissée)", "Deux visées placent moins bien l'objet qu'une seule ; l'avertissement ne se déclenche que si leurs hauteurs divergent",
         "Ajouter une troisième visée, ou comparer avec la visée unique et la BD ORTHO"],
        ["Visées de campagnes différentes", "Chaque passage a sa propre erreur de position : la précision annoncée en tient compte et se dégrade quand les visées se croisent sous un angle fermé",
         "Viser de préférence dans une même campagne, recaler chacune, ou contrôler avec une troisième visée"],
        ["Pas d'ajustement de faisceaux", "Positions et orientations sont prises telles que publiées",
         "Ajouter une troisième visée : le désaccord devient visible"],
    ]) + """
<h2 id="visee-unique">Visée unique et hauteur</h2>
""" + table(["Limite", "Effet", "Contournement"], [
        ["Hauteur de caméra rarement publiée", "En visée unique, distances et hauteurs sont fausses dans la même proportion",
         "<a href='camera.html'>Étalonner</a> sur un passage piéton ou un objet mesuré, ou "
         "<strong>La reprendre du dernier sommet</strong> après un point à deux visées"],
        ["Ni passage piéton ni objet mesuré dans la campagne", "Étalonnage impossible",
         "Utiliser une autre largeur connue sur la chaussée, saisir la hauteur si vous la connaissez, ou travailler avec deux visées"],
        ["Une campagne vaut un jour : un montage modifié en cours de journée n'est pas détecté", "Hauteur fausse sur une partie des photos",
         "Réétalonner après le changement, ou saisir la nouvelle hauteur"],
        ["La table des campagnes n'est écrite que dans un GeoPackage, pour une couche qui a le champ <code>campagne</code>",
         "Ailleurs, pas de table", "Créer les couches depuis un modèle"],
        ["Terrain lissé : bordures et petits dénivelés absents", "Un objet sur un trottoir surélevé est mal placé", "Viser deux fois"],
        ["Objet penché, ou sommet qui n'est pas à l'aplomb du pied", "Hauteur fausse ; signalé seulement si l'écart se voit de côté, pas s'il penche vers la caméra", "Suivre le repère d'aplomb ; contrôler depuis une photo de côté"],
        ["Pied ou sommet masqué dans la photo", "Pas de hauteur", "Changer de photo avec les flèches et reprendre l'objet"],
        ["Au-delà de 40 m, ou à moins de 2° sous l'horizontale", "La visée est refusée", "Choisir une photo plus proche, ou viser deux fois"],
    ]) + """
<h2 id="photos">Photos</h2>
""" + table(["Limite", "Effet", "Contournement"], [
        ["La recherche autour d'une photo est limitée à 25 m et aux photos que sert l'instance choisie", "Une rue couverte plus loin n'est pas proposée",
         "Cliquer sur la carte à l'endroit voulu"],
        ["Les vues conseillées et le repère attendu ignorent les masques", "Ils peuvent désigner un véhicule ou un mur",
         "Parcourir les photos voisines avec les flèches"],
        ["Photos planes sans tag <code>camera:distortion</code> ni modèle importé : quelques GoPro seulement sont fournies", "Erreur de plusieurs degrés loin du centre", "<a href='methodes.html#objectif'>Importer un modèle</a> de votre appareil ; sinon viser près du centre"],
        ["La rue a pu changer depuis la prise de vue", "Objet disparu ou ajouté",
         "Contrôler la date (champ <code>date_photo</code>) et vérifier sur place"],
    ]) + """
<h2 id="donnees">Données</h2>
""" + table(["Limite", "Effet", "Contournement"], [
        ["Les objets saisis avant la version 1.4.0 n'ont pas leurs visées", "Ils ne se recalculent pas", "Les ressaisir à partir du champ <code>url_photo</code>"],
        ["Adresse de la parcelle voisine de l'objet", "À un angle de rue ou devant une grande emprise, elle peut ne pas être celle attendue", "La corriger dans la fiche"],
        ["Terrain IGN limité à la France ; hors de France, adresse d'OpenStreetMap sans code INSEE", "Altitude relative",
         "Choisir un raster d'altitude du projet, ou viser deux fois ; la saisie de l'adresse reste libre"],
        ["Deux modèles qui nomment une table pareil (une copie modifiée, par exemple) partagent la couche", "La couche reçoit les champs et les valeurs des deux, sous le même nom",
         "Renommer la table dans l'éditeur de modèle pour les séparer"],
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
        ["<code>panoramax2vector/logic/</code>", "Géométrie, terrain, déroulé de la saisie, modèles de données, calage du cap"],
        ["<code>panoramax2vector/processing/</code>", "Traitements, appelés aussi par le panneau"],
        ["<code>panoramax2vector/service/</code>", "API Panoramax, altimétrie, géocodage"],
        ["<code>panoramax2vector/gui/</code>", "Visionneuse, panneau, affichage sur la carte"],
        ["<code>panoramax2vector/resources/models/</code>", "Modèles de données JSON"],
        ["<code>tests/</code>", "Tests unitaires et tests avec QGIS"],
        ["<code>site/</code>", "Cette documentation (<code>build.py</code>)"],
    ]) + """
<h2 id="tests">Tests</h2>
<pre><code>&amp; "C:\\Program Files\\QGIS 4.4.0\\bin\\python-qgis.bat" -m pytest tests -o addopts=""</code></pre>
<p>Ils ne touchent pas au réseau.</p>
<h2 id="traductions">Traductions</h2>
<p>Les messages sont en anglais dans le code ; <code>panoramax2vector_fr.ts</code> est lu au démarrage quand aucun fichier
compilé n'est fourni.</p>
<h2 id="paquet">Paquet</h2>
<pre><code>qgis-plugin-ci package 1.9.0-exp</code></pre>
<p>Retours et corrections : <a href="{REPO}/issues">tickets</a>. Code : <a href="{REPO}">dépôt</a>.</p>
""".replace("{REPO}", REPO),
)


PAGES["contrat.html"] = (
    "Contrat d'échange",
    markdown((HERE.parent / "contrat" / "CONTRAT.md").read_text(encoding="utf-8")),
)


PAGES["api-panoramax.html"] = (
    "API Panoramax et restitution",
    markdown((HERE.parent / "docs" / "api_panoramax.md").read_text(encoding="utf-8")),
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
<title>{title} · Panoramax2Vector</title>
<link rel="stylesheet" href="assets/css/site.css">
</head>
<body>
<input type="checkbox" id="menu" class="menu-toggle">
<header class="topbar">
<label for="menu" class="burger" aria-label="Menu">&#9776;</label>
<a class="brand" href="index.html">Panoramax2Vector</a>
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
