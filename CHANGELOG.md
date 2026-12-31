# CHANGELOG

The format is based on [Keep a Changelog](https://keepachangelog.com/), and this project adheres to [Semantic Versioning](https://semver.org/).

<!--

Unreleased

## version_tag - YYYY-DD-mm

### Added

### Changed

### Removed

-->
## 1.9.0-exp - 2026-12-31

### Added
- **Publier les tags** : dans l'onglet « Ce que l'on sait » de la campagne, la hauteur de caméra, l'objectif, le tangage et le roulis donnés ici et le recalage peuvent être publiés sur ses propres photos. Les tags qui changeraient sont montrés avant envoi ; les photos sont relues ensuite, et celles qui n'ont pas changé sont nommées et leurs tags peuvent être réessayés seuls. Aucune photo n'est envoyée : ni les fichiers, ni les positions ne sont modifiés.
- **Jalon accepté sans repère** : lecture du tag `position:skipped`, ajouté au contrat. Un tel jalon n'est plus réclamé.
- **Contrat** : tags `camera:video`, `position:accuracy`, `capture:frame`, `camera:motion` et `camera:heading` ; précision écrite après un recalage (`fixed_accuracy`) et forme des annotations de mesure ; identifiant `picture` dans `position:landmark` et `position:skipped` ; annotations de mesure `photogrammetry:role` ; règles de publication des corrections. Panoramax2Vector lit ces tags.
- **Fiabilité des photos** : un avertissement sous les photos signale une photo probablement floue (temps de pose et vitesse, rotation de la caméra) ou des réglages vidéo qui ne correspondent pas au modèle d'objectif.
- **Plus de croisements** : les photos qui regardent le point visé sont cherchées sur l'instance, y compris pour viser une fois de plus un point déjà placé.
- **Passages piétons annotés** : pendant l'étalonnage de la hauteur, un bouton mène aux photos de la séquence où l'instance en a encadré un.
- **Tags gardés avec la campagne** : ce qui a été lu sur les photos est conservé dans le GeoPackage, et sert si un tag est supprimé sur l'instance. C'est dit sous la photo, avec le nombre de photos concernées, et « Suivre l'instance » les oublie. Une photo qui porte un modèle d'objectif (`camera:distortion` ou `camera:warp`) n'en reprend aucun autre.
- **Contrat élargi** : traitements communs (point du sol visé, croisement, hauteur) et écrans communs (objectif, hauteur, recalage), avec leurs cas de référence. Champ facultatif `pixel` du tag `position:landmark`.

### Changed
- Aucune correction de cap n'est ajoutée à une photo dont le cap a été établi avant l'envoi (`camera:heading`).
- Un repère lu dans les tags se rattache à la photo que son identifiant désigne et prend son heure, le tag ne la donnant qu'à la seconde : le décalage recalculé est celui publié.
- **Écran Recalage** à l'image de celui de StreetCam2Panoramax : parcours en barre avec ses jalons numérotés, tableau des jalons et des repères, repères publiés listés comme liste de départ, mires violettes et loupe sur la photo, point pointé, point calculé et écart sur la carte, clic sur la carte pour aller à un jalon, « Passer ce jalon » et « Prochain à faire ». Un repère visé sur une seule photo demande une hauteur de caméra connue.
- **Onglet Modèles** : on coche un ou plusieurs modèles, avec leur priorité, puis on relève avec eux.
- **Précision entre campagnes** : quand les visées d'un objet viennent de campagnes différentes, leurs erreurs de position, indépendantes, entrent dans la précision annoncée. Elle ne change pas pour une seule campagne.

- **Précision des objets** : chaque photo apporte la sienne (`position:accuracy`, sinon celle de l'instance) ; à trois visées ou plus, les plus sûres pèsent davantage. Une hauteur mesurée plusieurs fois et l'incertitude d'inclinaison déclarée entrent dans le calcul.
- Les annotations qui encadrent une mesure ne sont plus proposées comme objets.

### Removed
- Du recalage : « Désactiver », « Repointer », « Retirer le calage » et « Terminé ». Un repère faux se retire puis se repointe.

### Fixed
- Une photo plane recentrée près de son bord ne laisse plus de bande noire.

## 1.8.0-exp - 2026-12-31

### Added

- When the next picture does not see the object well, the best view takes its place, turned towards it, ahead or behind.
- A view is also advised when the first aim is above the horizon or barely below it: the usual 5 to 30 m are then looked at.
- Sign in to a Panoramax instance from the settings, through the web browser (the password is never typed in QGIS, and the token is deleted once the account is known): the user's own campaigns are then drawn in blue on the map, the others faded, with an option to show only theirs.
- Blocks of the panel are framed, and a visible line separates the pictures from the panel.
- The Panoramax style of the map layer is read on Windows (the pictures were drawn in random colours).
- Above the second picture, a menu says which campaign it is from and offers the others which see the object, with their distance.
- A suggested second view is never more than 30 m from the first shot, and one of another campaign says so.
- Aims of two campaigns whose cameras are at different heights are no longer said to contradict each other.
- One toolbar button opens and closes the photos and the capture panel; "Photos only" puts the panel away without losing what is being captured. The menu keeps two entries, and the instance is chosen in the settings.
- A "Campaign" tab says what is known of the campaign of the picture on screen (lens, pitch and roll, camera height, shot position) and from where, and leads to what is missing.
- Pitch and roll of a picture measured on two vertical edges or more, or typed; they come before what the picture declares, are kept in `campagnes_photos_prises` (`attitude_mesuree`) and are used by the objects proposed from annotations.
- The values of a lens can be typed, starting from a known model.
- Stretched pictures (SuperView, HyperView): a `warp.json` can be imported, or read from the folder shared with StreetCam2Panoramax, even for pictures which carry no tag; a picture can be declared stretched when nothing says it.
- Calibrations carried by the tags of the pictures, as StreetCam2Panoramax sends them: `camera:attitude`, `camera:height`, `position:shift` and `position:landmark` (several values per key). An unreadable tag, or one of another version, is left aside and the reason is shown.
- Tilt read from, in this order, `camera:attitude`, `pers:pitch` / `pers:roll`, then the EXIF/XMP fields of the camera (never added up).
- Camera height of a tag used after what was entered, calibrated or recorded in the GeoPackage here; when both differ, the gap is shown.
- Position fix of the tags applied to aims and to the objects proposed from annotations; landmarks set in the plugin replace it for the whole campaign.
- A camera tag of a flat picture which cannot be used (`camera:distortion`, `camera:warp`) says why.
- `contrat/`: reference cases of the interface with StreetCam2Panoramax (tags, lenses, directions, camera height, position fix, route).
- Camera height noted with each aim (`hauteur_m` in `visees`): a second view showing another campaign uses its own.
- Recomputing from aims gives a camera height or a turn to the aims of one campaign only; it has to be named when the objects come from several.
- An object aimed at from several campaigns is computed with the settings of each camera (height, heading correction, lens, position fix), with a warning; they are noted in the new `calcul_campagnes` field of the objects.
- Each aim keeps the pixel clicked, the lens, the tilt and the heading of the picture (`visees` version 2): recomputing starts from the pixel.
- Recomputing from aims can read the flat pictures of a campaign with another lens, and go back to the one of the click.
- A second table of the GeoPackage, `campagnes_photos_prises`, keeps the tilt and the position fix applied to each picture aimed at.
- The lens model chosen for a campaign is kept whole in the GeoPackage, and read on another computer; so is the heading correction.
- The panel says when the values of a campaign stay on this computer for lack of a GeoPackage.
- A landmark can be set aside: it is kept and no longer counts.
- Guided position fix, in the "Position fix" part of the Campaign tab: the route of the sequence is drawn on the map, coloured by how well it is covered, with milestones every 150 to 200 m and after turns; landmarks are pointed again, disabled or deleted from a list, the doubtful ones are flagged, and the recompute can be seen before it is applied.
- Each captured feature is joined to the row of its campaign (`campagne_*` columns), and each picture listed in `photos_sources` says its campaign.
- A GeoPackage layer of the user can be given the campaign on request.
- "How to?" steps on each screen, and a Help button opening the page of the guide for the screen shown.
- `contrat/CONTRAT.md`: the text of the interface with StreetCam2Panoramax, published as a page of the documentation.

### Changed

- The interface follows the charter shared with StreetCam2Panoramax: the blues of Panoramax, one look for each kind of action with an icon on each button, texts never squeezed.
- A position fix leaves the geometries retouched by hand as they are.
- The survey page says what each model covers and lists its layers, then where to save: a new dated file, which overwrites nothing, or an earlier survey to continue. "Start surveying" stays in sight and says what it will create.
- In the Campaign tab, "Start capturing" becomes the main button once the lens, the tilt and the camera height are known.

- Objects captured by an earlier version keep their geometry but are no longer recomputed nor moved by a position fix: their aims have no pixel.
- Landmarks are named objects in `recalage_reperes`; those of an earlier version cannot be read and are left as they are.
- Settings saved under the former name of the plugin, Panoramax, are no longer brought over.

### Fixed

- Objects proposed from annotations are read with the lens chosen for the campaign, as a click is; a stretched picture gives some when its `camera:warp` is used.
- A picture without `pers:interior_orientation` no longer fails to load; twice as wide as high, it is read as a 360° one, in both views.
- The folder shared with StreetCam2Panoramax follows `XDG_CONFIG_HOME`; a stretched entry without settings there no longer hides the other cameras of its file, and what is left aside is named with its reason under the lens list of flat pictures, and in the log.
- A picture of another campaign in the second view is read with its own heading correction, and the position fix of a campaign only moves the aims made in it.
- Landmarks which cannot be read are said and left as they are instead of being taken for none; aims of an unknown version are not rewritten.
- A closed controller no longer answers the layer changes of its panel (access violation seen in the tests under QGIS 4.4).

### Removed

- The window registering an instance with a token, replaced by signing in from the settings.

## 1.7.1-exp - 2026-12-30

### Changed

- The plugin is now called **Panoramax2Vector**, its folder `panoramax2vector` and its processing provider `panoramax2vector` (`panoramax2vector:detect_objects`...): models and scripts calling the former `panoramax:` algorithms must be updated.
- It installs as a new plugin: uninstall the former `Panoramax` one. Settings, imported data models and lens files are copied under the new name. Saved projects and captured layers keep working.

### Fixed

- Position fix of a surface closed from three corners: the first corner and the computed one were moved by the shift of another corner when the fix drifted between the aims.

## 1.7.0-exp - 2026-12-30

### Added

- **Panoramax annotations**: the objects boxed in the pictures of the area (signs detected by the instance, boxes of the contributor) are reviewed one by one in the capture tab; the boxes are drawn on the pictures. New algorithm **Propose objects from Panoramax annotations** (`panoramax:detect_objects`).
- Surfaces of which only three corners can be aimed at are closed as a rectangle or a parallelogram, from one picture when it holds all three; surface layers record `surface_m2`. New algorithm **Close surfaces from three corners** (`panoramax:complete_surfaces`).
- **Seen on this picture only**: after a first aim, the point is put on the ground without a second picture.
- Height of an object asked after its foot, and skipped for types drawn flat.
- Bike box in the street furniture model (1.2), sign code and plate fields.

### Changed

- QGIS 3.44 LTR or later is required, QGIS 4 included (3.28 before).
- The buttons of the capture sit under the pictures, with the icons of QGIS; what to do now is said above them.
- On a map which locates nothing (empty project, whole world), the layers are created at the first picture, in the coordinate system of the place.
- Numbers in messages use the decimal separator of the locale.
- Long lists of captured objects and found objects are much faster.

### Fixed

- Crash under QGIS 4 (PyQt6) when a panel was laid out.
- Occasional crash of **Move objects by the position fix** when the layer was removed while the task ran.
- Layers created in the wrong UTM zone from a world view.
- Algorithms given unreadable input (GeoPackage, landmarks, geometries) now say what is wrong instead of failing with a Python error.
- Clipped button (also when its label grows), overlapping distance labels and an empty coloured band under the pictures.
- Suggested views of flat pictures: only those whose frame holds the expected spot are offered; a shot with the object behind the camera could be proposed.
- A processing which fails in the background now writes its reason in the Panoramax log, where the messages send the user.
- Height calibration: a single measure no longer shows "± 0.00 m"; decimals follow the language in the calibration and position fix panels and in the search messages.
- The warning about aims which contradict each other was shown in English; the message about the unchecked camera height named a button which no longer exists under that name.

## 1.6.0-exp - 2026-12-29

### Added

- **Fix the position**, optional: aim at a mark of the ground, point where it really is on the orthophoto, and the shooting positions of the campaign move by the gap. It can be done after the capture: objects already captured are moved as an edit that can be undone. RTK pictures are left as published.
- Several landmarks along a campaign: each holds within 200 m and 10 min, the shift goes from one to the next with the time of the pictures, and from three places on, each is found again from the others to say how good the fix is.
- Objects say what was done to them, in the new fields `recalage` and `recalage_m`.
- The IGN orthophotography down to 5 cm, where it was flown, above the BD ORTHO; offered when a survey starts.
- Landmarks can be pointed on any layer of the project: your own PCRS or orthophotograph, with your own access rights in QGIS; clicks snap to the vertices of a vector layer. The open PCRS of the Géoplateforme can be added where there is one. The campaign records what was used.
- Processing: **Move objects by the position fix of their campaign**, **Check the position fix of a campaign** and **Compare positions with reference points** (median gap, shared shift, scatter). The panel runs the same algorithms; objects are counted and moved in the background.
- Terrain altitude and addresses are read in the background, by Processing algorithms (**Add terrain altitude (IGN)** is new); the object no longer waits for its address.
- When the altimetry or the geocoding of the Géoplateforme fails, it is said, left alone for a minute, and the capture goes on: two aims need no terrain, the address can be filled later.
- Missing French labels in the model editor.

## 1.5.0-exp - 2026-12-28

### Added

- The panel has four tabs, **Capture**, **Survey**, **Models** and **Settings**: the getting started screen, the model manager and its editor are no longer windows, and the instance browser is a dock.
- A **Survey** tab: tick one or several models, and layers of the project; only ticked layers receive objects. Existing GeoPackages can be opened from it.
- Each model has its colour, in the list of types (with a filter per model) and in the summary of the panel. A type known to two models is offered once, from the upper one.

### Changed

- It replaces the capture folder of 1.4.0: nothing to choose before aiming, new layers go to `releve.gpkg`.
- The layers of the user's own, created from the list of types, are grouped under **My layers**.
- A question about a new campaign (camera height, lens) brings the Capture tab to the front and marks it.
- What the capture tab refers to elsewhere is a link: how objects are aimed at, the survey to choose. A question waiting on it is one link away from the other tabs.
- The options of the capture moved to the Settings tab. The **Help** menu entry opens the online documentation.

## 1.4.0-exp - 2026-12-28

### Added

- Lens models for flat pictures, in the OpenSfM `cameras.json` format: read from the `camera:distortion` tag of a picture, else from an imported file (including those of StreetCam2Panoramax) or a bundled model: GoPro HERO11, and six cameras derived from Lensfun (CC BY-SA 3.0).
- Warning when two aims cross on the map but pass above one another.
- Plumb guide above the aimed foot, graduated in meters, and a warning when the top is aside from it.
- Aims kept with each object (`visees` field), and a Processing algorithm to compute objects again from them.
- For flat pictures without a lens model, the model recognised from the camera is proposed and confirmed once per campaign; each object says which one was applied (`objectif` field).
- Stretched pictures (SuperView, HyperView) are read with their `camera:warp` tag.
- Capture folder: objects go into the GeoPackages of one folder, loaded by themselves.
- Aim first, then say what it is, from the whole list of types of all layers; new types and new layers can be added from there.
- Camera height, calibration and lens are shown with the campaign of the picture on screen.
- Shorter getting started screen, opened on request only: the panel itself says
  the three moves of the first use.
- No chain of windows: a new type, a new layer, a list of a model or the address
  of an instance are typed in place; the model editor opens inside the model
  window, and a deletion is confirmed on its own button.
- The latest picture opens first; the other dates of the place are one choice away.
- At the end of a sequence, or where it turns, the walk goes on in another one.
- A warning when a point mixes two campaigns, and suggested views taken from
  the campaign of the first aim.
- Every picture aimed at is kept with its date and time (`photos_sources`, a
  list of URLs), shown as a table in the form: one link opens the picture in
  the plugin, turned to the object, the other on Panoramax. Actions do the same
  from the attribute table.
- Fixed: QGIS could crash while pictures were downloading, on 3.44 and 4.4.
- Fixed: the pictures and the panel use the whole height of the dock.
- New layers no longer take a Web Mercator or geographic project system: Lambert-93, the official system of French overseas territories, or the UTM zone.
- Accuracy published with each picture, RTK included, used instead of the assumed one.
- Address and municipality outside France, from OpenStreetMap.

### Changed

- In France the address is the one of the cadastral parcel the object stands in front of, no longer the nearest one.

## 1.3.0-exp - 2026-12-28

### Added

- Object form beside the pictures; a point opens it as soon as its position is reliable.
- Height of an object aimed at from its form.
- Capture layers from JSON data models: street furniture and CNIG PCRS 2.0, or your own file.
- Address and municipality of each object from the Géoplateforme reverse geocoder.
- Processing algorithms to create the layers, locate objects from aims and geocode them; the capture window runs them.
- Suggested view shown on demand, and a marker where the object is expected in the second picture.
- Two consecutive pictures side by side; the arrows move both by one, and each keeps the aims taken in it.
- Camera tilt correction, from the pitch and roll declared by the picture.
- Terrain altitude from the IGN Géoplateforme (LiDAR HD, then RGE ALTI).
- Camera height per picture campaign (camera, author, day): read from the picture when recorded, otherwise asked for, and calibrated on the stripes of a pedestrian crossing.
- Campaign code and camera height on each object, and a table of campaigns in the capture GeoPackage.
- Camera height calibration from an upright object of known height, alone or combined with crossing stripes.
- The camera height can be forced over the calibrated one, and restored in one click.
- Aim again at the same object, as many times as wanted, remove the last aim, or require three aims per point.
- Underground waste container in the street furniture model.
- Getting started screen, shown at first use: what the plugin does, what is ready, main settings.
- Model manager and editor: import, export, duplicate and edit data models.
- Single-aim mode: a point on the ground located from one aim, the camera height and the terrain model.
- Wheel zoom and keyboard shortcuts in the pictures; picture number shown in each view.
- French interface, read from the `.ts` file when no compiled translation is shipped.
- Documentation site with tutorials, demo video and technical notes.

### Changed

- Licensed under the GNU GPL version 3 or later (the original extension is GPL 2 or later).
- The viewer docks at the bottom of QGIS by default and remembers where it was moved.
- Observed values (condition, status, obstruction) are no longer carried over from one object to the next.
- Wider opening view in the pictures.
- The digitizing panel only shows the buttons that apply, and highlights the next step.
- Messages of the digitizing workflow are in English in the source, translated through Qt.

## 1.2.1-exp - 2026-12-27

### Changed

- Second-shot suggestions are searched in the background, once per picture: the interface no longer freezes, and changing the heading correction re-ranks them without a new request.
- Suggestions prefer, at a comparable intersection angle, the closest shots, and keep at least 6 m between two markers.
- The plugin is flagged experimental, and its homepage, repository and tracker point to this GitHub repository.
- README rewritten in French and shortened.

### Fixed

- Suggestions only appeared at the refresh following the first aim.
- The search was truncated to 30 pictures, far fewer than a dense area holds.
- The trajectory bearing, also used as a heading fallback, was computed flat on longitude and latitude: off by more than 10 degrees at French latitudes.
- A deprecation warning on the target layer selector under QGIS 3.
- Tests under QGIS 4.

## 1.2.0-exp - 2026-08-12

### Added

- `Suggest second shots`: right after the first aim, nearby shots that would make a good counterpart for triangulation are highlighted on the map. Candidates are ranked by the intersection angle they would yield across the plausible position of the object - 5 to 30 m from the capture trajectory, where street furniture and facades overwhelmingly fall. Shots too close to the pending one to be a genuinely different viewpoint (under 3 m) are left out rather than suggested.
- `ApiClient.search_pictures`: the picture search now supports fetching several candidates instead of only the closest one, which the suggestion feature above relies on.

### Fixed

- `QgsMapLayerComboBox.setFilters(QgsMapLayerProxyModel.Filter...)` has been deprecated since QGIS 3.34 in favour of `Qgis.LayerFilter`, which the target layer and elevation model selectors now use when available - falling back to the old API on the 3.28-3.32 range this plugin still declares support for.

## 1.1.0 - 2026-08-08

**Experimental release.** The digitizing feature is a prototype: it works, it is tested, and it is known to be imperfect. See the limits section of the README.

### Added

- Digitizing of objects seen in the pictures, by intersecting two sightings taken from two different shots (`Digitize objects from pictures` toolbar button).
- New `Panoramax - Digitizing` panel: target layer, vertex table with quality indicators, undo and finish controls.
- Objects can be captured as points, lines or polygons; each vertex is triangulated independently.
- Optional height measurement from an extra aim at the top of the object, feeding the Z of the geometry and/or a numeric field.
- Optional elevation raster to turn the measured relative height into an absolute Z.
- Graduated epipolar guide drawn on the second picture, showing where the aimed object has to be and at which distance.
- Aims and rays are mirrored on the map canvas while capturing.
- Everything now lives in a **single panel**: the pictures on top, the digitizing controls below, separated by draggable splitters. Pinning a picture splits the top pane in two, the main view keeping two thirds of the width.
- Heading calibrations are stored per session - camera model, author and shooting day - in a library rather than as a single global value. Each session keeps its own value; a new day with the same equipment inherits the latest one as an unverified starting point; another camera or another operator inherits nothing.
- The heading calibration carries its scope: it is recorded with the author and shooting day of the picture it was calibrated on. Same author and same day, it is kept and reported as valid; if either differs the correction is still applied but flagged, asking for a visual check rather than being trusted silently.
- `Add an aim to last vertex`: a vertex is no longer limited to two sightings. Extra aims are adjusted by least squares, which averages out the pointing noise and produces a residual - the only available evidence that one aim does not belong with the others. On a realistic simulation with 1.5° of pointing noise, five aims cut the actual error by a factor of four compared with two, and a 25° outlier is reported instead of silently displacing the point.
- `Heading correction`: rotates every aim by a fixed angle, to compensate cameras mounted at an angle from the direction published in `view:azimuth`. The rays drawn on the map follow the correction live, so it can be calibrated visually against a known object, and the value is remembered between sessions.
- Optional `Source field`: the instance and every picture used for the capture, with their shooting dates, are written automatically into a text field of the target layer.
- `Pin current picture as 2nd view`: freezes the picture on screen in a separate panel while the main viewer keeps browsing, so both sightings can be taken in pictures that are far apart or belong to different sequences. Aiming works in either view, and both carry their own markers and epipolar guide.
- Features are created through the attribute form configured on the target layer, honouring its default values, constraints and `suppress form` setting.
- New module `panoramax.logic.photogrammetry` and its test suite.
- Instance selector in the plugin toolbar, to switch server in one click.
- `Choose a Panoramax instance...` browser, listing the federated instances with their coverage, licence and description, with a search box.
- The instance list is fetched from the Panoramax federation (`api.panoramax.xyz/api/instances`), cached in the QGIS profile for 7 days and shipped with an offline fallback, so the toolbar never waits for the network at startup.
- Custom (non federated) instances can be registered by URL; the plugin checks the address really serves a Panoramax STAC API before accepting it.
- New modules `panoramax.model.instance` and `panoramax.service.instance_registry`.

### Fixed

- The pinned view took its reference azimuth from the main viewer instead of from the pinned picture itself. That is only correct while both show the same picture: after browsing away, every aim taken in the pinned view was measured from the wrong reference, and could point in almost the opposite direction. The reference is now derived from the pinned picture, with a logged warning when it publishes no azimuth.
- Every aim is logged with its picture, its computed azimuth, the picture's published heading and the applied correction, so a suspect aim can be traced.

- Flat pictures - phones, action cameras, anything that is not a 360 rig - were aimed at with the equirectangular formula, where the angle varies linearly with the pixel. A rectilinear picture does not work that way: the error is nil at the centre of the frame and grows towards the edges, reaching several degrees at mid-frame for a 70° lens. Aiming now uses a pinhole model for those, and keeps the linear one for panoramas.

- `Error occurred trying to get settings: instance_name` in the log: the default value carried a non-ASCII character, which some QgsSettings paths choke on. The default is now ASCII, the instance name is read through the settings object, and a single unreadable setting can no longer take the whole settings object down.
- A vertex computed from a weak intersection is now announced in orange in the banner, with the reason, instead of a neutral "vertex positioned" message that hid the warning in a tooltip.

- The geometry each picture is aimed with is now logged (dimensions, ratio, degrees per pixel), and a cropped panorama - declared as 360 but not 2:1 - raises a warning instead of silently distorting every azimuth.

- The instance was missing from the source field: the name was read straight from QgsSettings, which returns nothing until the instance selector has been used at least once. It now falls back on the plugin defaults, and on the picture's own origin instance when the meta catalogue advertises one.

- `unload()` was accidentally dropped while refactoring, so QGIS raised `AttributeError: 'PluginPanoramaxPlugin' object has no attribute 'unload'` when disabling or reloading the plugin. Restored, and covered by a test that checks the QGIS entry points and the connected slots still exist.

- The reference azimuth of a picture was only refreshed on some code paths: a heading of exactly 0, or a picture with neither `view:azimuth` nor a computable road bearing, silently kept the previous picture's value and threw every aim off. It is now set explicitly on every picture, and a warning is logged when no orientation is available at all.
- The pinned view could not be closed: a `Close 2nd view` button was added, and aborting a capture or leaving the digitizing mode now closes it.
- The digitizing panel was too tall: every optional setting now lives in a single collapsed `Options` group, and the vertex table is capped. The panel is roughly 45% shorter.
- The first sighting now reports its azimuth and elevation, so the orange ray drawn on the map can be checked against the object before taking the second aim.
- Clearer message when two sightings are too parallel, which is what happens when the object sits in the axis of the trajectory.

- Aiming did nothing when the digitizing controller had not received the `pictureDisplayed` signal: the current picture is now read straight from the map tool, so a click never depends on an earlier signal having arrived.

- Aiming in the picture did nothing as soon as the click drifted by more than 4 pixels: the click/drag threshold now follows the Qt system setting (10 px by default), like every other application. Trackpads and high DPI screens made almost every click drift past the old limit.
- The picture no longer pans while the drag threshold has not been passed, and the aim uses the press position, so a slightly shaky click lands exactly where the user pointed.
- A click that cannot be turned into an aim now explains why in the panel (no picture displayed, or capture not started) instead of failing silently.

### Changed

- `PanoramaxWidget` distinguishes a click from a pan and can emit the absolute azimuth and elevation of the aimed point.
- `PanoramaxMapTool` emits `pictureDisplayed` whenever a picture is shown.
- The API endpoint and the vector tile layer are now built from the selected instance instead of being hard coded; the layer is named after the instance and tagged with a custom property.
- Switching instance drops the current picture, replaces the tile layer and aborts any capture in progress, since picture identifiers are instance specific.

## 1.0.1 - 2026-22-07

- Fix maptool unload #45
- Fix image viewer being visible at QGIS startup #37

## 1.0.0 - 2026-05-06

- First stable release
- Add languages support (cy, da, de, el, es, it, nl, nn, pt, tr): thanks to the community translators!
- Fix navigation buttons
- Displaying the Panoramax panel in edit mode  

## 0.4.0 - 2025-09-29

- Calling metacatalog to get pictures
- Open metacatalog layer to layer panel
- Add some metadata to pictures (author, date, license)
- Display metadata in viewer with hyperlinks

## 0.3.1 - 2025-09-15

- Fix problem with scr transformations

## 0.3.0 - 2025-09-15

- Add integrated viewer for immersive views

## 0.2.1 - 2024-05-16

- Fix incompatible pipe (`|`) operator with QGIS's minimum Python version (3.9)
- Use the most-voted new logo proposed in #27
- Update plugin's metadata with new project URL
- Update dependencies

## 0.2.0 - 2023-08-03

- Generate an alias sluguifying the instance name
- URL Validator - RFC compliant
- Button and request to check token validity
- Button and logic (web browser opening) to associate the token with user account
- Request to download token (using QgsFileDownloader)
- Addition of a form UI (entry of the instance url and button for flow authentication)

## 0.1.0 - 2023-07-28

- First release
- Generated with the [QGIS Plugins templater](https://oslandia.gitlab.io/qgis/template-qgis-plugin/)
