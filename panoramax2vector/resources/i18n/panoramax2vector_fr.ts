<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE TS>
<TS version="2.1" language="fr" sourcelanguage="en">
<context>
    <name>ApiClient</name>
    <message>
        <location filename="../../service/api_client.py" line="134"/>
        <source>No pictures found in the area</source>
        <translation>Aucune photo trouvée dans la zone</translation>
    </message>
</context>
<context>
    <name>DlgImageViewer</name>
    <message>
      <source>Loading the picture...</source>
      <translation>Chargement de la photo...</translation>
    </message>
    <message>
      <source>Photo {}</source>
      <translation>Photo {}</translation>
    </message>
    <message>
      <source>No picture yet.

1. Say what you survey, in the Survey tab.
2. Click on the map, on a Panoramax street.
3. Click on an object in the picture,
or find the objects the pictures already show.</source>
      <translation>Aucune photo affichée.

1. Dites ce que vous relevez, dans l'onglet Relevé.
2. Cliquez sur la carte, sur une rue Panoramax.
3. Cliquez sur un objet dans la photo,
ou cherchez les objets que les photos montrent déjà.</translation>
    </message>
    <message>
        <location filename="../../gui/dlg_image_viewer.py" line="62"/>
        <source>&lt;div style=&apos;text-align: center;&apos;&gt;&lt;table style=&apos;display: inline-block; border-collapse: collapse;&apos;&gt;&lt;colgroup&gt;&lt;col style=&apos;width: 140px;&apos;&gt;&lt;/colgroup&gt;&lt;tr&gt;&lt;td style=&apos;text-align: left; padding-right: 10px;&apos;&gt;&lt;b&gt;{pic_label}:&lt;/b&gt;&lt;/td&gt;&lt;td&gt;&lt;a href=&apos;https://explore.panoramax.fr?pic={pic_id}&apos;&gt;{pic_id}&lt;/a&gt; {rank_str}&lt;/td&gt;&lt;/tr&gt;&lt;tr&gt;&lt;td style=&apos;text-align: left; padding-right: 10px;&apos;&gt;&lt;b&gt;{author_label}:&lt;/b&gt;&lt;/td&gt;&lt;td&gt;{author}&lt;/td&gt;&lt;/tr&gt;&lt;tr&gt;&lt;td style=&apos;text-align: left; padding-right: 10px;&apos;&gt;&lt;b&gt;{date_label}:&lt;/b&gt;&lt;/td&gt;&lt;td&gt;{date}&lt;/td&gt;&lt;/tr&gt;&lt;tr&gt;&lt;td style=&apos;text-align: left; padding-right: 10px;&apos;&gt;&lt;b&gt;{license_label}:&lt;/b&gt;&lt;/td&gt;&lt;td&gt;{license}&lt;/td&gt;&lt;/tr&gt;&lt;tr&gt;&lt;td style=&apos;text-align: left; padding-right: 10px;&apos;&gt;&lt;b&gt;{instance_label}:&lt;/b&gt;&lt;/td&gt;&lt;td&gt;{instance}&lt;/td&gt;&lt;/tr&gt;&lt;/table&gt;&lt;/div&gt;</source>
        <translation type="unfinished"></translation>
    </message>
    <message>
      <source>Picture</source>
      <translation>Photo</translation>
    </message>
    <message>
      <source>Author</source>
      <translation>Auteur</translation>
    </message>
    <message>
      <source>Date</source>
      <translation>Date</translation>
    </message>
    <message>
      <source>License</source>
      <translation>Licence</translation>
    </message>
    <message>
      <source>Original instance</source>
      <translation>Instance d'origine</translation>
    </message>
    <message>
      <source>Photo {} / {}</source>
      <translation>Photo {} / {}</translation>
    </message>
    <message>
      <source>The latest is shown first. An older one tells what was there before.</source>
      <translation>La plus récente s'affiche d'abord. Une plus ancienne montre ce qui s'y trouvait avant.</translation>
    </message>
    <message>
      <source>This sequence stops or turns: go on in another one.</source>
      <translation>Cette séquence s'arrête ou tourne : continuer dans une autre.</translation>
    </message>
    <message>
      <source>Pictures taken here:</source>
      <translation>Prises de vue ici :</translation>
    </message>
    <message>
      <source>Help</source>
      <translation>Aide</translation>
    </message>
    <message>
      <source>Opens the page of the guide for the screen shown</source>
      <translation>Ouvre la page du guide qui correspond à l’écran affiché</translation>
    </message>
    <message>
      <source>Looks at the pictures without capturing: what is being captured is kept.</source>
      <translation>Regarder les photos sans saisir : la saisie en cours est gardée.</translation>
    </message>
    <message>
      <source>Capture objects</source>
      <translation>Saisir des objets</translation>
    </message>
    <message>
      <source>Photos only</source>
      <translation>Photos seules</translation>
    </message>
    <message>
      <source>The campaign the second aim is taken in.</source>
      <translation>La campagne dans laquelle prendre la deuxième visée.</translation>
    </message>
    <message>
      <source>Second view: another campaign</source>
      <translation>Deuxième vue : autre campagne</translation>
    </message>
    <message>
      <source>Second view:</source>
      <translation>Deuxième vue :</translation>
    </message>
  </context>
<context>
    <name>PanoramaxMapTool</name>
    <message>
      <source>Error while searching picture: check the instance and your network connection.</source>
      <translation>Recherche de photo impossible : vérifiez l'instance et votre connexion.</translation>
    </message>
    <message>
      <source>No pictures found in the area</source>
      <translation>Aucune photo à cet endroit</translation>
    </message>
    <message>
      <source>The picture could not be loaded: check the instance and your network connection.</source>
      <translation>La photo n'a pas pu être chargée : vérifiez l'instance et votre connexion.</translation>
    </message>
    <message>
        <location filename="../../gui/panoramax_map_tool.py" line="180"/>
        <source>Searching picture with area: {search_area_param}</source>
        <translation>Recherche d'image dans la zone : {search_area_param}</translation>
    </message>
    <message>
        <location filename="../../gui/panoramax_map_tool.py" line="190"/>
        <source>Error while searching picture: {str(e)}</source>
        <translation>Erreur lors de la recherche d'image : {str(e)}</translation>
    </message>
    <message>
        <location filename="../../gui/panoramax_map_tool.py" line="263"/>
        <source>Getting image from URL: {self.current_picture.get_url()}</source>
        <translation>Récupération de l'image depuis l'URL : {self.current_picture.get_url()}</translation>
    </message>
    <message>
        <location filename="../../gui/panoramax_map_tool.py" line="273"/>
        <source>Error while getting image from API: {str(e)}</source>
        <translation>Erreur lors de la récupération de l'image depuis l'API : {str(e)}</translation>
    </message>
    <message>
        <location filename="../../gui/panoramax_map_tool.py" line="282"/>
        <source>No sequence found for the picture</source>
        <translation>Aucune séquence trouvée pour l'image</translation>
    </message>
    <message>
        <location filename="../../gui/panoramax_map_tool.py" line="293"/>
        <source>Error while getting sequence from API: {str(e)}</source>
        <translation>Erreur lors de la récupération de la séquence depuis l'API : {str(e)}</translation>
    </message>
    <message>
        <location filename="../../gui/panoramax_map_tool.py" line="308"/>
        <source>Error opening image viewer : {str(e)}</source>
        <translation>Erreur lors de l'ouverture de la visionneuse d'images : {str(e)}</translation>
    </message>
    <message>
        <location filename="../../gui/panoramax_map_tool.py" line="460"/>
        <source>No next picture available in the sequence</source>
        <translation>Pas d'image suivante disponible dans la séquence</translation>
    </message>
    <message>
        <location filename="../../gui/panoramax_map_tool.py" line="474"/>
        <source>No previous picture available in the sequence</source>
        <translation>Pas d'image précédente disponible dans la séquence</translation>
    </message>
    <message>
        <location filename="../../gui/panoramax_map_tool.py" line="488"/>
        <source>Error while getting previous picture from API: {str(e)}</source>
        <translation>Erreur lors de la récupération de l'image précédente depuis l'API : {str(e)}</translation>
    </message>
    <message>
        <location filename="../../gui/panoramax_map_tool.py" line="511"/>
        <source>Panoramax map tool activated</source>
        <translation>Outil de carte Panoramax activé</translation>
    </message>
    <message>
        <location filename="../../gui/panoramax_map_tool.py" line="546"/>
        <source>Panoramax map tool deactivated</source>
        <translation>Outil de carte Panoramax désactivé</translation>
    </message>
    <message>
      <source>Instance: {}. Click on the map to display a picture.</source>
      <translation>Instance : {}. Cliquez sur la carte pour afficher une photo.</translation>
    </message>
    <message>
      <source>No picture location available to center the map</source>
      <translation>Aucune position de photo sur laquelle centrer la carte</translation>
    </message>
    <message>
      <source>Panoramax instance switched to {}</source>
      <translation>Instance Panoramax : {}</translation>
    </message>
    <message>
      <source>Picture {} has neither an azimuth nor a computable road bearing: aiming would be unreliable.</source>
      <translation>La photo {} n'a ni azimut ni direction de trajet calculable : la visée ne serait pas fiable.</translation>
    </message>
    <message>
      <source>Go straight on ({0})</source>
      <translation>Continuer tout droit ({0})</translation>
    </message>
    <message>
      <source>Another campaign: {0}</source>
      <translation>Autre campagne : {0}</translation>
    </message>
  </context>
<context>
    <name>Panoramax2VectorPlugin</name>
    <message>
        <location filename="../../plugin_main.py" line="98"/>
        <source>Help</source>
        <translation>Aide</translation>
    </message>
    <message>
        <location filename="../../plugin_main.py" line="90"/>
        <source>Geolocated picture viewer</source>
        <translation>Visionneuse d'images géolocalisées</translation>
    </message>
    <message>
      <source>Show or close the photos and the capture panel</source>
      <translation>Affiche ou ferme les photos et le volet de saisie</translation>
    </message>
  </context>
<context>
    <name>dlg_image_viewer</name>
    <message>
        <location filename="../../gui/dlg_image_viewer.ui" line="107"/>
        <source>Image viewer</source>
        <translation>Visionneuse d'images</translation>
    </message>
    <message>
        <location filename="../../gui/dlg_image_viewer.ui" line="163"/>
        <source>Center map on displayed image</source>
        <translation type="unfinished"></translation>
    </message>
</context>
<context>
    <name>wdg_panoramax2vector_settings</name>
    <message>
        <location filename="../../gui/dlg_settings.ui" line="14"/>
        <source>Panoramax2Vector - Settings</source>
        <translation>Panoramax2Vector - Préférences</translation>
    </message>
    <message>
        <location filename="../../gui/dlg_settings.ui" line="44"/>
        <source>&lt;html&gt;&lt;head/&gt;&lt;body&gt;&lt;p align=&quot;center&quot;&gt;&lt;span style=&quot; font-weight:600;&quot;&gt;PluginTitle - Version X.X.X&lt;/span&gt;&lt;/p&gt;&lt;/body&gt;&lt;/html&gt;</source>
        <translation>&lt;html&gt;&lt;head/&gt;&lt;body&gt;&lt;p align=&quot;center&quot;&gt;&lt;span style=&quot; font-weight:600;&quot;&gt;PluginTitle - Version X.X.X&lt;/span&gt;&lt;/p&gt;&lt;/body&gt;&lt;/html&gt;</translation>
    </message>
    <message>
        <location filename="../../gui/dlg_settings.ui" line="75"/>
        <source>Miscellaneous</source>
        <translation>Divers</translation>
    </message>
    <message>
        <location filename="../../gui/dlg_settings.ui" line="124"/>
        <source>Report an issue</source>
        <translation>Signaler une anomalie</translation>
    </message>
    <message>
        <location filename="../../gui/dlg_settings.ui" line="146"/>
        <source>Version used to save settings:</source>
        <translation>Version utilisée pour sauvegarder les paramètres :</translation>
    </message>
    <message>
        <location filename="../../gui/dlg_settings.ui" line="168"/>
        <source>Help</source>
        <translation>Documentation</translation>
    </message>
    <message>
        <location filename="../../gui/dlg_settings.ui" line="190"/>
        <source>Reset settings to factory defaults</source>
        <translation>Réinitialiser les paramètres aux valeurs par défaut</translation>
    </message>
    <message>
        <location filename="../../gui/dlg_settings.ui" line="209"/>
        <source>Enable debug mode.</source>
        <translation>Activer le mode de débogage.</translation>
    </message>
    <message>
        <location filename="../../gui/dlg_settings.ui" line="218"/>
        <source>Debug mode (degraded performances)</source>
        <translation>Mode débogage activé (performances dégradées)</translation>
    </message>
</context>
  <context>
    <name>DigitizingController</name>
    <message>
        <source>Tags the instance no longer has are taken from those kept with the campaign, on {0} picture(s): {1}. “Follow the instance”, in the Campaign tab, forgets them.</source>
        <translation>Des tags absents de l’instance sont repris de ceux gardés avec la campagne, sur {0} photo(s) : {1}. « Suivre l’instance », dans l’onglet Campagne, les oublie.</translation>
    </message>
    <message>
        <source>Looking for annotated crossings...</source>
        <translation>Recherche des passages piétons annotés...</translation>
    </message>
    <message>
        <source>The search for annotated crossings failed.</source>
        <translation>La recherche des passages piétons annotés a échoué.</translation>
    </message>
    <message>
        <source>No crossing is annotated in this sequence: take any one you see.</source>
        <translation>Aucun passage piéton annoté dans cette séquence : prenez-en un que vous voyez.</translation>
    </message>
    <message>
        <source>Annotated crossing {0} of {1}.</source>
        <translation>Passage piéton annoté {0} sur {1}.</translation>
    </message>
    <message>
        <source>the vehicle moved {0:.0f} cm while the shutter was open</source>
        <translation>le véhicule a avancé de {0:.0f} cm pendant la pose</translation>
    </message>
    <message>
        <source>the camera turned while the shutter was open ({0:.0f} px)</source>
        <translation>la caméra a tourné pendant la pose ({0:.0f} px)</translation>
    </message>
    <message>
        <source>Probably blurred: {0}.</source>
        <translation>Photo probablement floue : {0}.</translation>
    </message>
    <message>
        <source>shape of the picture</source>
        <translation>format de l&apos;image</translation>
    </message>
    <message>
        <source>field of view setting</source>
        <translation>réglage du champ</translation>
    </message>
    <message>
        <source>stabilisation</source>
        <translation>stabilisation</translation>
    </message>
    <message>
        <source>The video of this picture does not fit the lens model: {0}.</source>
        <translation>La vidéo de cette photo ne correspond pas au modèle d&apos;objectif : {0}.</translation>
    </message>
    <message>
        <source>Picture on the right: {0}</source>
        <translation>Photo de droite : {0}</translation>
    </message>
    <message>
        <source>The heading of this picture was set before it was sent: no correction is added.</source>
        <translation>Le cap de cette photo a été établi avant l'envoi : aucune correction n'est ajoutée.</translation>
    </message>
    <message>
      <source>Correction of {0:+.1f}° kept in the GeoPackage for this campaign.</source>
      <translation>Correction de {0:+.1f}° gardée dans le GeoPackage pour cette campagne.</translation>
    </message>
    <message>
      <source>The height, lens and position fix of this campaign stay on this computer: the layer of the objects is not in a GeoPackage with a 'campagne' field.</source>
      <translation>La hauteur, l'objectif et le recalage de cette campagne restent sur ce poste : la couche des objets n'est pas dans un GeoPackage avec un champ « campagne ».</translation>
    </message>
    <message>
      <source>entry for stretched pictures, their correction is read from the picture</source>
      <translation>entrée pour les images étirées, leur correction est lue dans la photo</translation>
    </message>
    <message>
      <source>Not in this list: {0}</source>
      <translation>Absent de cette liste : {0}</translation>
    </message>
    <message>
      <source>Now click the top of the object, in the picture of its foot.</source>
      <translation>Cliquez maintenant le sommet de l'objet, sur la photo de son pied.</translation>
    </message>
    <message>
      <source>Click on a Panoramax street: the layers are created there, in the coordinate system of the place.</source>
      <translation>Cliquez sur une rue Panoramax : les couches y seront créées, dans le système de coordonnées du lieu.</translation>
    </message>
    <message>
      <source>Zoom the map on the place you survey, or open a picture first: the coordinate system of the new layers depends on it.</source>
      <translation>Zoomez la carte sur le lieu du relevé, ou ouvrez d’abord une photo : le système de coordonnées des nouvelles couches en dépend.</translation>
    </message>
    <message>
      <source>3 corners from one picture</source>
      <translation>3 coins pris sur la même photo</translation>
    </message>
    <message>
      <source>deduced corner</source>
      <translation>coin déduit</translation>
    </message>
    <message>
      <source>4th corner deduced ({})</source>
      <translation>4e coin déduit ({})</translation>
    </message>
    <message>
      <source>parallelogram</source>
      <translation>parallélogramme</translation>
    </message>
    <message>
      <source>rectangle</source>
      <translation>rectangle</translation>
    </message>
    <message>
      <source>{} point(s) from one picture</source>
      <translation>{} point(s) sur une seule photo</translation>
    </message>
    <message>
      <source>The three corners are on a line: no surface to close.</source>
      <translation>Les trois coins sont alignés : pas de surface à fermer.</translation>
    </message>
    <message>
      <source>Three corners. Aim at the fourth, or close the surface as a rectangle or a parallelogram.</source>
      <translation>Trois coins. Visez le quatrième, ou fermez la surface en rectangle ou en parallélogramme.</translation>
    </message>
    <message>
      <source>Click its top, above one of its points, to get the height. Or save without it.</source>
      <translation>Cliquez son sommet, au-dessus d'un de ses points, pour avoir la hauteur. Ou enregistrez sans.</translation>
    </message>
    <message>
      <source>{0}: click its foot on the ground, then its top.</source>
      <translation>{0} : cliquez son pied, au sol, puis son sommet.</translation>
    </message>
    <message>
      <source>Now click the top of the object, in one of the two pictures of its foot.</source>
      <translation>Cliquez maintenant le sommet de l'objet, sur l'une des deux photos de son pied.</translation>
    </message>
    <message>
      <source>{0}: click its foot on the ground.</source>
      <translation>{0} : cliquez son pied, au sol.</translation>
    </message>
    <message>
      <source>Click point {} again, on another picture: move with the arrows.</source>
      <translation>Cliquez à nouveau le point {}, sur une autre photo : avancez avec les flèches.</translation>
    </message>
    <message>
      <source>&lt;b&gt;Campaign of {0} ({1}) not calibrated&lt;/b&gt;: heights and distances are approximate. A pedestrian crossing or an object of known height calibrates it.</source>
      <translation>&lt;b&gt;Campagne du {0} ({1}) non étalonnée&lt;/b&gt; : hauteurs et distances approximatives. Un passage piéton ou un objet de hauteur connue l'étalonne.</translation>
    </message>
    <message>
      <source>Redo</source>
      <translation>Refaire</translation>
    </message>
    <message>
      <source>Camera height {0:.2f} m entered for this campaign.</source>
      <translation>Hauteur de caméra {0:.2f} m saisie pour cette campagne.</translation>
    </message>
    <message>
      <source>Camera height {0:.2f} m calibrated for this campaign.</source>
      <translation>Hauteur de caméra {0:.2f} m étalonnée pour cette campagne.</translation>
    </message>
    <message>
      <source>Click the same object here: second aim.</source>
      <translation>Cliquez ici sur le même objet : deuxième visée.</translation>
    </message>
    <message>
      <source>{0}: aim at each point, then 'Finish'.</source>
      <translation>{0} : visez chaque point, puis « Terminer ».</translation>
    </message>
    <message>
        <source>Reading the terrain altitude...</source>
        <translation>Lecture de l’altitude du terrain…</translation>
    </message>
    <message>
        <source>Still reading the terrain altitude, click again in a moment.</source>
        <translation>L’altitude du terrain est encore en cours de lecture, recliquez dans un instant.</translation>
    </message>
    <message>
        <source>The Géoplateforme does not answer: the address is left empty. The algorithm 'Add address and municipality' fills it later.</source>
        <translation>La Géoplateforme ne répond pas : l’adresse reste vide. Le traitement « Ajouter adresse et commune » la remplira plus tard.</translation>
    </message>
    <message>
      <source>Loading the next picture...</source>
      <translation>Chargement de la photo suivante…</translation>
    </message>
    <message>
      <source>Picture pinned. You can now browse freely in the main viewer and aim in either view.</source>
      <translation>Photo épinglée. Naviguez librement dans la vue principale et visez dans l'une ou l'autre vue.</translation>
    </message>
    <message>
      <source>Aim at the object in the picture, then navigate to another shot and aim at the same point.</source>
      <translation>Visez l'objet sur une photo, puis le même point sur une autre.</translation>
    </message>
    <message>
      <source>Click on 'New object' to start a capture.</source>
      <translation>Cliquez sur « Nouvel objet » pour commencer une saisie.</translation>
    </message>
    <message>
      <source>Digitizing mode: click on 'New object' to start.</source>
      <translation>Mode saisie : cliquez sur « Nouvel objet » pour commencer.</translation>
    </message>
    <message>
      <source>Aim at the object to capture (first sighting).</source>
      <translation>Visez l'objet à saisir (première visée).</translation>
    </message>
    <message>
      <source>Aim at the top of the object, in one of the two pictures used for this vertex.</source>
      <translation>Visez le haut de l'objet, sur l'une des deux photos utilisées pour ce point.</translation>
    </message>
    <message>
      <source>Aim at the same vertex again, from another shot, to adjust it.</source>
      <translation>Visez à nouveau le même point, depuis une autre prise de vue, pour l'ajuster.</translation>
    </message>
    <message>
      <source>Last picture of the sequence.</source>
      <translation>Dernière photo de la séquence.</translation>
    </message>
    <message>
      <source>The next picture could not be loaded.</source>
      <translation>La photo suivante n'a pas pu être chargée.</translation>
    </message>
    <message>
      <source>Display a picture first, then pin it.</source>
      <translation>Affichez d'abord une photo, puis épinglez-la.</translation>
    </message>
    <message>
      <source>Select a target layer first.</source>
      <translation>Choisissez d'abord une couche cible.</translation>
    </message>
    <message>
      <source>The target layer could not be switched to edit mode.</source>
      <translation>La couche cible n'a pas pu passer en mode édition.</translation>
    </message>
    <message>
      <source>No picture is displayed yet. Click on the map to open one, then aim at the object.</source>
      <translation>Aucune photo affichée. Cliquez sur la carte pour en ouvrir une, puis visez l'objet.</translation>
    </message>
    <message>
      <source>Click on 'New object' before aiming at the picture.</source>
      <translation>Cliquez sur « Nouvel objet » avant de viser.</translation>
    </message>
    <message>
      <source>The target layer is not editable.</source>
      <translation>La couche cible n'est pas modifiable.</translation>
    </message>
    <message>
      <source>The feature could not be added to the layer.</source>
      <translation>L'entité n'a pas pu être ajoutée à la couche.</translation>
    </message>
    <message>
      <source>Aim at the foot of the object, where it meets the ground.</source>
      <translation>Visez le pied de l'objet, là où il touche le sol.</translation>
    </message>
    <message>
      <source>Second sighting: aim at the same point, inside the highlighted band.</source>
      <translation>Deuxième visée : visez le même point, dans la bande surlignée.</translation>
    </message>
    <message>
      <source>No calibration for {0} on {1}. If the ray drawn on the map misses the object, adjust the correction above.</source>
      <translation>Aucun calage pour {0} le {1}. Si le rayon tracé sur la carte manque l'objet, ajustez la correction ci-dessus.</translation>
    </message>
    <message>
      <source>this session</source>
      <translation>cette prise de vue</translation>
    </message>
    <message>
      <source>Capture cancelled: the form was closed.</source>
      <translation>Saisie annulée : le formulaire a été fermé.</translation>
    </message>
    <message>
      <source>Object captured ({} vertices). Remember to save your edits.</source>
      <translation>Objet saisi (points : {}). Pensez à enregistrer vos modifications.</translation>
    </message>
    <message>
      <source>aim 1</source>
      <translation>visée 1</translation>
    </message>
    <message>
      <source>First aim recorded here. Navigate to another shot, or pin this picture and browse freely, then aim at the same point in the other view.</source>
      <translation>Première visée enregistrée ici. Changez de photo, ou épinglez celle-ci et naviguez librement, puis visez le même point dans l'autre vue.</translation>
    </message>
    <message>
      <source>Correction of {0:+.1f}° measured on this very session ({1}, {2}): verified.</source>
      <translation>Correction de {0:+.1f}° mesurée sur cette prise de vue ({1}, {2}) : vérifiée.</translation>
    </message>
    <message>
      <source>Starting point: {0:+.1f}°, measured on {1} with the same camera and operator. The rig may have been remounted since. Take one aim and check the ray on the map before capturing.</source>
      <translation>Point de départ : {0:+.1f}°, mesuré le {1} avec la même caméra et le même opérateur. Le montage a pu changer depuis. Faites une visée et contrôlez le rayon sur la carte avant de saisir.</translation>
    </message>
    <message>
      <source>A line needs at least two vertices.</source>
      <translation>Une ligne demande au moins deux points.</translation>
    </message>
    <message>
      <source>A polygon needs at least three vertices.</source>
      <translation>Un polygone demande au moins trois points.</translation>
    </message>
    <message>
      <source>Vertex {} captured. Aim at the foot of the next one, or finish the object from the panel.</source>
      <translation>Point {} saisi. Visez le pied du suivant, ou terminez l'objet.</translation>
    </message>
    <message>
      <source>Vertex {} captured. Aim at the next vertex, or finish the object from the panel.</source>
      <translation>Point {} saisi. Visez le point suivant, ou terminez l'objet.</translation>
    </message>
    <message>
      <source>First aim recorded. Aim at the same point in the other picture, inside the highlighted band, or move on with the arrows.</source>
      <translation>Première visée enregistrée. Visez le même point sur l'autre photo, dans la bande surlignée, ou avancez avec les flèches.</translation>
    </message>
    <message>
      <source>Create street furniture layers...</source>
      <translation>Créer les couches de mobilier urbain…</translation>
    </message>
    <message>
      <source>Street furniture layers ready: choose one, then 'New object'.</source>
      <translation>Couches de mobilier urbain prêtes : choisissez-en une, puis « Nouvel objet ».</translation>
    </message>
    <message>
      <source>Describe the object in the panel: the pictures can still be turned and zoomed.</source>
      <translation>Décrivez l'objet dans le panneau : les photos restent orientables et zoomables.</translation>
    </message>
    <message>
      <source>Click on the map to display a picture, then aim.</source>
      <translation>Cliquez sur la carte pour afficher une photo, puis visez.</translation>
    </message>
    <message>
      <source>single aim</source>
      <translation>visée unique</translation>
    </message>
    <message>
      <source>Fill in the required values.</source>
      <translation>Renseignez les valeurs obligatoires.</translation>
    </message>
    <message>
      <source>Point located. Press Enter to fill in its form, or add an aim to check it.</source>
      <translation>Point positionné. Entrée pour remplir sa fiche, ou ajoutez une visée pour le vérifier.</translation>
    </message>
    <message>
      <source>{} aims</source>
      <translation>{} visées</translation>
    </message>
    <message>
      <source>Loading the suggested view...</source>
      <translation>Chargement de la vue conseillée…</translation>
    </message>
    <message>
      <source>The suggested view could not be loaded.</source>
      <translation>La vue conseillée n'a pas pu être chargée.</translation>
    </message>
    <message>
      <source>expected here</source>
      <translation>attendu ici</translation>
    </message>
    <message>
      <source>Suggested: photo {}</source>
      <translation>Conseillée : photo {}</translation>
    </message>
    <message>
      <source>First aim recorded. Aim at the same point in the suggested view, on the right.</source>
      <translation>Première visée enregistrée. Visez le même point dans la vue conseillée, à droite.</translation>
    </message>
    <message>
      <source>Capture layers ready: choose one, then 'New object'.</source>
      <translation>Couches de saisie prêtes : choisissez-en une, puis « Nouvel objet ».</translation>
    </message>
    <message>
      <source>Aim at the top of the object, in the picture where you aimed at its foot.</source>
      <translation>Visez le sommet de l'objet, dans la photo où vous avez visé son pied.</translation>
    </message>
    <message>
      <source>Aim at the top of the object.</source>
      <translation>Visez le sommet de l'objet.</translation>
    </message>
    <message>
      <source>top {:.2f} m</source>
      <translation>sommet {:.2f} m</translation>
    </message>
    <message>
      <source>Calibrated for this campaign: {0} measure(s), ± {1:.2f} m.</source>
      <translation>Étalonnée pour cette campagne : {0} mesure(s), ± {1:.2f} m.</translation>
    </message>
    <message>
      <source>Camera height not checked: the distance depends on it. 'Calibrate on a pedestrian crossing', in the options, takes a few clicks.</source>
      <translation>Hauteur de caméra non vérifiée : la distance en dépend. « Étalonner sur un passage piéton », dans les options, prend quelques clics.</translation>
    </message>
    <message>
      <source>Display a picture showing a pedestrian crossing first.</source>
      <translation>Affichez d'abord une photo montrant un passage piéton.</translation>
    </message>
    <message>
      <source>1/3: click a point on one edge of a crossing stripe.</source>
      <translation>Étalonnage 1/3 : cliquez un point sur un bord d'une bande du passage piéton.</translation>
    </message>
    <message>
      <source>2/3: click another point, further along the same edge.</source>
      <translation>Étalonnage 2/3 : cliquez un autre point, plus loin sur le même bord.</translation>
    </message>
    <message>
      <source>3/3: click a point on the other edge of this stripe.</source>
      <translation>Étalonnage 3/3 : cliquez un point sur l'autre bord de cette bande.</translation>
    </message>
    <message>
      <source>Entered for this campaign.</source>
      <translation>Saisie pour cette campagne.</translation>
    </message>
    <message>
      <source>Stripe {0}: {1:.2f} m</source>
      <translation>Bande {0} : {1:.2f} m</translation>
    </message>
    <message>
      <source>Measure other stripes to check it.</source>
      <translation>Mesurez d'autres bandes pour la contrôler.</translation>
    </message>
    <message>
      <source>Camera height set to {0:.2f} m.</source>
      <translation>Hauteur de caméra réglée à {0:.2f} m.</translation>
    </message>
    <message>
      <source>other edge</source>
      <translation>autre bord</translation>
    </message>
    <message>
      <source>edge</source>
      <translation>bord</translation>
    </message>
    <message>
      <source>Read from the picture metadata.</source>
      <translation>Lue dans les métadonnées de la photo.</translation>
    </message>
    <message>
      <source>Height kept: {0:.2f} m</source>
      <translation>Hauteur retenue : {0:.2f} m</translation>
    </message>
    <message>
      <source>Height kept: {0:.2f} m (± {1:.2f} m)</source>
      <translation>Hauteur retenue : {0:.2f} m (± {1:.2f} m)</translation>
    </message>
    <message>
      <source>Default value, not checked: distances and heights from one aim depend on it. Calibrate, or enter the real height.</source>
      <translation>Valeur par défaut, non vérifiée : les distances et hauteurs en visée unique en dépendent. Étalonnez, ou saisissez la hauteur réelle.</translation>
    </message>
    <message>
      <source>Taken from {0}, same camera and operator: check it, or calibrate.</source>
      <translation>Reprise du {0}, même appareil et même auteur : à vérifier, ou étalonnez.</translation>
    </message>
    <message>
      <source>The stripes disagree: zoom in and measure closer ones before using this value.</source>
      <translation>Les bandes ne concordent pas : zoomez et mesurez des bandes plus proches avant de retenir cette valeur.</translation>
    </message>
    <message>
      <source>Another campaign: the previous measures are dropped.</source>
      <translation>Autre campagne : les mesures précédentes sont abandonnées.</translation>
    </message>
    <message>
      <source>&lt;b&gt;New picture campaign&lt;/b&gt; ({0}, {1}).&lt;br&gt;Its camera height is not checked. Calibrate it on a pedestrian crossing?</source>
      <translation>&lt;b&gt;Nouvelle campagne de photos&lt;/b&gt; ({0}, {1}).&lt;br&gt;Sa hauteur de caméra n'est pas vérifiée. L'étalonner sur un passage piéton ?</translation>
    </message>
    <message>
      <source>Aim at the same object in another picture: move with the arrows.</source>
      <translation>Visez le même objet dans une autre photo : avancez avec les flèches.</translation>
    </message>
    <message>
      <source>Aim at the same point again, from another picture: move with the arrows.</source>
      <translation>Visez encore le même point, depuis une autre photo : avancez avec les flèches.</translation>
    </message>
    <message>
      <source>{0} aim(s), ± {1:.1f} m.</source>
      <translation>{0} visée(s), ± {1:.1f} m.</translation>
    </message>
    <message>
      <source>A third aim would check them.</source>
      <translation>Une troisième les contrôlerait.</translation>
    </message>
    <message>
      <source>&lt;b&gt;New picture campaign&lt;/b&gt; ({0}, {1}).&lt;br&gt;Its camera height is not checked. Calibrate it on a pedestrian crossing, or type it below if you know it.</source>
      <translation>&lt;b&gt;Nouvelle campagne de photos&lt;/b&gt; ({0}, {1}).&lt;br&gt;Sa hauteur de caméra n'est pas vérifiée. Étalonnez-la sur un passage piéton, ou saisissez-la ci-dessous si vous la connaissez.</translation>
    </message>
    <message>
      <source>Your value for this campaign. The calibration had measured {0:.2f} m.</source>
      <translation>Votre valeur pour cette campagne. L'étalonnage avait mesuré {0:.2f} m.</translation>
    </message>
    <message>
      <source>Display a picture showing a pedestrian crossing, or an object of known height, first.</source>
      <translation>Affichez d'abord une photo montrant un passage piéton, ou un objet de hauteur connue.</translation>
    </message>
    <message>
      <source>&lt;b&gt;New picture campaign&lt;/b&gt; ({0}, {1}).&lt;br&gt;Its camera height is not checked. Calibrate it on a pedestrian crossing or an object of known height, or type it below if you know it.</source>
      <translation>&lt;b&gt;Nouvelle campagne de photos&lt;/b&gt; ({0}, {1}).&lt;br&gt;Sa hauteur de caméra n'est pas vérifiée. Étalonnez-la sur un passage piéton ou un objet de hauteur connue, ou saisissez-la ci-dessous si vous la connaissez.</translation>
    </message>
    <message>
      <source>1/3: click the foot of the object, where it meets the ground.</source>
      <translation>1/3 : cliquez le pied de l'objet, là où il touche le sol.</translation>
    </message>
    <message>
      <source>2/3: click its top, in the same picture.</source>
      <translation>2/3 : cliquez son sommet, sur la même photo.</translation>
    </message>
    <message>
      <source>3/3: type its real height, then add the measure.</source>
      <translation>3/3 : saisissez sa hauteur réelle, puis ajoutez la mesure.</translation>
    </message>
    <message>
      <source>The measures disagree: check the real sizes, zoom in and take closer references before using this value.</source>
      <translation>Les mesures divergent : vérifiez les dimensions réelles, zoomez et prenez des repères plus proches avant d'utiliser cette valeur.</translation>
    </message>
    <message>
      <source>Object {0}, {1:.2f} m high: {2:.2f} m</source>
      <translation>Objet {0}, {1:.2f} m de haut : {2:.2f} m</translation>
    </message>
    <message>
      <source>Take other references to check it.</source>
      <translation>Prenez d'autres repères pour la contrôler.</translation>
    </message>
    <message>
      <source>{0} stripe(s) of {1:.2f} m</source>
      <translation>{0} bande(s) de {1:.2f} m</translation>
    </message>
    <message>
      <source>{0} object(s) of {1} m</source>
      <translation>{0} objet(s) de {1} m</translation>
    </message>
    <message>
      <source>foot</source>
      <translation>pied</translation>
    </message>
    <message>
      <source>top</source>
      <translation>sommet</translation>
    </message>
    <message>
      <source>Camera height not checked: the distance depends on it. A few clicks calibrate it: 'Calibrate the height', or the campaign settings.</source>
      <translation>Hauteur de caméra non vérifiée : la distance en dépend. Quelques clics l'étalonnent : « Étalonner la hauteur », ou « Réglages de la campagne ».</translation>
    </message>
    <message>
      <source>Import a lens model</source>
      <translation>Importer un modèle d'objectif</translation>
    </message>
    <message>
      <source>Lens model</source>
      <translation>Modèle d'objectif</translation>
    </message>
    <message>
      <source>No correction (ideal lens)</source>
      <translation>Sans correction (objectif idéal)</translation>
    </message>
    <message>
      <source>Lens model added: {0}.</source>
      <translation>Modèle d'objectif ajouté : {0}.</translation>
    </message>
    <message>
      <source>not published: {0:.1f} m assumed</source>
      <translation>non publiée : {0:.1f} m supposés</translation>
    </message>
    <message>
      <source>± {0:.2f} m (fixed RTK)</source>
      <translation>± {0:.2f} m (RTK fixé)</translation>
    </message>
    <message>
      <source>± {0:.1f} m, published with the picture</source>
      <translation>± {0:.1f} m, publiée avec la photo</translation>
    </message>
    <message>
      <source>From the picture: {0}</source>
      <translation>Envoyé avec la photo : {0}</translation>
    </message>
    <message>
      <source>No lens model recognised</source>
      <translation>Aucun modèle d'objectif reconnu</translation>
    </message>
    <message>
      <source>Lens of the campaign noted: you can aim.</source>
      <translation>Objectif de la campagne noté : vous pouvez viser.</translation>
    </message>
    <message>
      <source>unknown camera</source>
      <translation>appareil inconnu</translation>
    </message>
    <message>
      <source>&lt;b&gt;Lens of this campaign&lt;/b&gt; ({0}, {1}).&lt;br&gt;Its pictures carry no lens model. They say: {2}.</source>
      <translation>&lt;b&gt;Objectif de cette campagne&lt;/b&gt; ({0}, {1}).&lt;br&gt;Ses photos ne portent pas de modèle d'objectif. Elles disent : {2}.</translation>
    </message>
    <message>
      <source>No model is known for this camera and this picture shape. You can go on: the objects will say so. To correct the distortion, import its cameras.json.</source>
      <translation>Aucun modèle n'est connu pour cet appareil et ce format d'image. Vous pouvez continuer : les objets le signaleront. Pour corriger la distorsion, importez son cameras.json.</translation>
    </message>
    <message>
      <source>First say which lens took these pictures (question above): the aim depends on it.</source>
      <translation>Dites d'abord quel objectif a pris ces photos (question ci-dessus) : la visée en dépend.</translation>
    </message>
    <message>
      <source>{0} mm in 35 mm terms</source>
      <translation>{0} mm en équivalent 35 mm</translation>
    </message>
    <message>
      <source>digital zoom {0}: a lens model does not apply</source>
      <translation>zoom numérique {0} : un modèle d'objectif ne convient pas</translation>
    </message>
    <message>
      <source>Recognised model: &lt;b&gt;{0}&lt;/b&gt;. Is it the right one? Another one can be chosen on the 'Lens' line.</source>
      <translation>Modèle reconnu : &lt;b&gt;{0}&lt;/b&gt;. Est-ce le bon ? Un autre se choisit à la ligne « Objectif ».</translation>
    </message>
    <message>
      <source>Stretched picture, not corrected</source>
      <translation>Image étirée, non corrigée</translation>
    </message>
    <message>
      <source>&lt;b&gt;Lens of the campaign of {0}&lt;/b&gt; ({1}): {2}.&lt;br&gt;Recognised: &lt;b&gt;{3}&lt;/b&gt;. Is it right? Otherwise choose on the 'Lens' line.</source>
      <translation>&lt;b&gt;Objectif de la campagne du {0}&lt;/b&gt; ({1}) : {2}.&lt;br&gt;Reconnu : &lt;b&gt;{3}&lt;/b&gt;. Est-ce le bon ? Sinon, choisissez à la ligne « Objectif ».</translation>
    </message>
    <message>
      <source>&lt;b&gt;Lens not recognised&lt;/b&gt; ({0}).&lt;br&gt;Distortion is not corrected; you can go on.</source>
      <translation>&lt;b&gt;Objectif non reconnu&lt;/b&gt; ({0}).&lt;br&gt;La distorsion n'est pas corrigée ; vous pouvez continuer.</translation>
    </message>
    <message>
      <source>Open my layers...</source>
      <translation>Ouvrir mes couches...</translation>
    </message>
    <message>
      <source>This file holds no layer with geometry.</source>
      <translation>Ce fichier ne contient aucune couche avec géométrie.</translation>
    </message>
    <message>
      <source>{0}: {1} layer(s) out of {2}. Missing: {3}.</source>
      <translation>{0} : {1} couche(s) sur {2}. Il manque : {3}.</translation>
    </message>
    <message>
      <source>New type</source>
      <translation>Nouveau type</translation>
    </message>
    <message>
      <source>Name of the new type:</source>
      <translation>Nom du nouveau type :</translation>
    </message>
    <message>
      <source>In which layer?</source>
      <translation>Dans quelle couche ?</translation>
    </message>
    <message>
      <source>New layer</source>
      <translation>Nouvelle couche</translation>
    </message>
    <message>
      <source>Name of the new layer:</source>
      <translation>Nom de la nouvelle couche :</translation>
    </message>
    <message>
      <source>Points</source>
      <translation>Points</translation>
    </message>
    <message>
      <source>Lines</source>
      <translation>Lignes</translation>
    </message>
    <message>
      <source>Areas</source>
      <translation>Surfaces</translation>
    </message>
    <message>
      <source>Geometry:</source>
      <translation>Géométrie :</translation>
    </message>
    <message>
      <source>Capture layers ready: aim at an object in a picture.</source>
      <translation>Couches prêtes : visez un objet dans une photo.</translation>
    </message>
    <message>
      <source>Display a picture, then aim at an object.</source>
      <translation>Affichez une photo, puis visez un objet.</translation>
    </message>
    <message>
      <source>Aim at the foot of an object.</source>
      <translation>Visez le pied d'un objet.</translation>
    </message>
    <message>
      <source>Campaign: {0}</source>
      <translation>Campagne : {0}</translation>
    </message>
    <message>
      <source>unknown</source>
      <translation>inconnue</translation>
    </message>
    <message>
      <source>{0}: aim at the next point, then 'Finish'.</source>
      <translation>{0} : visez le point suivant, puis « Terminer ».</translation>
    </message>
    <message>
      <source>These aims come from two campaigns: each is computed with the settings of its own camera, which is noted with the object. Their GPS may differ by several metres: better aim twice in the same one.</source>
      <translation>Ces visées viennent de deux campagnes : chacune est calculée avec les réglages de sa propre caméra, ce qui est noté dans l'objet. Leurs GPS peuvent différer de plusieurs mètres : mieux vaut viser deux fois dans la même.</translation>
    </message>
    <message>
      <source>Ready: click on a street of the map to see its picture.</source>
      <translation>Prêt : cliquez sur une rue de la carte pour voir sa photo.</translation>
    </message>
    <message>
      <source>Located. Say what it is in the panel, or add an aim to check it.</source>
      <translation>Positionné. Dites ce que c'est dans le panneau, ou ajoutez une visée pour contrôler.</translation>
    </message>
    <message>
      <source>This layer could not be created.</source>
      <translation>Cette couche n'a pas pu être créée.</translation>
    </message>
    <message>
      <source>First create the layers which will receive the objects.</source>
      <translation>Créez d'abord les couches qui recevront les objets.</translation>
    </message>
    <message>
      <source>File of the new layers</source>
      <translation>Fichier des nouvelles couches</translation>
    </message>
    <message>
      <source>Open existing layers</source>
      <translation>Ouvrir des couches existantes</translation>
    </message>
    <message>
      <source>Press 'Start' before aiming.</source>
      <translation>Appuyez sur « Commencer » avant de viser.</translation>
    </message>
    <message>
      <source>in the project</source>
      <translation>dans le projet</translation>
    </message>
    <message>
      <source>This model cannot be read.</source>
      <translation>Ce modèle ne peut pas être lu.</translation>
    </message>
    <message>
      <source>This file holds no layer to fill.</source>
      <translation>Ce fichier ne contient aucune couche à remplir.</translation>
    </message>
    <message>
      <source>My layers</source>
      <translation>Mes couches</translation>
    </message>
    <message>
      <source>I survey:</source>
      <translation>Je relève :</translation>
    </message>
    <message>
      <source>{0} layers of mine</source>
      <translation>{0} couches à moi</translation>
    </message>
    <message>
      <source>{0} layer(s) to add</source>
      <translation>{0} couche(s) à ajouter</translation>
    </message>
    <message>
      <source>{0} layers</source>
      <translation>{0} couches</translation>
    </message>
    <message>
      <source>{0}: {1} layer(s) not in the project</source>
      <translation>{0} : {1} couche(s) absente(s) du projet</translation>
    </message>
    <message>
      <source>Nothing receives objects yet: &lt;a href='survey'&gt;choose what you survey&lt;/a&gt;.</source>
      <translation>Rien ne reçoit encore les objets : &lt;a href='survey'&gt;choisissez ce que vous relevez&lt;/a&gt;.</translation>
    </message>
    <message>
        <source>Read from the tags of the pictures.</source>
        <translation>Lue dans les tags des photos.</translation>
    </message>
    <message>
        <source>Read from the tags of the pictures, which do not say it was measured: check it, or calibrate.</source>
        <translation>Lue dans les tags des photos, qui ne disent pas qu’elle a été mesurée : vérifiez-la, ou étalonnez.</translation>
    </message>
    <message>
        <source>Your value for this campaign, {0:.2f} m, is used. The tags of the pictures say {1:.2f} m.</source>
        <translation>Votre valeur pour cette campagne, {0:.2f} m, est utilisée. Les tags des photos disent {1:.2f} m.</translation>
    </message>
    <message>
        <source>Tag ignored: {0}</source>
        <translation>Tag ignoré : {0}</translation>
    </message>
    <message>
        <source>longer than 2048 characters</source>
        <translation>plus de 2048 caractères</translation>
    </message>
    <message>
        <source>unreadable</source>
        <translation>illisible</translation>
    </message>
    <message>
        <source>unknown version {0}</source>
        <translation>version {0} inconnue</translation>
    </message>
    <message>
        <source>&apos;{0}&apos; is missing</source>
        <translation>« {0} » manque</translation>
    </message>
    <message>
        <source>&apos;{0}&apos; is out of range</source>
        <translation>« {0} » hors des bornes</translation>
    </message>
    <message>
        <source>several different values</source>
        <translation>plusieurs valeurs différentes</translation>
    </message>
    <message>
      <source>The height, lens and position fix of this campaign stay on this computer: the capture layer is not in a GeoPackage with a &apos;campagne&apos; field.</source>
      <translation>La hauteur, l’objectif et le recalage de cette campagne restent sur cet ordinateur : la couche de saisie n’est pas dans un GeoPackage avec un attribut « campagne ».</translation>
    </message>
    <message>
      <source>Save the edits of the layer first, then try again.</source>
      <translation>Enregistrez d’abord les modifications de la couche, puis recommencez.</translation>
    </message>
    <message>
      <source>The layer does not accept new fields.</source>
      <translation>La couche n’accepte pas de nouveaux attributs.</translation>
    </message>
    <message>
      <source>Other campaign ({0}, {1}), {2} m away</source>
      <translation>Autre campagne ({0}, {1}), à {2} m</translation>
    </message>
    <message>
      <source>Same campaign: no good view of this object</source>
      <translation>Même campagne : aucune bonne vue de cet objet</translation>
    </message>
    <message>
      <source>Same campaign, {0} m away</source>
      <translation>Même campagne, à {0} m</translation>
    </message>
    <message>
      <source>{0}, {1}, {2} m away</source>
      <translation>{0}, {1}, à {2} m</translation>
    </message>
    <message>
      <source>No picture here sees this object well</source>
      <translation>Aucune photo d&apos;ici ne voit bien cet objet</translation>
    </message>
    <message>
      <source>No sign-in was made in five minutes. Try again.</source>
      <translation>Aucune connexion en cinq minutes. Recommencez.</translation>
    </message>
    <message>
      <source>This instance could not be reached: check its address.</source>
      <translation>Cette instance ne répond pas : vérifiez son adresse.</translation>
    </message>
        <message>
            <source>layers created at the first click on a street</source>
            <translation>couches créées au premier clic sur une rue</translation>
        </message>
    </context>
  <context>
    <name>DlgDigitizing</name>
    <message>
        <source>Show an annotated crossing</source>
        <translation>Voir un passage piéton annoté</translation>
    </message>
    <message>
        <source>Go to a picture of this sequence where the instance has framed a pedestrian crossing; click again for the next one.</source>
        <translation>Aller à une photo de cette séquence où l&apos;instance a encadré un passage piéton ; cliquer encore pour le suivant.</translation>
    </message>
    <message>
      <source>Keep three corners</source>
      <translation>Garder les 3 coins</translation>
    </message>
    <message>
      <source>The fourth corner is hidden: opposite sides are parallel.</source>
      <translation>Le quatrième coin est caché : les côtés opposés sont parallèles.</translation>
    </message>
    <message>
      <source>Close as a parallelogram</source>
      <translation>Fermer en parallélogramme</translation>
    </message>
    <message>
      <source>The fourth corner is hidden: right angles, the side between the first two corners is kept.</source>
      <translation>Le quatrième coin est caché : angles droits, le côté entre les deux premiers coins est conservé.</translation>
    </message>
    <message>
      <source>Close as a rectangle</source>
      <translation>Fermer en rectangle</translation>
    </message>
    <message>
      <source>Place the point from this aim alone: it must be on the ground, as the corner of a surface or the foot of an object.</source>
      <translation>Place le point d'après cette seule visée : il doit être au sol, comme le coin d'une surface ou le pied d'un objet.</translation>
    </message>
    <message>
      <source>Only visible in this picture</source>
      <translation>Visible sur cette photo seulement</translation>
    </message>
    <message>
      <source>Finish without the height</source>
      <translation>Terminer sans la hauteur</translation>
    </message>
    <message>
      <source>For walls or fences whose height changes along the line.</source>
      <translation>Pour les murs ou les clôtures dont la hauteur change le long du tracé.</translation>
    </message>
    <message>
      <source>Also at every point of lines and surfaces</source>
      <translation>Aussi à chaque point (lignes, surfaces)</translation>
    </message>
    <message>
      <source>Once a point object is located on the ground, one click on its top gives its height. It can be left out each time.</source>
      <translation>Une fois un objet ponctuel placé au sol, un clic sur son sommet donne sa hauteur. On peut s'en passer à chaque fois.</translation>
    </message>
    <message>
      <source>Height: click the top after the foot</source>
      <translation>Hauteur : cliquer le sommet après le pied</translation>
    </message>
    <message>
      <source>Close the surface</source>
      <translation>Fermer la surface</translation>
    </message>
    <message>
      <source>Finish the line</source>
      <translation>Terminer la ligne</translation>
    </message>
    <message>
      <source>Finish or cancel the object in progress first.</source>
      <translation>Terminez ou abandonnez d'abord la saisie en cours.</translation>
    </message>
    <message>
      <source>Delete the last point</source>
      <translation>Supprimer le dernier point</translation>
    </message>
    <message>
      <source>Coordinates and accuracy</source>
      <translation>Coordonnées et précision</translation>
    </message>
    <message>
      <source>Campaign settings</source>
      <translation>Réglages de la campagne</translation>
    </message>
    <message>
      <source>Calibrate the height</source>
      <translation>Étalonner la hauteur</translation>
    </message>
    <message>
      <source>Fix the position (optional)</source>
      <translation>Recaler la position (facultatif)</translation>
    </message>
    <message>
      <source>Check the road signs and the objects already boxed in the pictures.</source>
      <translation>Vérifier les panneaux et les objets déjà encadrés dans les photos.</translation>
    </message>
    <message>
      <source>Panoramax annotations</source>
      <translation>Annotations Panoramax</translation>
    </message>
    <message>
      <source>+ New object</source>
      <translation>+ Nouvel objet</translation>
    </message>
    <message>
        <source>Signs</source>
        <translation>Panneaux</translation>
    </message>
    <message>
        <source>Any layer of the project: your own PCRS or orthophotograph, added through QGIS with your own access rights. A click on a vector layer snaps to its vertices.</source>
        <translation>N'importe quelle couche du projet : votre PCRS ou votre orthophotographie, ajoutés par QGIS avec vos propres droits d'accès. Un clic sur une couche vecteur s'accroche à ses sommets.</translation>
    </message>
    <message>
        <source>Fix the position (optional)...</source>
        <translation>Recaler la position (facultatif)…</translation>
    </message>
    <message>
      <source>Layer receiving the captured objects. Its own attribute form will be opened once the geometry is complete.</source>
      <translation>Couche qui reçoit les objets saisis. Son formulaire s'ouvre une fois la géométrie complète.</translation>
    </message>
    <message>
      <source>Target layer</source>
      <translation>Couche cible</translation>
    </message>
    <message>
      <source>Single aim (object foot on the ground)</source>
      <translation>Visée unique (pied de l'objet au sol)</translation>
    </message>
    <message>
      <source>Locate a point from one aim at the foot of the object, using the camera height and the terrain model. Reliable for close objects only.</source>
      <translation>Positionne un point par une seule visée au pied de l'objet, avec la hauteur de caméra et le modèle de terrain. Fiable pour les objets proches seulement.</translation>
    </message>
    <message>
      <source>Next picture alongside</source>
      <translation>Photo suivante à côté</translation>
    </message>
    <message>
      <source>Show two consecutive pictures of the sequence. The arrows move both by one, and each keeps the aims taken in it.</source>
      <translation>Affiche deux photos consécutives de la séquence. Les flèches les décalent d'un cran et chacune garde ses visées.</translation>
    </message>
    <message>
      <source>Options</source>
      <translation>Options</translation>
    </message>
    <message>
      <source>Measure height (extra aim at the top)</source>
      <translation>Mesurer la hauteur (visée en plus au sommet)</translation>
    </message>
    <message>
      <source>After the two aims locating the base, aim at the top of the object to deduce its height and its Z.</source>
      <translation>Après les deux visées à la base, visez le haut de l'objet pour en déduire sa hauteur et son Z.</translation>
    </message>
    <message>
      <source>Height field</source>
      <translation>Champ hauteur</translation>
    </message>
    <message>
      <source>Optional. Text field where the instance and the pictures used for the capture, with their shooting dates, are written automatically.</source>
      <translation>Facultatif. Champ texte où sont inscrites automatiquement l'instance et les photos utilisées, avec leurs dates.</translation>
    </message>
    <message>
      <source>Source field</source>
      <translation>Champ source</translation>
    </message>
    <message>
      <source>None (relative Z)</source>
      <translation>Aucun (Z relatif)</translation>
    </message>
    <message>
      <source>Optional elevation raster used to turn the relative height into an absolute Z.</source>
      <translation>Raster d'altitude facultatif, pour obtenir un Z absolu.</translation>
    </message>
    <message>
      <source>Elevation model</source>
      <translation>Modèle d'altitude</translation>
    </message>
    <message>
      <source>IGN terrain altitude (LiDAR HD, RGE ALTI)</source>
      <translation>Altitude du terrain IGN (LiDAR HD, RGE ALTI)</translation>
    </message>
    <message>
      <source>When no elevation raster is selected above, ask the French Géoplateforme for the ground altitude. The positions of the objects and shots are sent to data.geopf.fr.</source>
      <translation>Sans raster choisi ci-dessus, l'altitude du sol est demandée à la Géoplateforme. Les positions des objets et des prises de vue sont envoyées à data.geopf.fr.</translation>
    </message>
    <message>
      <source>Correct camera tilt</source>
      <translation>Corriger l'inclinaison de la caméra</translation>
    </message>
    <message>
      <source>Use the pitch and roll declared by the picture. Untick if a camera declares a tilt its pictures no longer have.</source>
      <translation>Utilise le tangage et le roulis déclarés par la photo. À décocher si une caméra déclare une inclinaison que ses images n'ont plus.</translation>
    </message>
    <message>
      <source>Height of the camera above the ground, used by single aims. Remembered for each camera, author and day.</source>
      <translation>Hauteur de la caméra au-dessus du sol, pour la visée unique. Retenue par caméra, auteur et jour.</translation>
    </message>
    <message>
      <source>Take the height deduced from the last vertex located with two aims. Only if both aims were on the object foot.</source>
      <translation>Reprend la hauteur déduite du dernier point à deux visées. Seulement si elles portaient sur le pied de l'objet.</translation>
    </message>
    <message>
      <source>Camera height</source>
      <translation>Hauteur de caméra</translation>
    </message>
    <message>
      <source>Rotates every aim by a fixed angle. Use it when the orange ray drawn on the map is consistently off to one side: adjust until it points at the object. The value is remembered.</source>
      <translation>Fait pivoter toutes les visées d'un angle fixe. À utiliser quand le rayon orange est toujours décalé du même côté : réglez jusqu'à ce qu'il pointe l'objet. La valeur est retenue.</translation>
    </message>
    <message>
      <source>Heading correction</source>
      <translation>Correction d'azimut</translation>
    </message>
    <message>
      <source>Pointing accuracy, including the picture heading uncertainty.</source>
      <translation>Précision de pointé, incertitude sur l'azimut de la photo comprise.</translation>
    </message>
    <message>
      <source>Aim accuracy</source>
      <translation>Précision de visée</translation>
    </message>
    <message>
      <source>Planimetric accuracy of the shooting positions (GNSS).</source>
      <translation>Précision planimétrique des positions de prise de vue (GNSS).</translation>
    </message>
    <message>
      <source>Shooting position accuracy</source>
      <translation>Précision des positions</translation>
    </message>
    <message>
      <source>New object</source>
      <translation>Nouvel objet</translation>
    </message>
    <message>
      <source>Cancel aim</source>
      <translation>Annuler la visée</translation>
    </message>
    <message>
      <source>Delete vertex</source>
      <translation>Supprimer le point</translation>
    </message>
    <message>
      <source>Finish and fill the form</source>
      <translation>Terminer et remplir le formulaire</translation>
    </message>
    <message>
      <source>Abort</source>
      <translation>Abandonner</translation>
    </message>
    <message>
      <source>Pin this picture</source>
      <translation>Épingler cette photo</translation>
    </message>
    <message>
      <source>Add an aim to last vertex</source>
      <translation>Ajouter une visée au dernier point</translation>
    </message>
    <message>
      <source>Aim at the same vertex from one more picture. Three or more aims average out the pointing noise and reveal an aim that does not agree with the others.</source>
      <translation>Visez le même point depuis une photo de plus. À partir de trois visées, l'erreur de pointé se moyenne et une visée discordante se voit.</translation>
    </message>
    <message>
      <source>Unpin</source>
      <translation>Désépingler</translation>
    </message>
    <message>
      <source>Forget the pinned picture.</source>
      <translation>Oublie la photo épinglée.</translation>
    </message>
    <message>
      <source>Freeze the picture on screen in a separate panel. The main viewer stays free, so both sightings can be taken in pictures that are far apart or in different sequences.</source>
      <translation>Fige la photo affichée dans la seconde vue. La vue principale reste libre, pour viser sur des photos éloignées ou de séquences différentes.</translation>
    </message>
    <message>
      <source>In a picture: wheel to zoom, ← → to move along, Esc cancels the aim, Enter finishes, Backspace deletes a vertex.</source>
      <translation>Sur une photo : molette pour zoomer, ← → pour avancer, Échap annule la visée, Entrée termine, Retour arrière supprime un point.</translation>
    </message>
    <message>
      <source>editing enabled</source>
      <translation>édition active</translation>
    </message>
    <message>
      <source>editing disabled - it will be started for you</source>
      <translation>édition inactive, elle sera lancée automatiquement</translation>
    </message>
    <message>
      <source>Aim {}: azimuth {:.1f}°, elevation {:+.1f}°, {:.1f} m</source>
      <translation>Visée {} : azimut {:.1f}°, site {:+.1f}°, {:.1f} m</translation>
    </message>
    <message>
      <source>#</source>
      <translation>#</translation>
    </message>
    <message>
      <source>X</source>
      <translation>X</translation>
    </message>
    <message>
      <source>Y</source>
      <translation>Y</translation>
    </message>
    <message>
      <source>Z</source>
      <translation>Z</translation>
    </message>
    <message>
      <source>Angle</source>
      <translation>Angle</translation>
    </message>
    <message>
      <source>Accuracy</source>
      <translation>Précision</translation>
    </message>
    <message>
      <source>Select the layer that will receive the objects.</source>
      <translation>Choisissez la couche qui recevra les objets.</translation>
    </message>
    <message>
      <source>ground</source>
      <translation>sol</translation>
    </message>
    <message>
      <source>Camera height: {:.1f} m</source>
      <translation>Hauteur de caméra : {:.1f} m</translation>
    </message>
    <message>
      <source>Ground: {:.2f} m ({})</source>
      <translation>Sol : {:.2f} m ({})</translation>
    </message>
    <message>
      <source>Create street furniture layers...</source>
      <translation>Créer les couches de mobilier urbain…</translation>
    </message>
    <message>
      <source>Create a GeoPackage with ready-to-use layers: furniture, covers and poles, lighting, trees, barriers, walls, crossings, parking and planting.</source>
      <translation>Crée un GeoPackage avec des couches prêtes à l'emploi : mobilier, affleurants et poteaux, éclairage, arbres, obstacles, barrières, murs, passages piétons, stationnement et espaces verts.</translation>
    </message>
    <message>
      <source>Open the form as soon as a point is reliable</source>
      <translation>Ouvrir la fiche dès qu'un point est fiable</translation>
    </message>
    <message>
      <source>On a point layer, go straight to the form of the object. An unreliable point always waits for you.</source>
      <translation>Sur une couche de points, passer directement à la fiche de l'objet. Un point peu fiable attend toujours votre décision.</translation>
    </message>
    <message>
      <source>Address and municipality (IGN)</source>
      <translation>Adresse et commune (IGN)</translation>
    </message>
    <message>
      <source>Fill the address, postcode, INSEE code and municipality fields of the layer from the Géoplateforme reverse geocoder. The position of the object is sent to data.geopf.fr.</source>
      <translation>Remplit les champs adresse, code postal, code INSEE et commune de la couche par le géocodage inverse de la Géoplateforme. La position de l'objet est envoyée à data.geopf.fr.</translation>
    </message>
    <message>
      <source>Save the object</source>
      <translation>Enregistrer l'objet</translation>
    </message>
    <message>
      <source>Back to the capture</source>
      <translation>Revenir à la saisie</translation>
    </message>
    <message>
      <source>Stop capturing</source>
      <translation>Arrêter la saisie</translation>
    </message>
    <message>
      <source>Show, beside the picture of the first aim, a shot well placed for the second one. The green squares on the map locate them.</source>
      <translation>Affiche, à côté de la photo de la première visée, une prise de vue bien placée pour la seconde. Les carrés verts de la carte les situent.</translation>
    </message>
    <message>
      <source>Show a suggested view ({})</source>
      <translation>Voir une vue conseillée ({})</translation>
    </message>
    <message>
      <source>Next suggested view ({}/{})</source>
      <translation>Vue conseillée suivante ({}/{})</translation>
    </message>
    <message>
      <source>Measure the height (aim at the top)</source>
      <translation>Mesurer la hauteur (viser le sommet)</translation>
    </message>
    <message>
      <source>Then aim at the top of the object, in the picture where you aimed at its foot: the height is written in the form.</source>
      <translation>Visez ensuite le sommet de l'objet, dans la photo où vous avez visé son pied : la hauteur s'inscrit dans la fiche.</translation>
    </message>
    <message>
      <source>Getting started and settings</source>
      <translation>Prise en main et réglages</translation>
    </message>
    <message>
      <source>Calibrate on a pedestrian crossing...</source>
      <translation>Étalonner sur un passage piéton…</translation>
    </message>
    <message>
      <source>Deduce the camera height from the width of crossing stripes, painted 0.50 m wide, or from any known width on the road.</source>
      <translation>Déduire la hauteur de caméra de la largeur des bandes d'un passage piéton (0,50 m), ou de toute largeur connue sur la chaussée.</translation>
    </message>
    <message>
      <source>Use this height</source>
      <translation>Retenir cette hauteur</translation>
    </message>
    <message>
      <source>Cancel</source>
      <translation>Annuler</translation>
    </message>
    <message>
      <source>Real width</source>
      <translation>Largeur réelle</translation>
    </message>
    <message>
      <source>Zoom in with the wheel and take stripes close to the vehicle. Three stripes or more make the value trustworthy.</source>
      <translation>Zoomez à la molette et choisissez des bandes proches du véhicule. Trois bandes ou plus rendent la valeur fiable.</translation>
    </message>
    <message>
      <source>Calibrate now</source>
      <translation>Étalonner maintenant</translation>
    </message>
    <message>
      <source>Later</source>
      <translation>Plus tard</translation>
    </message>
    <message>
      <source>Three aims per point (check)</source>
      <translation>Trois visées par point (contrôle)</translation>
    </message>
    <message>
      <source>Two aims always cross somewhere: only a third one shows that one of them is wrong. After the second aim, a third one is asked for.</source>
      <translation>Deux visées se croisent toujours : seule une troisième montre que l'une d'elles est fausse. Après la deuxième, une troisième est demandée.</translation>
    </message>
    <message>
      <source>Aim again at the last point</source>
      <translation>Viser encore le dernier point</translation>
    </message>
    <message>
      <source>Aim again at the same object</source>
      <translation>Viser encore le même objet</translation>
    </message>
    <message>
      <source>Aim once more from another picture, as many times as wanted: the position is adjusted on every aim, and a wrong one shows.</source>
      <translation>Viser une fois de plus depuis une autre photo, autant de fois que voulu : la position est ajustée sur toutes les visées, et une visée fausse se voit.</translation>
    </message>
    <message>
      <source>Remove the last aim</source>
      <translation>Retirer la dernière visée</translation>
    </message>
    <message>
      <source>Height of the camera above the ground, used by single aims. Type your own value to replace the calibrated or proposed one. Remembered for each camera, author and day.</source>
      <translation>Hauteur de la caméra au-dessus du sol, utilisée par les visées uniques. Saisissez votre propre valeur pour remplacer celle étalonnée ou proposée. Retenue par appareil, auteur et jour.</translation>
    </message>
    <message>
      <source>Calibrate...</source>
      <translation>Étalonner...</translation>
    </message>
    <message>
      <source>Back to the calibrated {0:.2f} m</source>
      <translation>Revenir aux {0:.2f} m étalonnés</translation>
    </message>
    <message>
      <source>Deduce the camera height from the width of crossing stripes, painted 0.50 m wide, or from the height of an object you measured.</source>
      <translation>Déduire la hauteur de caméra de la largeur de bandes de passage piéton, peintes sur 0,50 m, ou de la hauteur d'un objet que vous avez mesuré.</translation>
    </message>
    <message>
      <source>Pedestrian crossing stripe (width)</source>
      <translation>Bande de passage piéton (largeur)</translation>
    </message>
    <message>
      <source>Object of known height</source>
      <translation>Objet de hauteur connue</translation>
    </message>
    <message>
      <source>Add the measure</source>
      <translation>Ajouter la mesure</translation>
    </message>
    <message>
      <source>Real height</source>
      <translation>Hauteur réelle</translation>
    </message>
    <message>
      <source>Take an upright object you measured with a tape: a standard only gives a range, models differ. Its foot must be visible.</source>
      <translation>Prenez un objet vertical mesuré au mètre : une norme ne donne qu'une plage, et les modèles varient. Son pied doit être visible.</translation>
    </message>
    <message>
      <source>Flat picture: a wide lens does not draw like a pinhole. Without the right model, aims away from the centre are wrong by several degrees.</source>
      <translation>Photo plate : un objectif grand angle ne dessine pas comme un sténopé. Sans le bon modèle, les visées loin du centre sont fausses de plusieurs degrés.</translation>
    </message>
    <message>
      <source>Import...</source>
      <translation>Importer…</translation>
    </message>
    <message>
      <source>Add the lens model of your camera, a JSON file.</source>
      <translation>Ajouter le modèle d'objectif de votre appareil, un fichier JSON.</translation>
    </message>
    <message>
      <source>Lens</source>
      <translation>Objectif</translation>
    </message>
    <message>
      <source>Shot position</source>
      <translation>Position du cliché</translation>
    </message>
    <message>
      <source>Planimetric accuracy assumed for the shooting positions, when a picture does not publish its own.</source>
      <translation>Précision planimétrique supposée pour les prises de vue, quand une photo ne publie pas la sienne.</translation>
    </message>
    <message>
      <source>No correction (ideal lens)</source>
      <translation>Sans correction (objectif idéal)</translation>
    </message>
    <message>
      <source>Address and municipality</source>
      <translation>Adresse et commune</translation>
    </message>
    <message>
      <source>Fill the address, postcode, INSEE code and municipality fields of the layer: the address of the cadastral parcel from the Géoplateforme, OpenStreetMap outside France. The position of the object is sent to data.geopf.fr, and outside France to nominatim.openstreetmap.org.</source>
      <translation>Remplit les champs adresse, code postal, code INSEE et commune de la couche : l'adresse de la parcelle cadastrale par la Géoplateforme, OpenStreetMap hors de France. La position de l'objet est envoyée à data.geopf.fr, et hors de France à nominatim.openstreetmap.org.</translation>
    </message>
    <message>
      <source>Use this model</source>
      <translation>Utiliser ce modèle</translation>
    </message>
    <message>
      <source>No correction</source>
      <translation>Sans correction</translation>
    </message>
    <message>
      <source>To be confirmed</source>
      <translation>À confirmer</translation>
    </message>
    <message>
      <source>OK</source>
      <translation>OK</translation>
    </message>
    <message>
      <source>Reopen my layers ({0})</source>
      <translation>Reprendre mes couches ({0})</translation>
    </message>
    <message>
      <source>Open my layers...</source>
      <translation>Ouvrir mes couches...</translation>
    </message>
    <message>
      <source>Add the layers of a GeoPackage you already have.</source>
      <translation>Ajoute les couches d'un GeoPackage que vous avez déjà.</translation>
    </message>
    <message>
      <source>Add the missing ones</source>
      <translation>Ajouter les manquantes</translation>
    </message>
    <message>
      <source>Keep as is</source>
      <translation>Continuer ainsi</translation>
    </message>
    <message>
      <source>Other layers...</source>
      <translation>Autres couches...</translation>
    </message>
    <message>
      <source>Capture in '{0}'</source>
      <translation>Saisir dans « {0} »</translation>
    </message>
    <message>
      <source>{0}: change</source>
      <translation>{0} : changer</translation>
    </message>
    <message>
      <source>Change...</source>
      <translation>Changer...</translation>
    </message>
    <message>
      <source>Choose what I survey...</source>
      <translation>Choisir ce que je relève…</translation>
    </message>
    <message>
      <source>Capture</source>
      <translation>Saisie</translation>
    </message>
    <message>
      <source>Survey</source>
      <translation>Relevé</translation>
    </message>
    <message>
      <source>Models</source>
      <translation>Modèles</translation>
    </message>
    <message>
      <source>Settings</source>
      <translation>Réglages</translation>
    </message>
    <message>
      <source>A question about these pictures is waiting: &lt;a href='capture'&gt;answer it&lt;/a&gt;.</source>
      <translation>Une question sur ces photos attend : &lt;a href='capture'&gt;y répondre&lt;/a&gt;.</translation>
    </message>
    <message>
      <source>Take it from the last vertex</source>
      <translation>La reprendre du dernier point</translation>
    </message>
    <message>
      <source>Single aim</source>
      <translation>Visée unique</translation>
    </message>
    <message>
      <source>height measured</source>
      <translation>hauteur mesurée</translation>
    </message>
    <message>
      <source>Three aims</source>
      <translation>Trois visées</translation>
    </message>
    <message>
      <source>Two aims</source>
      <translation>Deux visées</translation>
    </message>
    <message>
      <source>{0} · Change in the settings...</source>
      <translation>{0} · Modifier dans les réglages…</translation>
    </message>
      <message>
        <source>Fix on a landmark...</source>
        <translation>Recaler sur un repère…</translation>
    </message>
    <message>
        <source>Aim at a mark of the ground and point where it really is on the orthophoto: the shooting positions of the campaign move by the gap.</source>
        <translation>Visez un repère au sol puis pointez sa vraie place sur l'orthophoto : les positions de prise de vue de la campagne se décalent d'autant.</translation>
    </message>
    <message>
        <source>Calibrate the camera height</source>
        <translation>Étalonner la hauteur de caméra</translation>
    </message>
    <message>
      <source>Campaign</source>
      <translation>Campagne</translation>
    </message>
    <message>
      <source>What is known of it ›</source>
      <translation>Ce que l’on sait d’elle ›</translation>
    </message>
    <message>
      <source>What is known of it: {0} to complete ›</source>
      <translation>Ce que l’on sait d’elle : {0} à compléter ›</translation>
    </message>
    <message>
      <source>Your campaigns are then drawn in blue on the map. Nothing is sent: the account is read from this picture.</source>
      <translation>Vos campagnes sont alors tracées en bleu sur la carte. Rien n&apos;est envoyé : le compte est lu dans cette photo.</translation>
    </message>
    <message>
      <source>Show only mine on the map</source>
      <translation>Ne montrer que les miennes sur la carte</translation>
    </message>
    <message>
      <source>This is not my account</source>
      <translation>Ce n&apos;est pas mon compte</translation>
    </message>
    <message>
      <source>This is my account ({0})</source>
      <translation>C&apos;est mon compte ({0})</translation>
    </message>
    <message>
      <source>On the map: {0}, {1}.</source>
      <translation>Sur la carte : {0}, {1}.</translation>
    </message>
    <message>
      <source>the others</source>
      <translation>les autres</translation>
    </message>
    <message>
      <source>your campaigns ({0})</source>
      <translation>vos campagnes ({0})</translation>
    </message>
    <message>
      <source>Sign in to see your campaigns in blue ›</source>
      <translation>Se connecter pour voir vos campagnes en bleu ›</translation>
    </message>
    <message>
      <source>IGN orthophotograph</source>
      <translation>Orthophoto IGN</translation>
    </message>
    <message>
      <source>Move {0} object(s)</source>
      <translation>Déplacer {0} objet(s)</translation>
    </message>
    <message>
      <source>Put {0} object(s) back where they were</source>
      <translation>Remettre {0} objet(s) à leur place</translation>
    </message>
</context>
  <context>
    <name>DlgSecondView</name>
    <message>
      <source>No picture pinned yet.</source>
      <translation>Aucune photo épinglée.</translation>
    </message>
    <message>
      <source>Next: photo {}</source>
      <translation>Suivante : photo {}</translation>
    </message>
    <message>
      <source>Same object: photo {}</source>
      <translation>Même objet : photo {}</translation>
    </message>
    <message>
      <source>Other photo of the object: {0}/{1}</source>
      <translation>Autre photo de l'objet : {0}/{1}</translation>
    </message>
    <message>
      <source>Photos of this object: {}</source>
      <translation>Photos de cet objet : {}</translation>
    </message>
    <message>
      <source>Previous photo of this object</source>
      <translation>Photo précédente de cet objet</translation>
    </message>
    <message>
      <source>Next photo of this object</source>
      <translation>Photo suivante de cet objet</translation>
    </message>
    <message>
      <source>Pinned: photo {}</source>
      <translation>Épinglée : photo {}</translation>
    </message>
  </context>
  <context>
    <name>DigitizingSession</name>
    <message>
      <source>The aims contradict each other: they cross on the map but pass {:.1f} m above one another. Check that they are on the same detail.</source>
      <translation>Les visées se contredisent : elles se croisent sur la carte mais passent à {:.1f} m l'une au-dessus de l'autre. Vérifiez qu'elles portent sur le même détail.</translation>
    </message>
    <message>
      <source>The top must be aimed at on the picture used for this point.</source>
      <translation>Le sommet se vise sur la photo utilisée pour ce point.</translation>
    </message>
    <message>
        <source>The IGN altimetry does not answer: aim from two pictures, or choose a raster. It is asked again in a minute.</source>
        <translation>L’altimétrie IGN ne répond pas : visez depuis deux photos, ou choisissez un raster. Elle sera redemandée dans une minute.</translation>
    </message>
    <message>
      <source>Single aim: point at the foot of the object, where it meets the ground.</source>
      <translation>Visée unique : visez le pied de l'objet, là où il touche le sol.</translation>
    </message>
    <message>
      <source>No altitude here: tick the IGN terrain (France) or choose a raster, otherwise use two aims.</source>
      <translation>Aucune altitude ici : cochez le terrain IGN (France) ou choisissez un raster, sinon utilisez deux visées.</translation>
    </message>
    <message>
      <source>The picture does not declare the camera tilt: the distance is uncertain.</source>
      <translation>La photo ne déclare pas l'inclinaison de la caméra : la distance est incertaine.</translation>
    </message>
    <message>
      <source>Vertex {} on the ground, {:.1f} m away (± {:.1f} m along the aim).</source>
      <translation>Point {} au sol à {:.1f} m (± {:.1f} m sur la distance).</translation>
    </message>
    <message>
      <source>Now aim at the top of the object.</source>
      <translation>Visez maintenant le haut de l'objet.</translation>
    </message>
    <message>
      <source>The second aim must come from another picture: move with the arrows.</source>
      <translation>La seconde visée doit être faite sur une autre photo : utilisez les flèches.</translation>
    </message>
    <message>
      <source>The top must be aimed at from one of the two pictures used for this point.</source>
      <translation>Le haut doit être visé sur l'une des deux photos utilisées pour ce point.</translation>
    </message>
    <message>
      <source>The top aimed at is below the base: check your two aims.</source>
      <translation>Le haut visé est plus bas que la base : vérifiez vos deux visées.</translation>
    </message>
    <message>
      <source>No vertex to refine yet.</source>
      <translation>Aucun point à affiner pour l'instant.</translation>
    </message>
    <message>
      <source>Aim 1: azimuth {:.0f}°, elevation {:+.1f}°. Check on the map that the orange ray points at the object, then aim at it from another picture.</source>
      <translation>Visée 1 : azimut {:.0f}°, site {:+.1f}°. Vérifiez sur la carte que le rayon orange pointe vers l'objet, puis visez-le sur une autre photo.</translation>
    </message>
    <message>
      <source>Height measured: {:.2f} m (± {:.2f} m).</source>
      <translation>Hauteur mesurée : {:.2f} m (± {:.2f} m).</translation>
    </message>
    <message>
      <source>Aim at vertex {} once more, from another picture.</source>
      <translation>Visez à nouveau le point {}, sur une photo de plus.</translation>
    </message>
    <message>
      <source>The aim does not reach the ground within {:.0f} m: use two aims.</source>
      <translation>La visée ne rencontre pas le sol à moins de {:.0f} m : utilisez deux visées.</translation>
    </message>
    <message>
      <source>Object at {:.0f} m: too far for a single aim, confirm it with a second one.</source>
      <translation>Objet à {:.0f} m : trop loin pour une visée unique, confirmez par une deuxième visée.</translation>
    </message>
    <message>
      <source>Unusual camera height deduced ({:.1f} m): the two aims may not be on the same point.</source>
      <translation>Hauteur de caméra déduite inhabituelle ({:.1f} m) : les deux visées ne portent peut-être pas sur le même point.</translation>
    </message>
    <message>
      <source>Vertex {} located. Now aim at the top of the object to get its height.</source>
      <translation>Point {} positionné. Visez maintenant le haut de l'objet pour obtenir sa hauteur.</translation>
    </message>
    <message>
      <source>Vertex {} adjusted on {} aims: ± {:.1f} m (before: ± {:.1f} m).</source>
      <translation>Point {} ajusté sur {} visées : ± {:.1f} m (avant : ± {:.1f} m).</translation>
    </message>
    <message>
      <source>Vertex {} located, but not reliable (± {:.1f} m): {}</source>
      <translation>Point {} positionné, mais peu fiable (± {:.1f} m) : {}</translation>
    </message>
    <message>
      <source>Vertex {} located (± {:.1f} m).</source>
      <translation>Point {} positionné (± {:.1f} m).</translation>
    </message>
    <message>
      <source>The point is already located: fill in its form, add an aim to check it, or delete it to start over.</source>
      <translation>Le point est déjà positionné : remplissez sa fiche, ajoutez une visée pour le vérifier, ou supprimez-le pour recommencer.</translation>
    </message>
    <message>
      <source>Aim at the same point once more, from another picture: move with the arrows.</source>
      <translation>Visez encore le même point, depuis une autre photo : avancez avec les flèches.</translation>
    </message>
    <message>
      <source>Position adjusted on {} aims: ± {:.1f} m (before: ± {:.1f} m).</source>
      <translation>Position ajustée sur {} visées : ± {:.1f} m (avant : ± {:.1f} m).</translation>
    </message>
    <message>
      <source>The top is {:.1f} m aside from the vertical of the foot: leaning object, or another detail.</source>
      <translation>Le sommet est à {:.1f} m de l'aplomb du pied : objet penché, ou autre détail.</translation>
    </message>
  </context>
  <context>
    <name>Photogrammetry</name>
    <message>
      <source>The two aims must come from two different pictures.</source>
      <translation>Les deux visées doivent venir de deux photos différentes.</translation>
    </message>
    <message>
      <source>The two aims diverge: they cross behind one of the shots. Check that both are on the same object, and that the orange ray on the map points at it.</source>
      <translation>Les deux visées divergent : elles se croisent derrière l'une des prises de vue. Vérifiez qu'elles portent sur le même objet et que le rayon orange pointe vers lui.</translation>
    </message>
    <message>
      <source>At least two aims are needed.</source>
      <translation>Il faut au moins deux visées.</translation>
    </message>
    <message>
      <source>The aims must come from at least two different pictures.</source>
      <translation>Les visées doivent venir d'au moins deux photos différentes.</translation>
    </message>
    <message>
      <source>Aims too parallel: they do not define a point.</source>
      <translation>Visées trop parallèles : elles ne définissent pas de point.</translation>
    </message>
    <message>
      <source>Some aims point away from the computed point: check that they are all on the same object.</source>
      <translation>Certaines visées pointent à l'opposé du point calculé : vérifiez qu'elles portent toutes sur le même objet.</translation>
    </message>
    <message>
      <source>The two shots are too close to each other ({:.1f} m) to intersect.</source>
      <translation>Les deux prises de vue sont trop proches ({:.1f} m) pour permettre une intersection.</translation>
    </message>
    <message>
      <source>Aims too parallel ({}°): aim from a picture offset to the side, or from two pictures on either side of the object.</source>
      <translation>Visées trop parallèles ({}°) : visez depuis une photo décalée sur le côté, ou depuis deux photos encadrant l'objet.</translation>
    </message>
    <message>
      <source>The computed point is more than {:.0f} m from one of the shots: the result cannot be used.</source>
      <translation>Le point calculé est à plus de {:.0f} m d'une prise de vue : le résultat n'est pas exploitable.</translation>
    </message>
    <message>
      <source>Weak intersection angle ({:.0f}°): the position is poorly conditioned.</source>
      <translation>Angle d'intersection faible ({:.0f}°) : la position est mal conditionnée.</translation>
    </message>
    <message>
      <source>Far object ({:.0f} m): accuracy drops quickly with distance.</source>
      <translation>Objet éloigné ({:.0f} m) : la précision se dégrade vite avec la distance.</translation>
    </message>
    <message>
      <source>The aims disagree (mean gap {:.1f} m): one of them is probably not on the same point.</source>
      <translation>Les visées ne concordent pas (écart moyen {:.1f} m) : l'une d'elles ne porte probablement pas sur le même point.</translation>
    </message>
    <message>
      <source>Uncertain intersection angle (down to {:.0f}°).</source>
      <translation>Angle d'intersection incertain (jusqu'à {:.0f}°).</translation>
    </message>
    <message>
      <source>Long distance (up to {:.0f} m).</source>
      <translation>Distance importante (jusqu'à {:.0f} m).</translation>
    </message>
  </context>
  <context>
    <name>CreateLayersAlgorithm</name>
    <message>
      <source>Create capture layers</source>
      <translation>Créer les couches de saisie</translation>
    </message>
    <message>
      <source>Creates in a GeoPackage the layers of a data model, with their forms, lists of values and symbols. Run again on an existing file, it adds what is missing (layers, fields, values of lists) and removes nothing. A model is a JSON file: give your own to use your vocabulary.</source>
      <translation>Crée dans un GeoPackage les couches d'un modèle de données, avec leurs formulaires, listes de valeurs et symboles. Relancé sur un fichier existant, il ajoute ce qui manque (couches, champs, valeurs de listes) et ne supprime rien. Un modèle est un fichier JSON : fournissez le vôtre pour utiliser votre vocabulaire.</translation>
    </message>
    <message>
      <source>Model</source>
      <translation>Modèle</translation>
    </message>
    <message>
      <source>Model file (replaces the model above)</source>
      <translation>Fichier de modèle (remplace le modèle ci-dessus)</translation>
    </message>
    <message>
      <source>Coordinate system</source>
      <translation>Système de coordonnées</translation>
    </message>
    <message>
      <source>GeoPackage</source>
      <translation>GeoPackage</translation>
    </message>
    <message>
      <source>Save your edits of this GeoPackage first.</source>
      <translation>Enregistrez d'abord vos modifications sur ce GeoPackage.</translation>
    </message>
    <message>
      <source>Street furniture</source>
      <translation>Mobilier urbain</translation>
    </message>
    <message>
      <source>PCRS 2.0 (street base map)</source>
      <translation>PCRS 2.0 (plan de corps de rue)</translation>
    </message>
  </context>
  <context>
    <name>LocateFromAimsAlgorithm</name>
    <message>
      <source>Locate objects from aims</source>
      <translation>Positionner des objets à partir de visées</translation>
    </message>
    <message>
      <source>Computes a position for each object from the aims taken in pictures. Input: points at the shooting positions with the fields object_id, picture_id, azimuth (degrees from north), elevation (degrees, negative downwards) and tilt_known. One aim is intersected with the terrain, two or more with each other. Objects that cannot be located have no geometry and a reason in the 'error' field.</source>
      <translation>Calcule la position de chaque objet à partir des visées faites dans les photos. Entrée : des points aux positions de prise de vue avec les champs object_id, picture_id, azimuth (degrés depuis le nord), elevation (degrés, négatif vers le bas) et tilt_known. Une visée est croisée avec le terrain, deux ou plus entre elles. Les objets impossibles à positionner n'ont pas de géométrie et le motif figure dans le champ « error ».</translation>
    </message>
    <message>
      <source>Aims</source>
      <translation>Visées</translation>
    </message>
    <message>
      <source>Camera height, for single aims (m)</source>
      <translation>Hauteur de la caméra, pour les visées uniques (m)</translation>
    </message>
    <message>
      <source>Accuracy of an aim (degrees)</source>
      <translation>Précision d'une visée (degrés)</translation>
    </message>
    <message>
      <source>Accuracy of shooting positions (m)</source>
      <translation>Précision des positions de prise de vue (m)</translation>
    </message>
    <message>
      <source>IGN terrain altitude (France)</source>
      <translation>Altitude du terrain IGN (France)</translation>
    </message>
    <message>
      <source>Elevation raster</source>
      <translation>Raster d'altitude</translation>
    </message>
    <message>
      <source>Located objects</source>
      <translation>Objets positionnés</translation>
    </message>
    <message>
      <source>Missing fields in the aims: {}</source>
      <translation>Champs manquants dans les visées : {}</translation>
    </message>
    <message>
      <source>Computes a position for each object from the aims taken in pictures. Input: points at the shooting positions with the fields object_id, picture_id, azimuth (degrees from north), elevation (degrees, negative downwards), tilt_known and optionally apex_elevation, a second angle towards the top of the object, which gives its height. One aim is intersected with the terrain, two or more with each other. Objects that cannot be located have no geometry and a reason in the 'error' field.</source>
      <translation>Calcule une position pour chaque objet à partir des visées prises dans les photos. Entrée : des points aux positions de prise de vue avec les champs object_id, picture_id, azimuth (degrés depuis le nord), elevation (degrés, négatifs vers le bas), tilt_known et éventuellement apex_elevation, un second angle vers le sommet de l'objet, qui donne sa hauteur. Une visée est croisée avec le terrain, deux ou plus entre elles. Les objets impossibles à positionner n'ont pas de géométrie et indiquent pourquoi dans le champ « error ».</translation>
    </message>
    <message>
      <source>Computes a position for each object from the aims taken in pictures. Input: points at the shooting positions with the fields object_id, picture_id, azimuth (degrees from north), elevation (degrees, negative downwards), tilt_known and optionally apex_elevation, a second angle towards the top of the object, which gives its height, and position_accuracy, the accuracy of each shot in meters. One aim is intersected with the terrain, two or more with each other. Objects that cannot be located have no geometry and a reason in the 'error' field.</source>
      <translation>Calcule la position de chaque objet à partir des visées faites dans les photos. En entrée : des points aux positions de prise de vue avec les champs object_id, picture_id, azimuth (degrés depuis le nord), elevation (degrés, négatifs vers le bas), tilt_known et, en option, apex_elevation, un second angle vers le sommet de l'objet, qui donne sa hauteur, et position_accuracy, la précision de chaque prise de vue en mètres. Une visée est intersectée avec le terrain, deux ou plus entre elles. Les objets impossibles à localiser n'ont pas de géométrie et le champ 'error' dit pourquoi.</translation>
    </message>
  </context>
  <context>
    <name>GeocodeAlgorithm</name>
    <message>
        <source>Objects not geocoded</source>
        <translation>Objets non géocodés</translation>
    </message>
    <message>
      <source>Add address and municipality (IGN)</source>
      <translation>Ajouter adresse et commune (IGN)</translation>
    </message>
    <message>
      <source>Fills the fields adresse, code_postal, code_insee and commune from the Géoplateforme reverse geocoder. The address is kept when it is less than 50 m away, otherwise only the municipality is given. The position of each object is sent to data.geopf.fr.</source>
      <translation>Remplit les champs adresse, code_postal, code_insee et commune par le géocodage inverse de la Géoplateforme. L'adresse est retenue à moins de 50 m, sinon seule la commune est indiquée. La position de chaque objet est envoyée à data.geopf.fr.</translation>
    </message>
    <message>
      <source>Objects</source>
      <translation>Objets</translation>
    </message>
    <message>
      <source>Replace values already there</source>
      <translation>Remplacer les valeurs déjà présentes</translation>
    </message>
    <message>
      <source>Geocoded objects</source>
      <translation>Objets géocodés</translation>
    </message>
    <message>
      <source>{} object(s) could not be geocoded.</source>
      <translation>{} objet(s) n'ont pas pu être géocodés.</translation>
    </message>
    <message>
      <source>Add address and municipality</source>
      <translation>Ajouter adresse et commune</translation>
    </message>
    <message>
      <source>Fills the fields adresse, code_postal, code_insee and commune. In France the address is the one of the cadastral parcel the object stands in front of, otherwise the nearest one within 50 m, otherwise only the municipality is given (Géoplateforme). Outside France OpenStreetMap answers, one object a second, without INSEE code: its data is under the ODbL licence, to be credited. The position of each object is sent to data.geopf.fr, and outside France to nominatim.openstreetmap.org.</source>
      <translation>Remplit les champs adresse, code_postal, code_insee et commune. En France, l'adresse est celle de la parcelle cadastrale devant laquelle se trouve l'objet, sinon la plus proche à moins de 50 m, sinon seule la commune est indiquée (Géoplateforme). Hors de France, OpenStreetMap répond, un objet par seconde, sans code INSEE : ses données sont sous licence ODbL, à créditer. La position de chaque objet est envoyée à data.geopf.fr, et hors de France à nominatim.openstreetmap.org.</translation>
    </message>
  </context>
  <context>
    <name>CalibrateCameraHeightAlgorithm</name>
    <message>
      <source>Aims</source>
      <translation>Visées</translation>
    </message>
    <message>
      <source>Calibrate the camera height from a known width</source>
      <translation>Étalonner la hauteur de caméra sur une largeur connue</translation>
    </message>
    <message>
      <source>Height of the camera above the road, from aims at the two edges of a mark of known width, such as a stripe of a pedestrian crossing (0.50 m in France). Each measure takes three points, in the order of the table: two on one edge, then one on the other edge. Columns: measure_id, azimuth, elevation (degrees, negative downwards). The median of the measures is given, with half of their spread.</source>
      <translation>Hauteur de la caméra au-dessus de la chaussée, à partir de visées sur les deux bords d'un marquage de largeur connue, comme une bande de passage piéton (0,50 m en France). Chaque mesure compte trois points, dans l'ordre de la table : deux sur un bord, puis un sur l'autre bord. Colonnes : measure_id, azimuth, elevation (degrés, négatifs vers le bas). Le résultat est la médiane des mesures, avec la moitié de leur étendue.</translation>
    </message>
    <message>
      <source>aim lower, at the road close to the vehicle</source>
      <translation>visez plus bas, sur la chaussée près du véhicule</translation>
    </message>
    <message>
      <source>the two points of the first edge are too close</source>
      <translation>les deux points du premier bord sont trop proches</translation>
    </message>
    <message>
      <source>the third point must be on the other edge</source>
      <translation>le troisième point doit être sur l'autre bord</translation>
    </message>
    <message>
      <source>the height found is not plausible</source>
      <translation>la hauteur trouvée n'est pas plausible</translation>
    </message>
    <message>
      <source>Real width (m)</source>
      <translation>Largeur réelle (m)</translation>
    </message>
    <message>
      <source>Camera height (m)</source>
      <translation>Hauteur de caméra (m)</translation>
    </message>
    <message>
      <source>Half spread (m)</source>
      <translation>Demi-étendue (m)</translation>
    </message>
    <message>
      <source>Measures used</source>
      <translation>Mesures retenues</translation>
    </message>
    <message>
      <source>a measure needs exactly three points</source>
      <translation>une mesure compte exactement trois points</translation>
    </message>
    <message>
      <source>No usable measure: {}.</source>
      <translation>Aucune mesure exploitable : {}.</translation>
    </message>
    <message>
      <source>no aim</source>
      <translation>aucune visée</translation>
    </message>
    <message>
      <source>The input has no '{}' column.</source>
      <translation>L'entrée n'a pas de colonne « {} ».</translation>
    </message>
    <message>
      <source>this mark is too far: take one closer to the vehicle</source>
      <translation>cette bande est trop loin : prenez-en une plus proche du véhicule</translation>
    </message>
    <message>
      <source>Calibrate the camera height from a known size</source>
      <translation>Étalonner la hauteur de caméra sur une dimension connue</translation>
    </message>
    <message>
      <source>Height of the camera above the ground, from aims at something of known size. A mark on the road, such as a stripe of a pedestrian crossing (0.50 m wide in France), takes three points, in the order of the table: two on one edge, then one on the other edge. An upright object of known height takes two: its foot, then its top. Columns: measure_id, azimuth, elevation (degrees, negative downwards); for an object, height (its real height, m) and, optionally, ground (terrain altitude at its foot minus under the camera, m). The median of the measures is given, with half of their spread.</source>
      <translation>Hauteur de la caméra au-dessus du sol, à partir de visées sur une dimension connue. Une marque au sol, par exemple une bande de passage piéton (0,50 m de large en France), demande trois points, dans l'ordre de la table : deux sur un bord, puis un sur l'autre bord. Un objet vertical de hauteur connue en demande deux : son pied, puis son sommet. Colonnes : measure_id, azimuth, elevation (degrés, négatifs vers le bas) ; pour un objet, height (sa hauteur réelle, m) et, facultativement, ground (altitude du terrain à son pied moins celle sous la caméra, m). La médiane des mesures est retenue, avec la moitié de leur écart.</translation>
    </message>
    <message>
      <source>the top is not above the foot</source>
      <translation>le sommet n'est pas à l'aplomb du pied</translation>
    </message>
    <message>
      <source>the object looks too small, or its top is under its foot</source>
      <translation>l'objet est vu trop petit, ou son sommet est sous son pied</translation>
    </message>
    <message>
      <source>an object needs exactly two points</source>
      <translation>un objet demande exactement deux points</translation>
    </message>
  </context>
  <context>
    <name>SettingsPage</name>
    <message>
      <source>checking...</source>
      <translation>vérification...</translation>
    </message>
    <message>
      <source>Panoramax: getting started</source>
      <translation>Panoramax : prise en main</translation>
    </message>
    <message>
      <source>&lt;h3&gt;Capture the objects seen in street-level pictures&lt;/h3&gt;&lt;ol&gt;&lt;li&gt;&lt;b&gt;Click on the map&lt;/b&gt;: the nearest picture opens below it.&lt;/li&gt;&lt;li&gt;&lt;b&gt;Aim at the object&lt;/b&gt; in two pictures, or once at its foot.&lt;/li&gt;&lt;li&gt;&lt;b&gt;Fill in its form&lt;/b&gt;: position, altitude, height and address are computed for you.&lt;/li&gt;&lt;/ol&gt;Accuracy follows the GNSS of the pictures, often 3 to 5 m.</source>
      <translation>&lt;h3&gt;Saisir les objets visibles sur les photos de rue&lt;/h3&gt;&lt;ol&gt;&lt;li&gt;&lt;b&gt;Cliquez sur la carte&lt;/b&gt; : la photo la plus proche s'ouvre en dessous.&lt;/li&gt;&lt;li&gt;&lt;b&gt;Visez l'objet&lt;/b&gt; sur deux photos, ou une seule fois à son pied.&lt;/li&gt;&lt;li&gt;&lt;b&gt;Remplissez sa fiche&lt;/b&gt; : position, altitude, hauteur et adresse sont calculées pour vous.&lt;/li&gt;&lt;/ol&gt;La précision suit celle du GNSS des photos, souvent 3 à 5 m.</translation>
    </message>
    <message>
      <source>Your setup</source>
      <translation>Votre installation</translation>
    </message>
    <message>
      <source>Capture layers</source>
      <translation>Couches de saisie</translation>
    </message>
    <message>
      <source>Add to the project</source>
      <translation>Ajouter au projet</translation>
    </message>
    <message>
      <source>IGN orthophoto background</source>
      <translation>Fond BD ORTHO (IGN)</translation>
    </message>
    <message>
      <source>Check</source>
      <translation>Vérifier</translation>
    </message>
    <message>
      <source>Pictures, terrain and address services</source>
      <translation>Services photos, altitude et adresse</translation>
    </message>
    <message>
      <source>QGIS Processing</source>
      <translation>Traitement QGIS</translation>
    </message>
    <message>
      <source>Nothing else to install: no Python library, no external software.</source>
      <translation>Rien d'autre à installer : ni bibliothèque Python, ni logiciel externe.</translation>
    </message>
    <message>
      <source>Main settings</source>
      <translation>Réglages principaux</translation>
    </message>
    <message>
      <source>&lt;b&gt;Camera height&lt;/b&gt;: single aims depend on it. Enter it if you know it, or calibrate it on a pedestrian crossing (panel options).</source>
      <translation>&lt;b&gt;Hauteur de caméra&lt;/b&gt; : la visée unique en dépend. Saisissez-la si vous la connaissez, ou étalonnez-la sur un passage piéton (options du panneau).</translation>
    </message>
    <message>
      <source>Documentation</source>
      <translation>Documentation</translation>
    </message>
    <message>
      <source>Single aim</source>
      <translation>Visée unique</translation>
    </message>
    <message>
      <source>one click at the foot of a close object is enough</source>
      <translation>un clic au pied d'un objet proche suffit</translation>
    </message>
    <message>
      <source>IGN terrain altitude</source>
      <translation>Altitude du terrain IGN</translation>
    </message>
    <message>
      <source>gives the Z of the objects</source>
      <translation>donne le Z des objets</translation>
    </message>
    <message>
      <source>Address and municipality</source>
      <translation>Adresse et commune</translation>
    </message>
    <message>
      <source>filled in the form; positions are sent to data.geopf.fr</source>
      <translation>remplies dans la fiche ; les positions sont envoyées à data.geopf.fr</translation>
    </message>
    <message>
      <source>Camera tilt correction</source>
      <translation>Correction d'inclinaison de la caméra</translation>
    </message>
    <message>
      <source>leave ticked</source>
      <translation>à laisser cochée</translation>
    </message>
    <message>
      <source>in the project</source>
      <translation>dans le projet</translation>
    </message>
    <message>
      <source>to create</source>
      <translation>à créer</translation>
    </message>
    <message>
      <source>optional</source>
      <translation>facultatif</translation>
    </message>
    <message>
      <source>enabled</source>
      <translation>activé</translation>
    </message>
    <message>
      <source>enable 'Processing' in the plugin manager</source>
      <translation>activez « Traitement » dans le gestionnaire d'extensions</translation>
    </message>
    <message>
      <source>not checked</source>
      <translation>non vérifiés</translation>
    </message>
    <message>
      <source>all answer</source>
      <translation>tous répondent</translation>
    </message>
    <message>
      <source>the service did not answer</source>
      <translation>le service n'a pas répondu</translation>
    </message>
    <message>
      <source>no answer: {}</source>
      <translation>sans réponse : {}</translation>
    </message>
    <message>
      <source>IGN altimetry</source>
      <translation>altimétrie IGN</translation>
    </message>
    <message>
      <source>IGN geocoding</source>
      <translation>géocodage IGN</translation>
    </message>
    <message>
      <source>&lt;b&gt;Camera height&lt;/b&gt;: single aims depend on it. Enter it if you know it, or calibrate it on a pedestrian crossing or a measured object ('Calibrate...' button of the panel).</source>
      <translation>&lt;b&gt;Hauteur de caméra&lt;/b&gt; : la visée unique en dépend. Saisissez-la si vous la connaissez, ou étalonnez-la sur un passage piéton ou un objet mesuré (bouton « Étalonner... » du panneau).</translation>
    </message>
    <message>
      <source>filled in the form; positions are sent to data.geopf.fr, outside France to OpenStreetMap</source>
      <translation>remplis dans la fiche ; les positions sont envoyées à data.geopf.fr, hors de France à OpenStreetMap</translation>
    </message>
    <message>
      <source>Reopen</source>
      <translation>Reprendre</translation>
    </message>
    <message>
      <source>&lt;h3&gt;Capture the objects seen in street-level pictures&lt;/h3&gt;&lt;ol&gt;&lt;li&gt;&lt;b&gt;Click on the map&lt;/b&gt;: the latest picture there opens.&lt;/li&gt;&lt;li&gt;&lt;b&gt;Aim at an object&lt;/b&gt; in two pictures.&lt;/li&gt;&lt;li&gt;&lt;b&gt;Say what it is&lt;/b&gt;, check its form, save.&lt;/li&gt;&lt;/ol&gt;Accuracy follows the GNSS of the pictures, often 3 to 5 m.</source>
      <translation>&lt;h3&gt;Saisir les objets vus dans les photos de rue&lt;/h3&gt;&lt;ol&gt;&lt;li&gt;&lt;b&gt;Cliquez sur la carte&lt;/b&gt; : la photo la plus récente s'ouvre.&lt;/li&gt;&lt;li&gt;&lt;b&gt;Visez un objet&lt;/b&gt; dans deux photos.&lt;/li&gt;&lt;li&gt;&lt;b&gt;Dites ce que c'est&lt;/b&gt;, vérifiez la fiche, enregistrez.&lt;/li&gt;&lt;/ol&gt;La précision suit le GNSS des photos, souvent 3 à 5 m.</translation>
    </message>
    <message>
      <source>Where do your objects go?</source>
      <translation>Où vont vos objets ?</translation>
    </message>
    <message>
      <source>Background, services and settings</source>
      <translation>Fond de carte, services et réglages</translation>
    </message>
    <message>
      <source>to choose</source>
      <translation>à choisir</translation>
    </message>
    <message>
      <source>{0} layer(s) ready</source>
      <translation>{0} couche(s) prête(s)</translation>
    </message>
    <message>
      <source>Choose what I survey...</source>
      <translation>Choisir ce que je relève…</translation>
    </message>
    <message>
      <source>Layers to fill</source>
      <translation>Couches à remplir</translation>
    </message>
    <message>
      <source>&lt;b&gt;Capture the objects seen in street-level pictures&lt;/b&gt;&lt;ol&gt;&lt;li&gt;&lt;b&gt;Click on the map&lt;/b&gt;: the latest picture there opens.&lt;/li&gt;&lt;li&gt;&lt;b&gt;Aim at an object&lt;/b&gt; in two pictures.&lt;/li&gt;&lt;li&gt;&lt;b&gt;Say what it is&lt;/b&gt;, check its form, save.&lt;/li&gt;&lt;/ol&gt;Accuracy follows the GNSS of the pictures, often 3 to 5 m.</source>
      <translation>&lt;b&gt;Saisir les objets vus dans les photos de rue&lt;/b&gt;&lt;ol&gt;&lt;li&gt;&lt;b&gt;Cliquez sur la carte&lt;/b&gt; : la photo la plus récente s'ouvre.&lt;/li&gt;&lt;li&gt;&lt;b&gt;Visez un objet&lt;/b&gt; dans deux photos.&lt;/li&gt;&lt;li&gt;&lt;b&gt;Dites ce que c'est&lt;/b&gt;, vérifiez la fiche, enregistrez.&lt;/li&gt;&lt;/ol&gt;La précision suit le GNSS des photos, souvent 3 à 5 m.</translation>
    </message>
    <message>
      <source>Choose...</source>
      <translation>Choisir…</translation>
    </message>
    <message>
      <source>Panoramax instance</source>
      <translation>Instance Panoramax</translation>
    </message>
    <message>
      <source>&lt;b&gt;Camera height and lens&lt;/b&gt; are asked for each campaign, on the &lt;a href='capture'&gt;capture tab&lt;/a&gt;, when its pictures come on screen. The height can be calibrated on a pedestrian crossing or a measured object.</source>
      <translation>&lt;b&gt;La hauteur de caméra et l'objectif&lt;/b&gt; sont demandés pour chaque campagne, dans l'&lt;a href='capture'&gt;onglet Saisie&lt;/a&gt;, quand ses photos s'affichent. La hauteur s'étalonne sur un passage piéton ou un objet mesuré.</translation>
    </message>
    <message>
      <source>Accuracy follows the GNSS of the pictures, often 3 to 5 m.</source>
      <translation>La précision suit le GNSS des photos, souvent 3 à 5 m.</translation>
    </message>
  </context>
  <context>
    <name>ModelsPage</name>
    <message>
      <source>Model file</source>
      <translation>Fichier de modèle</translation>
    </message>
    <message>
      <source>Data models</source>
      <translation>Modèles de données</translation>
    </message>
    <message>
      <source>A model says which layers to create, with their fields and lists. The bundled ones cannot be changed: duplicate one to adapt it.</source>
      <translation>Un modèle décrit les couches à créer, leurs champs et leurs listes. Les modèles fournis ne se modifient pas : dupliquez-en un pour l'adapter.</translation>
    </message>
    <message>
      <source>Duplicate and edit...</source>
      <translation>Dupliquer et modifier…</translation>
    </message>
    <message>
      <source>Edit...</source>
      <translation>Modifier…</translation>
    </message>
    <message>
      <source>Import a file...</source>
      <translation>Importer un fichier…</translation>
    </message>
    <message>
      <source>Export...</source>
      <translation>Exporter…</translation>
    </message>
    <message>
      <source>Delete</source>
      <translation>Supprimer</translation>
    </message>
    <message>
      <source>Export the model</source>
      <translation>Exporter le modèle</translation>
    </message>
    <message>
      <source>Delete the model</source>
      <translation>Supprimer le modèle</translation>
    </message>
    <message>
      <source>{} (copy)</source>
      <translation>{} (copie)</translation>
    </message>
    <message>
      <source>Delete '{}'? The layers already created from it are kept.</source>
      <translation>Supprimer « {} » ? Les couches déjà créées à partir de lui sont conservées.</translation>
    </message>
    <message>
      <source>{} (bundled)</source>
      <translation>{} (fourni)</translation>
    </message>
    <message>
      <source>Confirm the deletion</source>
      <translation>Confirmer la suppression</translation>
    </message>
    <message>
      <source>Survey with this model</source>
      <translation>Relever avec ce modèle</translation>
    </message>
  </context>
  <context>
    <name>ModelEditor</name>
    <message>
      <source>Add a field</source>
      <translation>Ajouter un champ</translation>
    </message>
    <message>
      <source>Remove the field</source>
      <translation>Retirer le champ</translation>
    </message>
    <message>
      <source>Edit a data model</source>
      <translation>Modifier un modèle de données</translation>
    </message>
    <message>
      <source>Model name</source>
      <translation>Nom du modèle</translation>
    </message>
    <message>
      <source>Title</source>
      <translation>Titre</translation>
    </message>
    <message>
      <source>Geometry</source>
      <translation>Géométrie</translation>
    </message>
    <message>
      <source>Colour</source>
      <translation>Couleur</translation>
    </message>
    <message>
      <source>One colour per value of</source>
      <translation>Une couleur par valeur de</translation>
    </message>
    <message>
      <source>Layers and fields</source>
      <translation>Couches et champs</translation>
    </message>
    <message>
      <source>Lists of values</source>
      <translation>Listes de valeurs</translation>
    </message>
    <message>
      <source>Fields of every layer</source>
      <translation>Champs de toutes les couches</translation>
    </message>
    <message>
      <source>Layers already created keep what they have: creating them again adds what is new and removes nothing.</source>
      <translation>Les couches déjà créées gardent leur contenu : les recréer ajoute les nouveautés sans rien supprimer.</translation>
    </message>
    <message>
      <source>Add a list</source>
      <translation>Ajouter une liste</translation>
    </message>
    <message>
      <source>Name of the list</source>
      <translation>Nom de la liste</translation>
    </message>
    <message>
      <source>Name</source>
      <translation>Nom</translation>
    </message>
    <message>
      <source>Label</source>
      <translation>Libellé</translation>
    </message>
    <message>
      <source>Type</source>
      <translation>Type</translation>
    </message>
    <message>
      <source>List</source>
      <translation>Liste</translation>
    </message>
    <message>
      <source>Required</source>
      <translation>Obligatoire</translation>
    </message>
    <message>
      <source>Add a layer</source>
      <translation>Ajouter une couche</translation>
    </message>
    <message>
      <source>Remove the layer</source>
      <translation>Retirer la couche</translation>
    </message>
    <message>
      <source>Remove the list</source>
      <translation>Retirer la liste</translation>
    </message>
    <message>
      <source>Label shown</source>
      <translation>Libellé affiché</translation>
    </message>
    <message>
      <source>Value stored</source>
      <translation>Valeur enregistrée</translation>
    </message>
    <message>
      <source>Add a value</source>
      <translation>Ajouter une valeur</translation>
    </message>
    <message>
      <source>Remove the value</source>
      <translation>Retirer la valeur</translation>
    </message>
    <message>
      <source>New layer {}</source>
      <translation>Nouvelle couche {}</translation>
    </message>
    <message>
      <source>The model needs a name.</source>
      <translation>Le modèle a besoin d'un nom.</translation>
    </message>
    <message>
      <source>Data models</source>
      <translation>Modèles de données</translation>
    </message>
    <message>
      <source>Or type a code, #rrggbb</source>
      <translation>Ou saisissez un code, #rrggbb</translation>
    </message>
    <message>
      <source>Save the model</source>
      <translation>Enregistrer le modèle</translation>
    </message>
    <message>
      <source>Cancel</source>
      <translation>Annuler</translation>
    </message>
  </context>
  <context>
    <name>RegisterCampaignAlgorithm</name>
    <message>
        <source>Tags removed by publishing, as JSON</source>
        <translation>Tags retirés par la publication, en JSON</translation>
    </message>
    <message>
        <source>Calibration method</source>
        <translation>Méthode de l’étalonnage</translation>
    </message>
    <message>
        <source>Tags read on the pictures, as JSON</source>
        <translation>Tags lus sur les photos, en JSON</translation>
    </message>
    <message>
      <source>Lens model chosen, as data</source>
      <translation>Modèle d'objectif choisi, en données</translation>
    </message>
    <message>
      <source>Pictures aimed at, as a JSON list</source>
      <translation>Photos visées, en liste JSON</translation>
    </message>
    <message>
      <source>The list of pictures cannot be read.</source>
      <translation>La liste des photos est illisible.</translation>
    </message>
    <message>
      <source>Adds to a capture GeoPackage, or brings up to date, the row of a picture campaign (one camera, one operator, one day): camera height and how it was obtained, heading correction, lens, position fix, license. The objects refer to it by their 'campagne' field. The pictures aimed at are kept in a second table, with their tilt and the position fix applied.</source>
      <translation>Ajoute à un GeoPackage de saisie, ou met à jour, la ligne d'une campagne photo (une caméra, un opérateur, un jour) : hauteur de caméra et son origine, correction de cap, objectif, recalage, licence. Les objets s'y réfèrent par leur champ « campagne ». Les photos visées sont gardées dans une seconde table, avec leur inclinaison et le recalage appliqué.</translation>
    </message>
    <message>
        <source>Data the landmarks were pointed on</source>
        <translation>Données sur lesquelles les repères ont été pointés</translation>
    </message>
    <message>
      <source>Record a picture campaign</source>
      <translation>Enregistrer une campagne de photos</translation>
    </message>
    <message>
      <source>Campaign</source>
      <translation>Campagne</translation>
    </message>
    <message>
      <source>Shooting date</source>
      <translation>Date de prise de vue</translation>
    </message>
    <message>
      <source>Author</source>
      <translation>Auteur</translation>
    </message>
    <message>
      <source>Camera</source>
      <translation>Appareil</translation>
    </message>
    <message>
      <source>Panoramax instance</source>
      <translation>Instance Panoramax</translation>
    </message>
    <message>
      <source>License</source>
      <translation>Licence</translation>
    </message>
    <message>
      <source>Origin of the camera height</source>
      <translation>Origine de la hauteur de caméra</translation>
    </message>
    <message>
      <source>Camera height (m)</source>
      <translation>Hauteur de caméra (m)</translation>
    </message>
    <message>
      <source>Measures used</source>
      <translation>Mesures retenues</translation>
    </message>
    <message>
      <source>Half spread (m)</source>
      <translation>Demi-étendue (m)</translation>
    </message>
    <message>
      <source>Heading correction (degrees)</source>
      <translation>Correction de cap (degrés)</translation>
    </message>
    <message>
      <source>GeoPackage</source>
      <translation>GeoPackage</translation>
    </message>
    <message>
      <source>The campaign needs a name.</source>
      <translation>La campagne a besoin d'un nom.</translation>
    </message>
    <message>
      <source>Calibrated camera height (m)</source>
      <translation>Hauteur de caméra étalonnée (m)</translation>
    </message>
    <message>
      <source>Calibrated on</source>
      <translation>Étalonnée sur</translation>
    </message>
    <message>
      <source>Lens model</source>
      <translation>Modèle d'objectif</translation>
    </message>
    <message>
        <source>Position fix to the east (m)</source>
        <translation>Recalage vers l’est (m)</translation>
    </message>
    <message>
        <source>Position fix to the north (m)</source>
        <translation>Recalage vers le nord (m)</translation>
    </message>
    <message>
        <source>Landmarks used</source>
        <translation>Nombre de repères</translation>
    </message>
    <message>
        <source>Landmarks of the position fix</source>
        <translation>Repères du recalage</translation>
    </message>
    <message>
      <source>Campaign {}: its landmarks cannot be read, they are left as they are.</source>
      <translation>Campagne {} : ses repères sont illisibles, ils sont laissés tels quels.</translation>
    </message>
    <message>
      <source>Milestones accepted without a landmark</source>
      <translation>Jalons acceptés sans repère</translation>
    </message>
</context>
  <context>
    <name>Panoramax2VectorProvider</name>
    <message>
      <source>Panoramax2Vector</source>
      <translation>Panoramax2Vector</translation>
    </message>
    <message>
      <source>Panoramax2Vector - Tools</source>
      <translation>Panoramax2Vector - Outils</translation>
    </message>
  </context>
  <context>
    <name>ImportLensAlgorithm</name>
    <message>
      <source>Import a lens model</source>
      <translation>Importer un modèle d'objectif</translation>
    </message>
    <message>
      <source>Lens file</source>
      <translation>Fichier d'objectif</translation>
    </message>
    <message>
      <source>Lens name</source>
      <translation>Nom de l'objectif</translation>
    </message>
    <message>
      <source>Lens model</source>
      <translation>Modèle d'objectif</translation>
    </message>
    <message>
      <source>Adds a lens model, a JSON file, used to read flat pictures. 360° pictures need none.</source>
      <translation>Ajoute un modèle d'objectif, un fichier JSON, pour lire les photos plates. Les photos 360° n'en ont pas besoin.</translation>
    </message>
    <message>
      <source>Adds the cameras of an OpenSfM or OpenDroneMap cameras.json file to the lens models used to read flat pictures. 360° pictures need none.</source>
      <translation>Ajoute les caméras d'un fichier cameras.json d'OpenSfM ou d'OpenDroneMap aux modèles d'objectif utilisés pour lire les photos plates. Les photos 360° n'en ont pas besoin.</translation>
    </message>
  </context>
  <context>
    <name>RecomputeFromAimsAlgorithm</name>
    <message>
      <source>Lens of flat pictures, empty: the one in use</source>
      <translation>Objectif des photos planes, vide : celui en cours</translation>
    </message>
    <message>
      <source>{} aim(s) could not take this lens: no pixel kept, a stretched picture, or another shape of picture.</source>
      <translation>{} visée(s) n'ont pas pu prendre cet objectif : pas de pixel gardé, photo étirée ou autre format de photo.</translation>
    </message>
    <message>
      <source>No correction (ideal lens)</source>
      <translation>Sans correction (objectif idéal)</translation>
    </message>
    <message>
      <source>{} object(s) aimed at from several campaigns: each aim was computed with the settings of its own camera, noted in the 'calcul_campagnes' field.</source>
      <translation>{} objet(s) visés depuis plusieurs campagnes : chaque visée a été calculée avec les réglages de sa propre caméra, notés dans le champ « calcul_campagnes ».</translation>
    </message>
    <message>
      <source>Objects</source>
      <translation>Objets</translation>
    </message>
    <message>
      <source>Accuracy of an aim (degrees)</source>
      <translation>Précision d'une visée (degrés)</translation>
    </message>
    <message>
      <source>Accuracy of shooting positions (m)</source>
      <translation>Précision des positions de prise de vue (m)</translation>
    </message>
    <message>
      <source>IGN terrain altitude (France)</source>
      <translation>Altitude du terrain IGN (France)</translation>
    </message>
    <message>
      <source>Elevation raster</source>
      <translation>Raster d'altitude</translation>
    </message>
    <message>
      <source>Compute objects again from their aims</source>
      <translation>Recalculer des objets à partir de leurs visées</translation>
    </message>
    <message>
      <source>Computes the geometry and the height of captured objects again from the pixels aimed at, kept in their 'visees' field, after a change of camera height, of heading correction, of lens or of terrain model. A camera height, a turn and a lens belong to one campaign and only change the aims made in it: name it when the objects come from several. Lens: empty keeps the one in use, 'captured' goes back to the one of the click, 'none' reads an ideal lens. An object aimed at from several campaigns is computed with the settings of each camera, noted in its 'calcul_campagnes' field. The input layer is not changed. Objects without aims are copied as they are.</source>
      <translation>Recalcule la géométrie et la hauteur des objets saisis à partir des pixels visés, gardés dans leur champ « visees », après un changement de hauteur de caméra, de correction de cap, d'objectif ou de modèle de terrain. Une hauteur de caméra, une rotation et un objectif valent pour une campagne et ne changent que les visées faites dans celle-ci : nommez-la quand les objets en ont plusieurs. Objectif : vide garde celui en cours, « captured » revient à celui du clic, « none » lit un objectif idéal. Un objet visé depuis plusieurs campagnes est calculé avec les réglages de chaque caméra, notés dans son champ « calcul_campagnes ». La couche en entrée n'est pas modifiée. Les objets sans visées sont recopiés tels quels.</translation>
    </message>
    <message>
      <source>Camera height (m), empty: as captured</source>
      <translation>Hauteur de caméra (m), vide : celle de la saisie</translation>
    </message>
    <message>
      <source>Turn of the aims (degrees)</source>
      <translation>Rotation des visées (degrés)</translation>
    </message>
    <message>
      <source>Recomputed objects</source>
      <translation>Objets recalculés</translation>
    </message>
    <message>
      <source>The layer has no field '{}'.</source>
      <translation>La couche n'a pas de champ « {} ».</translation>
    </message>
    <message>
      <source>{} object(s) could not be computed again.</source>
      <translation>{} objet(s) n'ont pas pu être recalculés.</translation>
    </message>
    <message>
      <source>Campaign the height, the turn and the lens belong to</source>
      <translation>Campagne concernée par la hauteur, la rotation et l'objectif</translation>
    </message>
    <message>
      <source>These objects come from several campaigns ({}): name the one this camera height, turn or lens belongs to.</source>
      <translation>Ces objets viennent de plusieurs campagnes ({}) : nommez celle à laquelle appartient cette hauteur de caméra, cette rotation ou cet objectif.</translation>
    </message>
  </context>
  <context>
    <name>KindChooser</name>
    <message>
      <source>What is it?</source>
      <translation>Qu'est-ce que c'est ?</translation>
    </message>
    <message>
      <source>Narrow the list...</source>
      <translation>Filtrer la liste...</translation>
    </message>
    <message>
      <source>New type...</source>
      <translation>Nouveau type...</translation>
    </message>
    <message>
      <source>New layer...</source>
      <translation>Nouvelle couche...</translation>
    </message>
    <message>
      <source>line</source>
      <translation>ligne</translation>
    </message>
    <message>
      <source>area</source>
      <translation>surface</translation>
    </message>
    <message>
      <source>Used last</source>
      <translation>Derniers choix</translation>
    </message>
    <message>
      <source>Name</source>
      <translation>Nom</translation>
    </message>
    <message>
      <source>Geometry:</source>
      <translation>Géométrie :</translation>
    </message>
    <message>
      <source>Cancel</source>
      <translation>Annuler</translation>
    </message>
    <message>
      <source>Points</source>
      <translation>Points</translation>
    </message>
    <message>
      <source>Lines</source>
      <translation>Lignes</translation>
    </message>
    <message>
      <source>Areas</source>
      <translation>Surfaces</translation>
    </message>
    <message>
      <source>Layer</source>
      <translation>Couche</translation>
    </message>
    <message>
      <source>Create</source>
      <translation>Créer</translation>
    </message>
    <message>
      <source>&lt;b&gt;New type&lt;/b&gt;, added to the list of a layer</source>
      <translation>&lt;b&gt;Nouveau type&lt;/b&gt;, ajouté à la liste d'une couche</translation>
    </message>
    <message>
      <source>&lt;b&gt;New layer&lt;/b&gt;, beside the others</source>
      <translation>&lt;b&gt;Nouvelle couche&lt;/b&gt;, à côté des autres</translation>
    </message>
    <message>
      <source>Give it a name.</source>
      <translation>Donnez-lui un nom.</translation>
    </message>
    <message>
      <source>Create '{0}'...</source>
      <translation>Créer « {0} »…</translation>
    </message>
    <message>
      <source>A two-colour dot: known to both, filed in the first.</source>
      <translation>Pastille bicolore : connu des deux, rangé dans le premier.</translation>
    </message>
    <message>
      <source>My layers</source>
      <translation>Mes couches</translation>
    </message>
    <message>
      <source>All</source>
      <translation>Tout</translation>
    </message>
    <message>
      <source>Also in {0}: choose that model above to file it there.</source>
      <translation>Aussi dans {0} : choisissez ce modèle en haut pour l'y ranger.</translation>
    </message>
  </context>
  <context>
    <name>InstancesPane</name>
    <message>
      <source>Reading the list of instances...</source>
      <translation>Lecture de la liste des instances...</translation>
    </message>
    <message>
      <source>Panoramax instances</source>
      <translation>Instances Panoramax</translation>
    </message>
    <message>
      <source>Panoramax is a federation of independent servers. Pick the meta catalogue to search across all of them, or a specific instance to work only with its pictures.</source>
      <translation>Panoramax est une fédération de serveurs indépendants. Choisissez le méta-catalogue pour chercher dans tous, ou une instance pour ne travailler qu'avec ses photos.</translation>
    </message>
    <message>
      <source>Filter by name, coverage or address...</source>
      <translation>Filtrer par nom, couverture ou adresse...</translation>
    </message>
    <message>
      <source>Refresh</source>
      <translation>Actualiser</translation>
    </message>
    <message>
      <source>Download the current list from the Panoramax federation.</source>
      <translation>Télécharger la liste à jour de la fédération Panoramax.</translation>
    </message>
    <message>
      <source>Add an instance...</source>
      <translation>Ajouter une instance...</translation>
    </message>
    <message>
      <source>Register a Panoramax server that is not federated.</source>
      <translation>Déclarer un serveur Panoramax non fédéré.</translation>
    </message>
    <message>
      <source>Forget</source>
      <translation>Oublier</translation>
    </message>
    <message>
      <source>Use this instance</source>
      <translation>Utiliser cette instance</translation>
    </message>
    <message>
      <source>Add a Panoramax instance</source>
      <translation>Ajouter une instance Panoramax</translation>
    </message>
    <message>
      <source>Address of the instance (for example https://my-panoramax.fr):</source>
      <translation>Adresse de l'instance (par exemple https://mon-panoramax.fr) :</translation>
    </message>
    <message>
      <source>Forget this instance</source>
      <translation>Oublier cette instance</translation>
    </message>
    <message>
      <source>Instance</source>
      <translation>Instance</translation>
    </message>
    <message>
      <source>Coverage</source>
      <translation>Couverture</translation>
    </message>
    <message>
      <source>Licence</source>
      <translation>Licence</translation>
    </message>
    <message>
      <source>Address</source>
      <translation>Adresse</translation>
    </message>
    <message>
      <source>{} instances available.</source>
      <translation>{} instances disponibles.</translation>
    </message>
    <message>
      <source>Unreachable instance</source>
      <translation>Instance injoignable</translation>
    </message>
    <message>
      <source>{} added.</source>
      <translation>{} ajoutée.</translation>
    </message>
    <message>
      <source>Remove {} from the list?</source>
      <translation>Retirer {} de la liste ?</translation>
    </message>
    <message>
      <source>custom</source>
      <translation>personnalisée</translation>
    </message>
    <message>
      <source>Address of another instance, https://my-panoramax.fr</source>
      <translation>Adresse d'une autre instance, https://mon-panoramax.fr</translation>
    </message>
    <message>
      <source>Add</source>
      <translation>Ajouter</translation>
    </message>
    <message>
      <source>Confirm the removal</source>
      <translation>Confirmer le retrait</translation>
    </message>
    <message>
      <source>Close</source>
      <translation>Fermer</translation>
    </message>
  </context>
  <context>
    <name>SurveyPage</name>
    <message>
      <source>What I survey</source>
      <translation>Ce que je relève</translation>
    </message>
    <message>
      <source>Tick what you want to capture, then click on a street of the map, aim at an object and say what it is.</source>
      <translation>Cochez ce que vous voulez saisir, puis cliquez sur une rue de la carte, visez un objet et dites ce que c'est.</translation>
    </message>
    <message>
      <source>Layers of the project</source>
      <translation>Couches du projet</translation>
    </message>
    <message>
      <source>Models</source>
      <translation>Modèles</translation>
    </message>
    <message>
      <source>An object known to two models is filed in the upper one.</source>
      <translation>Un objet connu de deux modèles est rangé dans le plus haut.</translation>
    </message>
    <message>
      <source>Import or edit models...</source>
      <translation>Importer ou modifier des modèles…</translation>
    </message>
    <message>
      <source>Change the file...</source>
      <translation>Changer le fichier…</translation>
    </message>
    <message>
      <source>Open existing layers...</source>
      <translation>Ouvrir des couches existantes…</translation>
    </message>
    <message>
      <source>Start</source>
      <translation>Commencer</translation>
    </message>
    <message>
      <source>Cancel</source>
      <translation>Annuler</translation>
    </message>
    <message>
      <source>Higher priority</source>
      <translation>Plus prioritaire</translation>
    </message>
    <message>
      <source>Tick at least one model or layer.</source>
      <translation>Cochez au moins un modèle ou une couche.</translation>
    </message>
    <message>
      <source>New layers go to &lt;b&gt;{0}&lt;/b&gt;</source>
      <translation>Les nouvelles couches vont dans &lt;b&gt;{0}&lt;/b&gt;</translation>
    </message>
      <message>
        <source>IGN orthophoto background (down to 5 cm)</source>
        <translation>Fond orthophoto IGN (jusqu'à 5 cm)</translation>
    </message>
    <message>
        <source>Added under the captured objects: it is what a position is checked and fixed on.</source>
        <translation>Ajoutée sous les objets saisis : c'est sur elle qu'on contrôle et recale une position.</translation>
    </message>
        <message>
            <source>1 · What will you survey?</source>
            <translation>1 · Qu&apos;allez-vous relever ?</translation>
        </message>
        <message>
            <source>2 · Where to save it?</source>
            <translation>2 · Où l&apos;enregistrer ?</translation>
        </message>
        <message>
            <source>A new survey</source>
            <translation>Un nouveau relevé</translation>
        </message>
        <message>
            <source>Another name or folder...</source>
            <translation>Choisir un autre nom ou dossier</translation>
        </message>
        <message>
            <source>Continue an existing survey</source>
            <translation>Continuer un relevé existant…</translation>
        </message>
        <message>
            <source>The last one: &lt;b&gt;{0}&lt;/b&gt;</source>
            <translation>Le dernier : &lt;b&gt;{0}&lt;/b&gt;</translation>
        </message>
        <message>
            <source>(completed, nothing in it is overwritten)</source>
            <translation>(complété, rien n&apos;y est écrasé)</translation>
        </message>
        <message>
            <source>Start surveying</source>
            <translation>Commencer à relever</translation>
        </message>
        <message>
            <source>Hide the layers</source>
            <translation>Masquer les couches</translation>
        </message>
        <message>
            <source>See the {0} layers</source>
            <translation>Voir les {0} couches</translation>
        </message>
        <message>
            <source>Then click a street on the map.</source>
            <translation>Puis cliquez une rue sur la carte.</translation>
        </message>
        <message>
            <source>{0} layers in {1}.</source>
            <translation>{0} couches dans {1}.</translation>
        </message>
    </context>
  <context>
    <name>InstancesDock</name>
    <message>
      <source>Panoramax instances</source>
      <translation>Instances Panoramax</translation>
    </message>
  </context>
<context>
    <name>PositionFixFlow</name>
    <message>
      <source>Aim at a mark of the ground you can also see on the map.</source>
      <translation>Visez un repère au sol que vous voyez aussi sur la carte.</translation>
    </message>
    <message>
      <source>Click on the map where this mark really is.</source>
      <translation>Cliquez sur la carte la vraie place de ce repère.</translation>
    </message>
    <message>
        <source>Snapped to a vertex of the reference.</source>
        <translation>Accroché à un point de la référence.</translation>
    </message>
    <message>
        <source>Add the public PCRS (where there is one)</source>
        <translation>Ajouter le PCRS public (là où il existe)</translation>
    </message>
    <message>
        <source>The PCRS of the Géoplateforme does not answer.</source>
        <translation>Le PCRS de la Géoplateforme ne répond pas.</translation>
    </message>
    <message>
        <source>Moving the objects...</source>
        <translation>Déplacement des objets…</translation>
    </message>
    <message>
        <source>With landmarks in three places, the extension can say how good the fix is between them.</source>
        <translation>Avec des repères à trois endroits, l'extension pourra dire ce que vaut le recalage entre eux.</translation>
    </message>
    <message>
        <source>The landmarks are too far apart to check one another.</source>
        <translation>Les repères sont trop éloignés les uns des autres pour se contrôler.</translation>
    </message>
    <message>
        <source>Check, each landmark found again from the others: median {0:.1f} m, at worst {1:.1f} m.</source>
        <translation>Contrôle, chaque repère retrouvé par les autres : médiane {0:.1f} m, au pire {1:.1f} m.</translation>
    </message>
    <message>
        <source>Not fixed here: no landmark within {0:.0f} m and {1:.0f} min.</source>
        <translation>Pas recalé ici : aucun repère à moins de {0:.0f} m et {1:.0f} min.</translation>
    </message>
    <message>
        <source>It holds within {0:.0f} m and {1:.0f} min of them.</source>
        <translation>Il vaut à moins de {0:.0f} m et {1:.0f} min d'eux.</translation>
    </message>
    <message>
        <source>Objects of this campaign without kept aims, left where they are: {0}.</source>
        <translation>Objets de cette campagne sans visées conservées, laissés en place : {0}.</translation>
    </message>
    <message>
        <source>Too far to be checked: {0}.</source>
        <translation>Trop éloignés pour être contrôlés : {0}.</translation>
    </message>
    <message>
        <source>Now aim at the same mark from another picture.</source>
        <translation>Visez maintenant le même repère depuis une autre photo.</translation>
    </message>
    <message>
        <source>RTK position: left as published.</source>
        <translation>Position RTK : conservée telle quelle.</translation>
    </message>
    <message>
        <source>Fixed by {0:.1f} m.</source>
        <translation>Recalée de {0:.1f} m.</translation>
    </message>
    <message>
        <source>Display a picture first: its campaign is what gets fixed.</source>
        <translation>Affichez d'abord une photo : c'est sa campagne qui sera recalée.</translation>
    </message>
    <message>
        <source>Finish or cancel the object in progress first.</source>
        <translation>Terminez ou abandonnez d'abord l'objet en cours.</translation>
    </message>
    <message>
        <source>These positions are RTK fixed: there is nothing to fix.</source>
        <translation>Ces positions sont en RTK fixe : il n'y a rien à recaler.</translation>
    </message>
    <message>
        <source>The camera height is not checked: a single aim is only as good as it is. Calibrate it first, or take a mark close by.</source>
        <translation>La hauteur de caméra n'est pas vérifiée : une visée unique ne vaut pas mieux qu'elle. Étalonnez-la d'abord, ou prenez un repère tout proche.</translation>
    </message>
    <message>
        <source>Position fix of the campaign</source>
        <translation>Recalage de la campagne</translation>
    </message>
    <message>
        <source>{0} object(s) moved. Save your edits, or undo them.</source>
        <translation>{0} objet(s) déplacé(s). Enregistrez les modifications, ou annulez-les.</translation>
    </message>
    <message>
        <source>{0:.0f} m from where the picture puts it: point the same mark, or aim again.</source>
        <translation>À {0:.0f} m de là où la photo le situe : pointez le même repère, ou reprenez la visée.</translation>
    </message>
    <message>
        <source>Fix: {0:.1f} m ({1:+.1f} m east, {2:+.1f} m north), {3} landmark(s).</source>
        <translation>Recalage : {0:.1f} m ({1:+.1f} m vers l’est, {2:+.1f} m vers le nord), {3} repère(s).</translation>
    </message>
    <message>
        <source>The landmarks differ by up to {0:.1f} m.</source>
        <translation>Les repères diffèrent jusqu'à {0:.1f} m.</translation>
    </message>
    <message>
        <source>Fixed by {0:.1f} m, as the tags of the picture say.</source>
        <translation>Recalée de {0:.1f} m, comme le disent les tags de la photo.</translation>
    </message>
    <message>
        <source>Pointed on {0}, {1} landmark(s).</source>
        <translation>Pointé sur {0}, {1} repère(s).</translation>
    </message>
    <message>
        <source>These pictures already carry a position fix of {0:.1f} m. Landmarks set here replace it for the whole campaign.</source>
        <translation>Ces photos portent déjà un recalage de {0:.1f} m. Des repères posés ici le remplacent pour toute la campagne.</translation>
    </message>
    <message>
      <source>The landmarks of this campaign cannot be read in the GeoPackage: they are left as they are. Correct or empty the field recalage_reperes first.</source>
      <translation>Les repères de cette campagne sont illisibles dans le GeoPackage : ils sont laissés tels quels. Corrigez ou videz d'abord le champ recalage_reperes.</translation>
    </message>
    <message>
      <source>Reading the pictures of the sequence...</source>
      <translation>Lecture des photos de la séquence...</translation>
    </message>
    <message>
      <source>The pictures of this sequence could not be had.</source>
      <translation>Les photos de cette séquence n’ont pas pu être lues.</translation>
    </message>
    <message>
      <source>{0} object(s) of the campaign can be computed again from their aims.</source>
      <translation>{0} objet(s) de la campagne peuvent être recalculés depuis leurs visées.</translation>
    </message>
    <message>
      <source>{0} object(s) can go back where their pictures put them.</source>
      <translation>{0} objet(s) peuvent revenir où leurs photos les plaçaient.</translation>
    </message>
    <message>
      <source>RTK: {0:.0f} %.</source>
      <translation>RTK : {0:.0f} %.</translation>
    </message>
    <message>
      <source>{0} geometry(ies) retouched by hand will be left as they are.</source>
      <translation>{0} géométrie(s) retouchée(s) à la main seront laissées telles quelles.</translation>
    </message>
    <message>
      <source>Give the camera height first (Camera and height), or aim at the same mark from another picture.</source>
      <translation>Renseignez d'abord la hauteur de la caméra (Caméra et hauteur), ou visez la même marque depuis une autre photo.</translation>
    </message>
    <message>
      <source>Milestone {0}, at {1:.0f} m: {2}</source>
      <translation>Jalon {0}, à {1:.0f} m : {2}</translation>
    </message>
    <message>
      <source>The orthophotograph is not available.</source>
      <translation>Orthophoto indisponible.</translation>
    </message>
    <message>
      <source>The yellow cross shows where the picture puts point A: click on the map where it really is.</source>
      <translation>La croix jaune montre où la photo place le point A : cliquez sur la carte sa vraie position.</translation>
    </message>
    <message>
      <source>accepted without a landmark</source>
      <translation>accepté sans repère</translation>
    </message>
    <message>
      <source>advised after a turn</source>
      <translation>conseillé après un virage</translation>
    </message>
    <message>
      <source>another sequence</source>
      <translation>autre parcours</translation>
    </message>
    <message>
      <source>landmark set, shift {0:.1f} m</source>
      <translation>repère posé, décalage {0:.1f} m</translation>
    </message>
    <message>
      <source>set by the neighbouring landmarks</source>
      <translation>calé par les repères voisins</translation>
    </message>
    <message>
      <source>to be checked</source>
      <translation>à vérifier</translation>
    </message>
    <message>
      <source>to do</source>
      <translation>à faire</translation>
    </message>
    <message>
      <source>{0:.0f} m out of {1:.0f} m</source>
      <translation>{0:.0f} m sur {1:.0f} m</translation>
    </message>
    <message>
      <source>{0} landmarks, shift {1:.1f} m</source>
      <translation>{0} repères, décalage {1:.1f} m</translation>
    </message>
    <message>
      <source>{0} picture(s): {1:.0f} % between two landmarks, {2:.0f} % from one side only, {3:.0f} % not fixed.</source>
      <translation>{0} photo(s) : {1:.0f} % encadrées par deux repères, {2:.0f} % prolongées d'un seul côté, {3:.0f} % non recalées.</translation>
    </message>
    <message>
      <source>{0} set, shift {1:.1f} m</source>
      <translation>{0} posé, décalage {1:.1f} m</translation>
    </message>
</context>
<context>
    <name>FieldTable</name>
    <message>
        <source>Add a field</source>
        <translation>Ajouter un champ</translation>
    </message>
    <message>
        <source>Remove the field</source>
        <translation>Retirer le champ</translation>
    </message>
    <message>
        <source>Name</source>
        <translation>Nom</translation>
    </message>
    <message>
        <source>Label</source>
        <translation>Libellé</translation>
    </message>
    <message>
        <source>Type</source>
        <translation>Type</translation>
    </message>
    <message>
        <source>List</source>
        <translation>Liste</translation>
    </message>
    <message>
        <source>Required</source>
        <translation>Obligatoire</translation>
    </message>
</context>
<context>
    <name>ApplyPositionFixAlgorithm</name>
    <message>
      <source>These landmarks cannot be read.</source>
      <translation>Ces repères sont illisibles.</translation>
    </message>
    <message>
        <source>Only this campaign</source>
        <translation>Seulement cette campagne</translation>
    </message>
    <message>
        <source>Landmarks, instead of those of the GeoPackage</source>
        <translation>Repères, à la place de ceux du GeoPackage</translation>
    </message>
    <message>
        <source>Keep only the objects moved</source>
        <translation>Ne garder que les objets déplacés</translation>
    </message>
    <message>
        <source>Objects without kept aims</source>
        <translation>Objets sans visées conservées</translation>
    </message>
    <message>
        <source>Say which campaign these landmarks belong to.</source>
        <translation>Dites à quelle campagne appartiennent ces repères.</translation>
    </message>
    <message>
        <source>Give the capture GeoPackage, or the landmarks.</source>
        <translation>Indiquez le GeoPackage de saisie, ou les repères.</translation>
    </message>
    <message>
        <source>Moves captured objects by the position fix measured on landmarks for their campaign, kept in the table of campaigns of a capture GeoPackage. Uses the 'campagne' and 'visees' fields. The input layer is not changed; running it again on its result changes nothing. It can be run long after the capture; the fields 'recalage' and 'recalage_m' then say what was done.</source>
        <translation>Déplace les objets saisis du recalage mesuré sur des repères pour leur campagne, gardé dans la table des campagnes d'un GeoPackage de saisie. Utilise les champs « campagne » et « visees ». La couche en entrée n'est pas modifiée ; relancer le traitement sur son résultat ne change rien. Il peut être lancé longtemps après la saisie ; les champs « recalage » et « recalage_m » disent alors ce qui a été fait.</translation>
    </message>
    <message>
        <source>Move objects by the position fix of their campaign</source>
        <translation>Déplacer les objets selon le recalage de leur campagne</translation>
    </message>
    <message>
        <source>Moves captured objects by the position fix measured on landmarks for their campaign, kept in the table of campaigns of a capture GeoPackage. Uses the 'campagne' and 'visees' fields. The input layer is not changed; running it again on its result changes nothing.</source>
        <translation>Déplace les objets saisis selon le recalage mesuré sur des repères pour leur campagne, conservé dans la table des campagnes d'un GeoPackage de saisie. Utilise les champs « campagne » et « visees ». La couche d'entrée n'est pas modifiée ; relancer le traitement sur son résultat ne change rien.</translation>
    </message>
    <message>
        <source>Objects</source>
        <translation>Objets</translation>
    </message>
    <message>
        <source>Capture GeoPackage holding the table of campaigns</source>
        <translation>GeoPackage de saisie contenant la table des campagnes</translation>
    </message>
    <message>
        <source>Moved objects</source>
        <translation>Objets déplacés</translation>
    </message>
    <message>
        <source>Objects moved</source>
        <translation>Nombre d'objets déplacés</translation>
    </message>
    <message>
        <source>{} object(s) moved.</source>
        <translation>{} objet(s) déplacé(s).</translation>
    </message>
    <message>
        <source>The layer has no field '{}'.</source>
        <translation>La couche n'a pas de champ « {} ».</translation>
    </message>
    <message>
      <source>Campaign {}: its landmarks cannot be read, its objects are left as they are.</source>
      <translation>Campagne {} : ses repères sont illisibles, ses objets sont laissés tels quels.</translation>
    </message>
    <message>
      <source>Moves captured objects by the position fix measured on landmarks for their campaign, kept in the table of campaigns of a capture GeoPackage. Uses the &apos;campagne&apos; and &apos;visees&apos; fields. The input layer is not changed; running it again on its result changes nothing. A geometry retouched by hand since its aims is left as it is. It can be run long after the capture; the fields &apos;recalage&apos; and &apos;recalage_m&apos; then say what was done.</source>
      <translation>Déplace les objets saisis selon le recalage mesuré sur les repères de leur campagne, conservé dans la table des campagnes d’un GeoPackage de saisie. Utilise les champs « campagne » et « visees ». La couche d’entrée n’est pas modifiée ; relancer sur le résultat ne change rien. Une géométrie retouchée à la main depuis ses visées est laissée telle quelle. Peut se lancer longtemps après la saisie ; les champs « recalage » et « recalage_m » disent alors ce qui a été fait.</translation>
    </message>
    <message>
      <source>Objects retouched by hand, left as they are</source>
      <translation>Objets retouchés à la main, laissés tels quels</translation>
    </message>
    <message>
      <source>{} object(s) retouched by hand, left as they are.</source>
      <translation>{} objet(s) retouché(s) à la main, laissé(s) tel(s) quel(s).</translation>
    </message>
</context>
<context>
    <name>ComparePositionsAlgorithm</name>
    <message>
        <source>Compare positions with reference points</source>
        <translation>Comparer des positions à des points de référence</translation>
    </message>
    <message>
        <source>Draws a line from each object to its reference point and gives the gaps: median, largest, shift shared by all (which a position fix removes) and scatter left once it is removed. Pairs are made by the field given, present in both layers, else by the nearest points.</source>
        <translation>Trace un segment de chaque objet à son point de référence et donne les écarts : médiane, maximum, décalage commun à tous (qu'un recalage supprime) et dispersion restante une fois ce décalage retiré. L'appariement se fait par le champ indiqué, présent dans les deux couches, sinon au plus proche.</translation>
    </message>
    <message>
        <source>Objects</source>
        <translation>Objets</translation>
    </message>
    <message>
        <source>Reference points</source>
        <translation>Points de référence</translation>
    </message>
    <message>
        <source>Field pairing the two layers (empty: nearest)</source>
        <translation>Champ d’appariement des deux couches (vide : au plus proche)</translation>
    </message>
    <message>
        <source>Furthest a pair may stand apart (m)</source>
        <translation>Distance maximale entre deux points appariés (m)</translation>
    </message>
    <message>
        <source>Gaps</source>
        <translation>Écarts</translation>
    </message>
    <message>
        <source>There is no reference point.</source>
        <translation>Il n'y a aucun point de référence.</translation>
    </message>
    <message>
        <source>{0} pair(s). Median gap {1:.2f} m, largest {2:.2f} m. Shared shift {3:+.2f} m east, {4:+.2f} m north; scatter left {5:.2f} m.</source>
        <translation>{0} paire(s). Écart médian {1:.2f} m, maximum {2:.2f} m. Décalage commun {3:+.2f} m vers l'est, {4:+.2f} m vers le nord ; dispersion restante {5:.2f} m.</translation>
    </message>
    <message>
        <source>{} object(s) without a reference point.</source>
        <translation>{} objet(s) sans point de référence.</translation>
    </message>
    <message>
        <source>The layer has no field '{}'.</source>
        <translation>La couche n'a pas de champ « {} ».</translation>
    </message>
</context>
<context>
    <name>CheckPositionFixAlgorithm</name>
    <message>
      <source>This GeoPackage cannot be read: {}</source>
      <translation>Ce GeoPackage est illisible : {}</translation>
    </message>
    <message>
      <source>These landmarks cannot be read.</source>
      <translation>Ces repères sont illisibles.</translation>
    </message>
    <message>
        <source>Check the position fix of a campaign</source>
        <translation>Contrôler le recalage d'une campagne</translation>
    </message>
    <message>
        <source>Leaves out each place where landmarks were measured in turn and finds its shift again from the others: the gap says how good the fix is between the landmarks. It takes landmarks in three places. The output is one point per place, to see what is covered.</source>
        <translation>Écarte à tour de rôle chaque endroit où des repères ont été mesurés et retrouve son décalage par les autres : l'écart dit ce que vaut le recalage entre les repères. Il faut des repères à trois endroits. La sortie donne un point par endroit, pour voir ce qui est couvert.</translation>
    </message>
    <message>
        <source>Capture GeoPackage holding the table of campaigns</source>
        <translation>GeoPackage de saisie contenant la table des campagnes</translation>
    </message>
    <message>
        <source>Campaign</source>
        <translation>Campagne</translation>
    </message>
    <message>
        <source>Landmarks, instead of those of the GeoPackage</source>
        <translation>Repères, à la place de ceux du GeoPackage</translation>
    </message>
    <message>
        <source>Places of the landmarks</source>
        <translation>Endroits des repères</translation>
    </message>
    <message>
        <source>Places measured</source>
        <translation>Endroits mesurés</translation>
    </message>
    <message>
        <source>Places checked</source>
        <translation>Endroits contrôlés</translation>
    </message>
    <message>
        <source>Median gap (m)</source>
        <translation>Écart médian (m)</translation>
    </message>
    <message>
        <source>Largest gap (m)</source>
        <translation>Plus grand écart (m)</translation>
    </message>
    <message>
        <source>Give the landmarks, or the GeoPackage and the campaign.</source>
        <translation>Indiquez les repères, ou le GeoPackage et la campagne.</translation>
    </message>
    <message>
        <source>Median gap {0:.2f} m, largest {1:.2f} m.</source>
        <translation>Écart médian {0:.2f} m, plus grand {1:.2f} m.</translation>
    </message>
</context>
<context>
    <name>TerrainAltitudeAlgorithm</name>
    <message>
        <source>Add terrain altitude (IGN)</source>
        <translation>Ajouter l’altitude du terrain (IGN)</translation>
    </message>
    <message>
        <source>Adds the altitude of the ground under each point, from the LiDAR HD terrain model, else from the RGE ALTI (Géoplateforme, France only). The position of each point is sent to data.geopf.fr.</source>
        <translation>Ajoute l’altitude du sol sous chaque point, d’après le modèle de terrain LiDAR HD, sinon le RGE ALTI (Géoplateforme, France seulement). La position de chaque point est envoyée à data.geopf.fr.</translation>
    </message>
    <message>
        <source>Points</source>
        <translation>Points</translation>
    </message>
    <message>
        <source>Points with their altitude</source>
        <translation>Points avec leur altitude</translation>
    </message>
    <message>
        <source>The IGN altimetry service does not answer: {}</source>
        <translation>Le service d’altimétrie IGN ne répond pas : {}</translation>
    </message>
</context>
  <context>
    <name>ObjectsFlow</name>
    <message>
      <source>Click the foot of the object on the ground, then its top.</source>
      <translation>Cliquez le pied de l'objet, au sol, puis son sommet.</translation>
    </message>
    <message>
      <source>Framed in one picture only: look for it in the picture on the right for your second click.</source>
      <translation>Encadré sur une seule photo : retrouvez-le sur la photo de droite pour le second clic.</translation>
    </message>
    <message>
      <source>Choose its type.</source>
      <translation>Choisissez son type.</translation>
    </message>
    <message>
      <source>Click each point of the object on the ground.</source>
      <translation>Cliquez chaque point de l'objet, au sol.</translation>
    </message>
    <message>
      <source>framed on {} pictures</source>
      <translation>encadré sur {} photos</translation>
    </message>
    <message>
      <source>framed on 1 picture</source>
      <translation>encadré sur 1 photo</translation>
    </message>
    <message>
      <source>Click the foot of the object, on the ground.</source>
      <translation>Cliquez le pied de l'objet, au sol.</translation>
    </message>
    <message>
      <source>Position updated, from {} pictures.</source>
      <translation>Position mise à jour, sur {} photos.</translation>
    </message>
    <message>
      <source>Set aside until the next load: no GeoPackage keeps it.</source>
      <translation>Écarté jusqu'au prochain chargement : aucun GeoPackage ne le garde.</translation>
    </message>
    <message>
      <source>Click the same object in the picture, along the orange band.</source>
      <translation>Cliquez le même objet sur la photo, le long de la bande orange.</translation>
    </message>
    <message>
      <source>Why is it set aside?</source>
      <translation>Pourquoi l'écarter ?</translation>
    </message>
    <message>
      <source>Load the annotations of the area shown on the map.</source>
      <translation>Chargez les annotations de la zone affichée sur la carte.</translation>
    </message>
    <message>
      <source>Set aside: it will not be proposed again.</source>
      <translation>Écarté : il ne sera plus proposé.</translation>
    </message>
    <message>
      <source>Check what will be recorded, then answer.</source>
      <translation>Vérifiez ce qui sera enregistré, puis répondez.</translation>
    </message>
    <message>
      <source>New object: click it in a picture, then in another one.</source>
      <translation>Nouvel objet : cliquez-le dans une photo, puis dans une autre.</translation>
    </message>
    <message>
      <source>Click on the map to open a picture, then click the object.</source>
      <translation>Cliquez sur la carte pour ouvrir une photo, puis cliquez l'objet.</translation>
    </message>
    <message>
      <source>New object: the objects found are waiting.</source>
      <translation>Nouvel objet en saisie : les objets repérés attendent.</translation>
    </message>
    <message>
      <source>Camera height not calibrated</source>
      <translation>Hauteur de caméra non étalonnée</translation>
    </message>
    <message>
      <source>Position not fixed (optional)</source>
      <translation>Position non recalée (facultatif)</translation>
    </message>
    <message>
      <source>Road sign, no code yet</source>
      <translation>Panneau, sans code pour l'instant</translation>
    </message>
    <message>
      <source>{} codes computed since were added to signs already captured: save the layer.</source>
      <translation>{} codes calculés depuis ont été ajoutés à des panneaux déjà saisis : enregistrez la couche.</translation>
    </message>
    <message>
      <source>Some signs have no code yet: Panoramax computes them later. Record them as they are, a search in a day or two adds the codes.</source>
      <translation>Des panneaux n'ont pas encore de code : Panoramax les calcule plus tard. Saisissez-les tels quels, une recherche dans un jour ou deux ajoutera les codes.</translation>
    </message>
    <message>
      <source>No code yet: validate without it, a later search adds it, or choose it now.</source>
      <translation>Pas encore de code : validez sans, une prochaine recherche l'ajoutera, ou choisissez-le maintenant.</translation>
    </message>
    <message>
      <source>No code: choose it if you know it.</source>
      <translation>Pas de code : choisissez-le si vous le connaissez.</translation>
    </message>
    <message>
      <source>Sign, no code yet</source>
      <translation>Panneau, code à venir</translation>
    </message>
    <message>
      <source>Signs without a code</source>
      <translation>Panneaux sans code</translation>
    </message>
    <message>
      <source>Proposal dismissed.</source>
      <translation>Proposition écartée.</translation>
    </message>
    <message>
      <source>{} added</source>
      <translation>{} ajouté</translation>
    </message>
    <message>
      <source>{} dismissed</source>
      <translation>{} écarté</translation>
    </message>
    <message>
      <source>Proposal brought back.</source>
      <translation>Proposition rétablie.</translation>
    </message>
    <message>
      <source>Object captured.</source>
      <translation>Objet saisi.</translation>
    </message>
    <message>
      <source>The search failed: check the network and the Panoramax2Vector log of QGIS.</source>
      <translation>La recherche a échoué : vérifiez le réseau et le journal Panoramax2Vector de QGIS.</translation>
    </message>
    <message>
      <source>{0} objects found in {1} pictures.</source>
      <translation>{0} objets repérés dans {1} photos.</translation>
    </message>
    <message>
      <source>Nothing is boxed here, or not in enough pictures.</source>
      <translation>Aucun objet encadré ici, ou pas sur assez de photos.</translation>
    </message>
    <message>
      <source>Choose its type in your layers.</source>
      <translation>Choisissez son type dans vos couches.</translation>
    </message>
    <message>
      <source>A line or a surface: trace it, point after point.</source>
      <translation>Une ligne ou une surface : tracez-la point après point.</translation>
    </message>
    <message>
      <source>Not placed</source>
      <translation>Non placé</translation>
    </message>
    <message>
      <source>Second aim taken: the position is updated.</source>
      <translation>Deuxième visée prise : la position est mise à jour.</translation>
    </message>
    <message>
      <source>Sign {}</source>
      <translation>Panneau {}</translation>
    </message>
    <message>
      <source>Finish or cancel the object in progress first.</source>
      <translation>Terminez ou annulez d'abord l'objet en cours.</translation>
    </message>
    <message>
      <source>Say first what you survey, then add the object.</source>
      <translation>Dites d'abord ce que vous relevez, puis ajoutez l'objet.</translation>
    </message>
    <message>
      <source>Framed in one picture only: click the same object in the picture on the right to place it.</source>
      <translation>Encadré sur une seule photo : cliquez le même objet dans la photo de droite pour le placer.</translation>
    </message>
    <message>
      <source>The layer has been saved since: remove the object there.</source>
      <translation>La couche a été enregistrée depuis : supprimez-y l'objet.</translation>
    </message>
    <message>
      <source>The picture cannot be read: try again in a moment.</source>
      <translation>La photo ne peut pas être lue : réessayez dans un instant.</translation>
    </message>
    <message>
      <source>The map shows {0:.1f} km: zoom in, {1:.1f} km at most.</source>
      <translation>La carte montre {0:.1f} km : zoomez, {1:.1f} km au plus.</translation>
    </message>
    <message>
      <source>{} already captured.</source>
      <translation>{} déjà saisis.</translation>
    </message>
    <message>
      <source>{} boxes of other things left aside.</source>
      <translation>{} cadres d'autres choses laissés de côté.</translation>
    </message>
    <message>
      <source>One picture only. Click the same object in the picture on the right, along the orange band, or keep its position on the ground.</source>
      <translation>Une seule photo. Cliquez le même objet dans la photo de droite, le long de la bande orange, ou gardez sa position au sol.</translation>
    </message>
    <message>
      <source>1 aim, {}</source>
      <translation>1 visée, {}</translation>
    </message>
    <message>
      <source>Object {0} of {1} is waiting: finish or cancel the current one.</source>
      <translation>L'objet {0} sur {1} attend : terminez ou annulez celui en cours.</translation>
    </message>
    <message>
      <source>plate: {}</source>
      <translation>plaquette : {}</translation>
    </message>
    <message>
      <source>(detected {})</source>
      <translation>(détecté {})</translation>
    </message>
    <message>
      <source>Position to check, {}</source>
      <translation>Position à vérifier, {}</translation>
    </message>
    <message>
      <source>{0} aims, {1}</source>
      <translation>{0} visées, {1}</translation>
    </message>
  </context>
  <context>
    <name>ObjectsPage</name>
    <message>
      <source>Click foot and top · Enter</source>
      <translation>Cliquer pied et sommet · Entrée</translation>
    </message>
    <message>
      <source>Click it on the ground · Enter</source>
      <translation>Saisir au sol · Entrée</translation>
    </message>
    <message>
      <source>Then click it in the pictures: it is recorded where you click, with the attributes of the panel.</source>
      <translation>Cliquez-le ensuite dans les photos : il est enregistré là où vous cliquez, avec les attributs du volet.</translation>
    </message>
    <message>
      <source>Set aside ({}): bring them back</source>
      <translation>Écartés ({}) : les revoir</translation>
    </message>
    <message>
      <source>Object {0} of {1}</source>
      <translation>Objet {0} sur {1}</translation>
    </message>
    <message>
      <source>Annotated by hand in the pictures</source>
      <translation>Annoté à la main dans les photos</translation>
    </message>
    <message>
      <source>Detected by Panoramax</source>
      <translation>Détecté par Panoramax</translation>
    </message>
    <message>
      <source>Load the annotations</source>
      <translation>Charger les annotations</translation>
    </message>
    <message>
      <source>Reload the annotations</source>
      <translation>Recharger les annotations</translation>
    </message>
    <message>
      <source>Already recorded</source>
      <translation>Déjà relevé</translation>
    </message>
    <message>
      <source>False detection</source>
      <translation>Fausse détection</translation>
    </message>
    <message>
      <source>No longer there</source>
      <translation>N'existe plus</translation>
    </message>
    <message>
      <source>Cancel</source>
      <translation>Annuler</translation>
    </message>
    <message>
      <source>Add it to the layer with the attributes of the panel</source>
      <translation>L'ajoute à la couche avec les attributs du volet</translation>
    </message>
    <message>
      <source>Click the object on one more picture to place it better.</source>
      <translation>Cliquer l'objet sur une photo de plus pour mieux le placer.</translation>
    </message>
    <message>
      <source>Add it, and go on in the form of the layer: height, checks...</source>
      <translation>Ajoute l'objet et poursuit dans la fiche de la couche : hauteur, contrôles...</translation>
    </message>
    <message>
      <source>Open the full form</source>
      <translation>Ouvrir la fiche complète</translation>
    </message>
    <message>
      <source>Next object (right arrow)</source>
      <translation>Objet suivant (flèche droite)</translation>
    </message>
    <message>
      <source>Previous object (left arrow)</source>
      <translation>Objet précédent (flèche gauche)</translation>
    </message>
    <message>
      <source>Road signs detected by Panoramax and objects boxed by hand in the pictures of the area shown on the map, to check one after the other.</source>
      <translation>Les panneaux détectés par Panoramax et les objets encadrés à la main dans les photos de la zone affichée, à vérifier l'un après l'autre.</translation>
    </message>
    <message>
      <source>Click on a {} picture</source>
      <translation>Cliquer sur une {} photo</translation>
    </message>
    <message>
      <source>{}th</source>
      <translation>{}e</translation>
    </message>
    <message>
      <source>{}rd</source>
      <translation>{}e</translation>
    </message>
    <message>
      <source>{}nd</source>
      <translation>{}e</translation>
    </message>
    <message>
      <source>New object</source>
      <translation>Nouvel objet</translation>
    </message>
    <message>
      <source>Anything you see, framed or not: click it in a picture, then in another one, and say what it is.</source>
      <translation>Tout ce que vous voyez, encadré ou non : cliquez-le dans une photo, puis dans une autre, et dites ce que c'est.</translation>
    </message>
    <message>
      <source>Back to the objects found</source>
      <translation>Revenir aux objets repérés</translation>
    </message>
    <message>
      <source>Find the objects of the pictures</source>
      <translation>Chercher les objets des photos</translation>
    </message>
    <message>
      <source>Road signs and street furniture boxed in the pictures of the area shown on the map, to check one after the other.</source>
      <translation>Panneaux et mobiliers encadrés dans les photos de la zone affichée par la carte, à vérifier un à un.</translation>
    </message>
    <message>
      <source>3 pictures at least</source>
      <translation>3 photos au moins</translation>
    </message>
    <message>
      <source>Only the detected signs seen in at least 3 pictures</source>
      <translation>Seulement les panneaux détectés vus sur au moins 3 photos</translation>
    </message>
    <message>
      <source>List</source>
      <translation>Liste</translation>
    </message>
    <message>
      <source>Calibrate the height</source>
      <translation>Étalonner la hauteur</translation>
    </message>
    <message>
      <source>Fix the position</source>
      <translation>Recaler la position</translation>
    </message>
    <message>
      <source>Choose the code</source>
      <translation>Choisissez le code</translation>
    </message>
    <message>
      <source>The detection does not always see the plate under a sign.</source>
      <translation>La détection ne voit pas toujours la plaquette sous un panneau.</translation>
    </message>
    <message>
      <source>Choose the type</source>
      <translation>Choisissez le type</translation>
    </message>
    <message>
      <source>Validate · Enter</source>
      <translation>Valider · Entrée</translation>
    </message>
    <message>
      <source>Add it to the layer</source>
      <translation>L'ajouter à la couche</translation>
    </message>
    <message>
      <source>Dismiss · X</source>
      <translation>Écarter · X</translation>
    </message>
    <message>
      <source>Nothing to record there</source>
      <translation>Rien à relever là</translation>
    </message>
    <message>
      <source>Pass · →</source>
      <translation>Passer · →</translation>
    </message>
    <message>
      <source>Decide later, the left arrow comes back</source>
      <translation>Décider plus tard, la flèche gauche y revient</translation>
    </message>
    <message>
      <source>Complete the form</source>
      <translation>Compléter la fiche</translation>
    </message>
    <message>
      <source>Capture it and describe its material, condition...</source>
      <translation>Le saisir et décrire son matériau, son état...</translation>
    </message>
    <message>
      <source>Back to the object</source>
      <translation>Revenir à l'objet</translation>
    </message>
    <message>
      <source>The picture on screen does not show it: show its pictures.</source>
      <translation>La photo à l'écran ne le montre pas : afficher les siennes.</translation>
    </message>
    <message>
      <source>Undo · Ctrl+Z</source>
      <translation>Annuler · Ctrl+Z</translation>
    </message>
    <message>
      <source>Later</source>
      <translation>Plus tard</translation>
    </message>
    <message>
      <source>Code</source>
      <translation>Code</translation>
    </message>
    <message>
      <source>Plate</source>
      <translation>Plaquette</translation>
    </message>
    <message>
      <source>Speed hump</source>
      <translation>Ralentisseur</translation>
    </message>
    <message>
      <source>Distance</source>
      <translation>Distance</translation>
    </message>
    <message>
      <source>Reminder</source>
      <translation>Rappel</translation>
    </message>
    <message>
      <source>Except residents</source>
      <translation>Sauf riverains</translation>
    </message>
    <message>
      <source>Type</source>
      <translation>Type</translation>
    </message>
    <message>
      <source>Object</source>
      <translation>Objet</translation>
    </message>
    <message>
      <source>Pictures</source>
      <translation>Photos</translation>
    </message>
    <message>
      <source>Taken</source>
      <translation>Prise de vue</translation>
    </message>
    <message>
      <source>Searching...</source>
      <translation>Recherche en cours...</translation>
    </message>
    <message>
      <source>Trace · Enter</source>
      <translation>Tracer · Entrée</translation>
    </message>
    <message>
      <source>See this picture in large</source>
      <translation>Voir cette photo en grand</translation>
    </message>
    <message>
      <source>All types ({})</source>
      <translation>Tous les types ({})</translation>
    </message>
    <message>
      <source>{0} of {1}</source>
      <translation>{0} sur {1}</translation>
    </message>
  </context>
  <context>
    <name>DetectObjectsAlgorithm</name>
    <message>
      <source>Propose objects from Panoramax annotations</source>
      <translation>Proposer des objets à partir des annotations Panoramax</translation>
    </message>
    <message>
      <source>Reads the boxes published with the pictures of an area, road signs detected by the instance and objects framed by the contributors with whatever tags they chose, and crosses the aims of several pictures to place each object. Nothing is detected on this computer. The result is a list of proposals to check: an object hidden, unread or seen too few times is missing, and positions carry the error of the shooting positions. An object framed in one picture only is placed by its foot, approximately. Give a capture GeoPackage to use the camera height, heading correction and position fix of its campaigns.</source>
      <translation>Lit les cadres publiés avec les photos d'une zone, panneaux détectés par l'instance et objets encadrés par les contributeurs avec les tags de leur choix, et croise les visées de plusieurs photos pour placer chaque objet. Rien n'est détecté sur cet ordinateur. Le résultat est une liste de propositions à vérifier : un objet masqué, non lu ou vu trop peu de fois manque, et les positions portent l'erreur des positions de prise de vue. Un objet encadré sur une seule photo est placé par son pied, de façon approchée. Indiquez un GeoPackage de saisie pour utiliser la hauteur de caméra, la correction de cap et le recalage de ses campagnes.</translation>
    </message>
    <message>
      <source>Area</source>
      <translation>Zone</translation>
    </message>
    <message>
      <source>Panoramax instance</source>
      <translation>Instance Panoramax</translation>
    </message>
    <message>
      <source>Capture GeoPackage, for the settings of its campaigns</source>
      <translation>GeoPackage de saisie, pour les réglages de ses campagnes</translation>
    </message>
    <message>
      <source>Camera height, when the campaign has none (m)</source>
      <translation>Hauteur de caméra, quand la campagne n'en a pas (m)</translation>
    </message>
    <message>
      <source>Pictures which must agree on a detected object</source>
      <translation>Photos devant concorder pour un objet détecté</translation>
    </message>
    <message>
      <source>Lowest confidence of a detection (0 to 1)</source>
      <translation>Confiance minimale d'une détection (0 à 1)</translation>
    </message>
    <message>
      <source>Objects to leave aside (osm|key=value;osm|key=*)</source>
      <translation>Objets à laisser de côté (osm|clé=valeur;osm|clé=*)</translation>
    </message>
    <message>
      <source>Proposed objects</source>
      <translation>Objets proposés</translation>
    </message>
    <message>
      <source>Pictures read</source>
      <translation>Photos lues</translation>
    </message>
    <message>
      <source>Boxes used</source>
      <translation>Cadres utilisés</translation>
    </message>
    <message>
      <source>Boxes left aside</source>
      <translation>Cadres laissés de côté</translation>
    </message>
    <message>
      <source>Road signs without a code</source>
      <translation>Panneaux sans code</translation>
    </message>
    <message>
      <source>Too many pictures at one place: some were not read.</source>
      <translation>Trop de photos au même endroit : certaines n'ont pas été lues.</translation>
    </message>
    <message>
      <source>The area is empty.</source>
      <translation>La zone est vide.</translation>
    </message>
    <message>
      <source>{} pictures read.</source>
      <translation>{} photos lues.</translation>
    </message>
    <message>
      <source>{} boxes of objects.</source>
      <translation>{} cadres d'objets.</translation>
    </message>
    <message>
      <source>{} objects proposed.</source>
      <translation>{} objets proposés.</translation>
    </message>
    <message>
      <source>The area is {:.1f} km wide: zoom in, {:.1f} km at most.</source>
      <translation>La zone fait {:.1f} km de large : zoomez, {:.1f} km au plus.</translation>
    </message>
    <message>
      <source>{} pictures could not be read.</source>
      <translation>{} photos n'ont pas pu être lues.</translation>
    </message>
    <message>
        <source>{} pictures have a calibration tag which was left aside: unreadable, or of another version.</source>
        <translation>{} photos portent un tag de calibration écarté : illisible, ou d’une autre version.</translation>
    </message>
    <message>
      <source>Campaign {}: its landmarks cannot be read, its position fix is not applied.</source>
      <translation>Campagne {} : ses repères sont illisibles, son recalage n'est pas appliqué.</translation>
    </message>
  </context>
  <context>
    <name>PointsList</name>
    <message>
      <source>Point {0} · {1} click out of 2</source>
      <translation>Point {0} · {1} clic sur 2</translation>
    </message>
    <message>
      <source>Point {0} · {1}, ± {2:.1f} m</source>
      <translation>Point {0} · {1}, ± {2:.1f} m</translation>
    </message>
    <message>
      <source>seen on {} pictures</source>
      <translation>vu sur {} photos</translation>
    </message>
    <message>
      <source>seen on 1 picture</source>
      <translation>vu sur 1 photo</translation>
    </message>
    <message>
      <source>Click on a {} picture</source>
      <translation>Cliquer sur une {} photo</translation>
    </message>
    <message>
      <source>{}th</source>
      <translation>{}e</translation>
    </message>
    <message>
      <source>{}rd</source>
      <translation>{}e</translation>
    </message>
    <message>
      <source>{}nd</source>
      <translation>{}e</translation>
    </message>
  </context>
  <context>
    <name>CompleteSurfacesAlgorithm</name>
    <message>
      <source>The input layer must hold surfaces.</source>
      <translation>La couche en entrée doit contenir des surfaces.</translation>
    </message>
    <message>
      <source>{} surface(s) closed.</source>
      <translation>{} surface(s) fermée(s).</translation>
    </message>
    <message>
      <source>{}: the three corners are on a line.</source>
      <translation>{} : les trois coins sont alignés.</translation>
    </message>
    <message>
      <source>Closed surfaces</source>
      <translation>Surfaces fermées</translation>
    </message>
    <message>
      <source>Parallelogram</source>
      <translation>Parallélogramme</translation>
    </message>
    <message>
      <source>Rectangle</source>
      <translation>Rectangle</translation>
    </message>
    <message>
      <source>Shape</source>
      <translation>Forme</translation>
    </message>
    <message>
      <source>Surfaces</source>
      <translation>Surfaces</translation>
    </message>
    <message>
      <source>Adds the fourth corner of the polygons which have three, as a rectangle (right angles, the first side is kept) or as a parallelogram. Other polygons are copied as they are. The input layer is not changed.</source>
      <translation>Ajoute le quatrième coin des polygones qui en ont trois, en rectangle (angles droits, le premier côté est conservé) ou en parallélogramme. Les autres polygones sont recopiés tels quels. La couche d'entrée n'est pas modifiée.</translation>
    </message>
    <message>
      <source>Close surfaces from three corners</source>
      <translation>Fermer les surfaces à partir de trois coins</translation>
    </message>
  </context>
  <context>
    <name>PerCamera</name>
    <message>
      <source>height {:.2f} m</source>
      <translation>hauteur {:.2f} m</translation>
    </message>
    <message>
      <source>heading {:+.1f}°</source>
      <translation>cap {:+.1f}°</translation>
    </message>
    <message>
      <source>lens {}</source>
      <translation>objectif {}</translation>
    </message>
    <message>
      <source>position fix {:.2f} m</source>
      <translation>recalage {:.2f} m</translation>
    </message>
    <message>
      <source>no position fix</source>
      <translation>sans recalage</translation>
    </message>
  </context>
  <context>
    <name>CampaignFlow</name>
    <message>
      <source>Open a picture first.</source>
      <translation>Ouvrez d’abord une photo.</translation>
    </message>
    <message>
      <source>No model recognised</source>
      <translation>Aucun modèle reconnu</translation>
    </message>
    <message>
      <source>unknown</source>
      <translation>inconnu</translation>
    </message>
    <message>
      <source>tag</source>
      <translation>publié</translation>
    </message>
    <message>
      <source>no landmark</source>
      <translation>aucun repère</translation>
    </message>
    <message>
      <source>to do</source>
      <translation>à faire</translation>
    </message>
    <message>
      <source>These values are kept on this computer only: the objects are not going to a GeoPackage made for campaigns.</source>
      <translation>Ces valeurs ne sont gardées que sur cet ordinateur : les objets ne vont pas dans un GeoPackage prévu pour les campagnes.</translation>
    </message>
    <message>
      <source>First say which lens took these pictures (Capture tab): the measure depends on it.</source>
      <translation>Dites d’abord quel objectif a pris ces photos (onglet Saisie) : la mesure en dépend.</translation>
    </message>
    <message>
      <source>Trace other edges, long and in other directions, zoomed in: it gets surer with each.</source>
      <translation>Tracez d’autres arêtes, longues et dans d’autres directions, en zoomant : la mesure est plus sûre à chacune.</translation>
    </message>
    <message>
      <source>Without a lens model the measure is approximate.</source>
      <translation>Sans modèle d’objectif, la mesure est approximative.</translation>
    </message>
    <message>
      <source>Another edge checks it.</source>
      <translation>Une autre arête la contrôle.</translation>
    </message>
    <message>
      <source>Stretched: read with a warp. The values typed below would describe its camera before stretching.</source>
      <translation>Étirée : lue avec un warp. Les valeurs saisies ci-dessous décriraient sa caméra avant étirement.</translation>
    </message>
    <message>
      <source>Stretched, without what straightens it: import the warp.json of the recording. Until then it is read without correction, and the objects say so.</source>
      <translation>Étirée, sans de quoi la redresser : importez le warp.json de la prise de vue. D’ici là elle est lue sans correction, et les objets le disent.</translation>
    </message>
    <message>
      <source>A stretched picture needs its warp.json first: the values typed only describe the camera before stretching.</source>
      <translation>Une photo étirée demande d’abord son warp.json : les valeurs saisies ne décrivent que la caméra avant étirement.</translation>
    </message>
    <message>
      <source>typed</source>
      <translation>saisi</translation>
    </message>
    <message>
      <source>Values of an OpenSfM camera, the lengths as parts of the largest side.</source>
      <translation>Valeurs d’une caméra OpenSfM, les longueurs en parts du plus grand côté.</translation>
    </message>
    <message>
      <source>360° picture: nothing to correct</source>
      <translation>Photo 360° : rien à corriger</translation>
    </message>
    <message>
      <source>A model is recognised, to be confirmed</source>
      <translation>Un modèle est reconnu, à confirmer</translation>
    </message>
    <message>
      <source>to confirm</source>
      <translation>à confirmer</translation>
    </message>
    <message>
      <source>local</source>
      <translation>local</translation>
    </message>
    <message>
      <source>Stretched picture, not corrected</source>
      <translation>Photo étirée, non corrigée</translation>
    </message>
    <message>
      <source>No correction chosen</source>
      <translation>Aucune correction choisie</translation>
    </message>
    <message>
      <source>pitch {0:.1f}°, roll {1:.1f}°</source>
      <translation>tangage {0:.1f}°, roulis {1:.1f}°</translation>
    </message>
    <message>
      <source>measured on this picture: {0}</source>
      <translation>mesuré sur cette photo : {0}</translation>
    </message>
    <message>
      <source>typed for this picture: {0}</source>
      <translation>saisi pour cette photo : {0}</translation>
    </message>
    <message>
      <source>nothing in the picture</source>
      <translation>rien dans la photo</translation>
    </message>
    <message>
      <source>declared, but not corrected (see Settings)</source>
      <translation>déclaré, mais non corrigé (voir Réglages)</translation>
    </message>
    <message>
      <source>ignored</source>
      <translation>ignoré</translation>
    </message>
    <message>
      <source>{0:.2f} m by default</source>
      <translation>{0:.2f} m par défaut</translation>
    </message>
    <message>
      <source>to measure</source>
      <translation>à mesurer</translation>
    </message>
    <message>
      <source>fixed RTK position</source>
      <translation>position RTK fixe</translation>
    </message>
    <message>
      <source>shift published with the pictures</source>
      <translation>décalage publié avec les photos</translation>
    </message>
    <message>
      <source>Values the picture declares.</source>
      <translation>Valeurs déclarées par la photo.</translation>
    </message>
    <message>
      <source>Nothing declared: measure or type them.</source>
      <translation>Rien de déclaré : mesurez-les ou saisissez-les.</translation>
    </message>
    <message>
      <source>Measured on the verticals of this picture.</source>
      <translation>Mesuré sur les verticales de cette photo.</translation>
    </message>
    <message>
      <source>Typed for this picture.</source>
      <translation>Saisi pour cette photo.</translation>
    </message>
    <message>
      <source>Stretched picture: import the warp.json of the recording first.</source>
      <translation>Photo étirée : importez d’abord le warp.json de la prise de vue.</translation>
    </message>
    <message>
      <source>Click the bottom of a vertical edge ({0}).</source>
      <translation>Cliquez le bas d’une arête verticale ({0}).</translation>
    </message>
    <message>
      <source>Click the top of the same edge ({0}).</source>
      <translation>Cliquez le haut de la même arête ({0}).</translation>
    </message>
    <message>
      <source>Pitch {0:.1f}°, roll {1:.1f}°, within about {2:.1f}°.</source>
      <translation>Tangage {0:.1f}°, roulis {1:.1f}°, à environ {2:.1f}° près.</translation>
    </message>
    <message>
      <source>Campaign: {0}</source>
      <translation>Campagne : {0}</translation>
    </message>
    <message>
      <source>These values are kept in the campaign data, with your vector data ({0}).</source>
      <translation>Ces valeurs sont conservées dans les données de campagne, avec vos données vectorielles ({0}).</translation>
    </message>
    <message>
      <source>Edge too short: take a longer one. {0}</source>
      <translation>Arête trop courte : prenez-en une plus longue. {0}</translation>
    </message>
    <message>
      <source>The two edges are too close to one another: take one far to the left or to the right of the first.</source>
      <translation>Les deux arêtes sont trop proches : prenez-en une bien à gauche ou à droite de la première.</translation>
    </message>
    <message>
      <source>Edge too short: take a longer one.</source>
      <translation>Arête trop courte : prenez-en une plus longue.</translation>
    </message>
    <message>
      <source>These edges would tilt the camera by more than 45°: one of them is not vertical.</source>
      <translation>Ces arêtes inclineraient la caméra de plus de 45° : l’une d’elles n’est pas verticale.</translation>
    </message>
    <message>
      <source>One edge disagrees by {0:.1f}°: is it really vertical?</source>
      <translation>Une arête s’écarte de {0:.1f}° : est-elle vraiment verticale ?</translation>
    </message>
    <message>
      <source>{0:.2f} m, given for this campaign</source>
      <translation>{0:.2f} m, donnée pour cette campagne</translation>
    </message>
    <message>
      <source>{0:.2f} m, from the pictures</source>
      <translation>{0:.2f} m, fournie par les photos</translation>
    </message>
    <message>
      <source>{0:.2f} m, from the pictures, not checked</source>
      <translation>{0:.2f} m, fournie par les photos, non vérifiée</translation>
    </message>
    <message>
      <source>{0:.2f} m, from the picture metadata</source>
      <translation>{0:.2f} m, tirée des métadonnées</translation>
    </message>
    <message>
      <source>{0:.2f} m, taken from another day</source>
      <translation>{0:.2f} m, reprise d’un autre jour</translation>
    </message>
    <message>
      <source>{0} landmark(s)</source>
      <translation>{0} repère(s)</translation>
    </message>
    <message>
      <source>These campaign attributes are kept on this computer only. Choose in the Capture tab a layer of a GeoPackage: they will go into one of its tables.</source>
      <translation>Ces attributs de campagne ne sont gardés que sur cet ordinateur. Choisissez dans l’onglet « Saisie » une couche d’un GeoPackage : ils iront dans une de ses tables.</translation>
    </message>
    <message>
      <source>These campaign attributes go into the table &apos;campagnes_photos&apos; of {0}. The data captured find them by their field &apos;campagne&apos;.</source>
      <translation>Ces attributs de campagne vont dans la table « campagnes_photos » de {0}. Les données saisies les retrouvent par leur attribut « campagne ».</translation>
    </message>
    <message>
      <source>These campaign attributes are kept on this computer only: the layer &apos;{0}&apos; has no field &apos;campagne&apos;.</source>
      <translation>Ces attributs de campagne ne sont gardés que sur cet ordinateur : la couche « {0} » n’a pas d’attribut « campagne ».</translation>
    </message>
  </context>
  <context>
    <name>CampaignPage</name>
    <message>
        <source>Follow the instance</source>
        <translation>Suivre l’instance</translation>
    </message>
    <message>
        <source>Forgets the tags kept with this campaign: only those the pictures carry on the instance are used.</source>
        <translation>Oublie les tags gardés avec cette campagne : seuls ceux que les photos portent sur l’instance sont utilisés.</translation>
    </message>
    <message>
        <source>Kept values used instead of missing tags, {0} picture(s): {1}</source>
        <translation>Valeurs gardées à la place de tags absents, {0} photo(s) : {1}</translation>
    </message>
    <message>
        <source>Publish the tags on Panoramax</source>
        <translation>Publier les tags sur Panoramax</translation>
    </message>
    <message>
      <source>Open a picture to see what is known of its campaign.</source>
      <translation>Ouvrez une photo pour voir ce que l’on sait de sa campagne.</translation>
    </message>
    <message>
      <source>What is known</source>
      <translation>Ce que l’on sait</translation>
    </message>
    <message>
      <source>Camera and height</source>
      <translation>Caméra et hauteur</translation>
    </message>
    <message>
      <source>Lens</source>
      <translation>Objectif</translation>
    </message>
    <message>
      <source>Pitch and roll</source>
      <translation>Tangage et roulis</translation>
    </message>
    <message>
      <source>Camera height</source>
      <translation>Hauteur de caméra</translation>
    </message>
    <message>
      <source>Shot position</source>
      <translation>Recalage</translation>
    </message>
    <message>
      <source>Pictures published with their calibration by StreetCam2Panoramax arrive with these lines filled.</source>
      <translation>Les photos publiées avec leur calibration par StreetCam2Panoramax arrivent avec ces lignes remplies.</translation>
    </message>
    <message>
      <source>Complete the camera and height</source>
      <translation>Compléter la caméra et la hauteur</translation>
    </message>
    <message>
      <source>Start capturing</source>
      <translation>Commencer la saisie</translation>
    </message>
    <message>
      <source>Positive when the camera looks up.</source>
      <translation>Positif quand la caméra regarde vers le haut.</translation>
    </message>
    <message>
      <source>Positive when the right side of the camera goes down.</source>
      <translation>Positif quand le côté droit de la caméra descend.</translation>
    </message>
    <message>
      <source>Measure on the verticals</source>
      <translation>Mesurer sur les verticales</translation>
    </message>
    <message>
      <source>Trace two real vertical edges, of walls or posts, in the picture: click the bottom then the top of each.</source>
      <translation>Tracez deux vraies verticales, de murs ou de poteaux, dans la photo : cliquez le bas puis le haut de chacune.</translation>
    </message>
    <message>
      <source>Back to the picture&apos;s values</source>
      <translation>Revenir aux valeurs de la photo</translation>
    </message>
    <message>
      <source>Type the values of a lens</source>
      <translation>Saisir les valeurs d’un objectif</translation>
    </message>
    <message>
      <source>Projection</source>
      <translation>Projection</translation>
    </message>
    <message>
      <source>Image (px)</source>
      <translation>Image (px)</translation>
    </message>
    <message>
      <source>Focal length</source>
      <translation>Focale</translation>
    </message>
    <message>
      <source>Focal x</source>
      <translation>Focale x</translation>
    </message>
    <message>
      <source>Focal y</source>
      <translation>Focale y</translation>
    </message>
    <message>
      <source>Start from a known model</source>
      <translation>Partir d’un modèle connu</translation>
    </message>
    <message>
      <source>Use these values</source>
      <translation>Utiliser ces valeurs</translation>
    </message>
    <message>
      <source>What is known, and from where</source>
      <translation>Ce que l’on sait, et d’où</translation>
    </message>
    <message>
      <source>Complete or change</source>
      <translation>Compléter ou modifier</translation>
    </message>
    <message>
      <source>Kept with your data</source>
      <translation>Conservation</translation>
    </message>
    <message>
      <source>Stretched picture?</source>
      <translation>Image étirée ?</translation>
    </message>
    <message>
      <source>No</source>
      <translation>Non</translation>
    </message>
    <message>
      <source>Pitch and roll of this picture</source>
      <translation>Tangage et roulis de cette photo</translation>
    </message>
    <message>
      <source>Pitch</source>
      <translation>Tangage</translation>
    </message>
    <message>
      <source>Roll</source>
      <translation>Roulis</translation>
    </message>
    <message>
      <source>Position fix</source>
      <translation>Recalage</translation>
    </message>
    <message>
      <source>Set landmarks</source>
      <translation>Poser des repères</translation>
    </message>
    <message>
      <source>Keep them with this layer</source>
      <translation>Les enregistrer avec cette couche</translation>
    </message>
    <message>
      <source>Adds to the layer the field &apos;campagne&apos; and those of a capture, and to its GeoPackage the table of campaigns. Data already in the layer keeps an empty field.</source>
      <translation>Ajoute à la couche l’attribut « campagne » et ceux de la saisie, et à son GeoPackage la table des campagnes. Les données déjà dans la couche gardent un attribut vide.</translation>
    </message>
    <message>
      <source>Open a picture of the campaign: its milestones and its landmarks show here.</source>
      <translation>Ouvrez une photo de la campagne : ses jalons et ses repères s'affichent ici.</translation>
    </message>
  </context>
  <context>
    <name>HelpBox</name>
    <message>
      <source>Hide the steps</source>
      <translation>Masquer les étapes</translation>
    </message>
    <message>
      <source>Show the steps</source>
      <translation>Afficher les étapes</translation>
    </message>
    <message>
      <source>Open a picture: what is known of its campaign is listed below.</source>
      <translation>Ouvrez une photo : ce que l’on sait de sa campagne est listé ci-dessous.</translation>
    </message>
    <message>
      <source>Green is done, blue is to be checked, white is missing.</source>
      <translation>Vert : acquis. Bleu : à vérifier. Blanc : manquant.</translation>
    </message>
    <message>
      <source>Complete what is missing, or start capturing right away.</source>
      <translation>Complétez ce qui manque, ou commencez la saisie tout de suite.</translation>
    </message>
    <message>
      <source>Check the lens: change it if it is not that of the camera.</source>
      <translation>Vérifiez l’objectif : changez-le si ce n’est pas celui de l’appareil.</translation>
    </message>
    <message>
      <source>Level the picture: measure two verticals, or type pitch and roll.</source>
      <translation>Redressez la photo : mesurez deux verticales, ou saisissez tangage et roulis.</translation>
    </message>
    <message>
      <source>Give the camera height, or calibrate it on a crossing.</source>
      <translation>Donnez la hauteur de caméra, ou calibrez-la sur un passage piéton.</translation>
    </message>
    <message>
      <source>How to?</source>
      <translation>Comment faire ?</translation>
    </message>
    <message>
      <source>Click a street of the map: the latest picture there opens.</source>
      <translation>Cliquez sur une rue de la carte : la photo la plus récente s’ouvre.</translation>
    </message>
    <message>
      <source>Aim at the object in two pictures.</source>
      <translation>Visez l’objet sur deux photos.</translation>
    </message>
    <message>
      <source>Say what it is, check its form, save.</source>
      <translation>Dites ce que c’est, vérifiez la fiche, enregistrez.</translation>
    </message>
    <message>
      <source>Load the annotations of the area shown on the map.</source>
      <translation>Chargez les annotations de la zone affichée sur la carte.</translation>
    </message>
    <message>
      <source>Check each one: keep it, skip it or set it aside.</source>
      <translation>Vérifiez-les une à une : validez, passez ou écartez.</translation>
    </message>
    <message>
      <source>Check what was filled in for you, complete the rest.</source>
      <translation>Vérifiez ce qui est prérempli, complétez le reste.</translation>
    </message>
    <message>
      <source>Save the object, or go back to the capture.</source>
      <translation>Enregistrez, ou revenez à la saisie.</translation>
    </message>
    <message>
      <source>Click two points on one edge of a crossing stripe.</source>
      <translation>Cliquez deux points sur un bord d’une bande de passage piéton.</translation>
    </message>
    <message>
      <source>Then one point on the other edge of the same stripe.</source>
      <translation>Puis un point sur l’autre bord de la même bande.</translation>
    </message>
    <message>
      <source>Measure two or three stripes, then use the height.</source>
      <translation>Mesurez deux ou trois bandes, puis retenez la hauteur.</translation>
    </message>
    <message>
      <source>Choose what it is in the list, or search it.</source>
      <translation>Choisissez dans la liste, ou cherchez.</translation>
    </message>
    <message>
      <source>Missing? Add it: it is there the next time.</source>
      <translation>Il manque ? Ajoutez-le : il y sera la fois suivante.</translation>
    </message>
    <message>
      <source>Tick what you want to capture.</source>
      <translation>Cochez ce que vous voulez relever.</translation>
    </message>
    <message>
      <source>Click a street of the map.</source>
      <translation>Cliquez sur une rue de la carte.</translation>
    </message>
    <message>
      <source>Aim at an object and say what it is.</source>
      <translation>Visez un objet et dites ce que c’est.</translation>
    </message>
    <message>
      <source>A model says which layers to create, fields and lists.</source>
      <translation>Un modèle décrit les couches à créer, leurs attributs et leurs listes.</translation>
    </message>
    <message>
      <source>Survey with a bundled one, or duplicate it to adapt it.</source>
      <translation>Relevez avec un modèle fourni, ou dupliquez-le pour l’adapter.</translation>
    </message>
    <message>
      <source>Name the layers, then their fields and lists.</source>
      <translation>Nommez les couches, puis leurs attributs et leurs listes.</translation>
    </message>
    <message>
      <source>Save: the model joins yours.</source>
      <translation>Enregistrez : le modèle rejoint les vôtres.</translation>
    </message>
    <message>
      <source>Choose the Panoramax instance your pictures are on.</source>
      <translation>Choisissez l’instance Panoramax où sont vos photos.</translation>
    </message>
    <message>
      <source>Each line below says what is ready and what is missing.</source>
      <translation>Chaque ligne ci-dessous dit ce qui est prêt et ce qui manque.</translation>
    </message>
    <message>
      <source>Then click a street of the map to start.</source>
      <translation>Puis cliquez sur une rue de la carte pour commencer.</translation>
    </message>
    <message>
      <source>Choose a milestone.</source>
      <translation>Choisissez un jalon.</translation>
    </message>
    <message>
      <source>Click something on the ground in the picture, then the same on the map.</source>
      <translation>Cliquez un élément au sol dans la photo, puis le même sur la carte.</translation>
    </message>
    <message>
      <source>Nothing to be found there: 'Skip this milestone'.</source>
      <translation>Rien de repérable : « Passer ce jalon ».</translation>
    </message>
  </context>
  <context>
    <name>RoutePanel</name>
    <message>
      <source>Try again</source>
      <translation>Réessayer</translation>
    </message>
    <message>
      <source>Objects already captured</source>
      <translation>Objets déjà saisis</translation>
    </message>
    <message>
      <source>Fixed route</source>
      <translation>Parcours recalé</translation>
    </message>
    <message>
      <source>Green: set. Orange: to do. Grey: accepted without a landmark.</source>
      <translation>Vert : calé. Orange : à faire. Gris : accepté sans repère.</translation>
    </message>
    <message>
      <source>Milestone</source>
      <translation>Jalon</translation>
    </message>
    <message>
      <source>Picture</source>
      <translation>Photo</translation>
    </message>
    <message>
      <source>State</source>
      <translation>État</translation>
    </message>
    <message>
      <source>Next to do</source>
      <translation>Prochain à faire</translation>
    </message>
    <message>
      <source>Next to do: {0}</source>
      <translation>Prochain à faire : {0}</translation>
    </message>
    <message>
      <source>Nothing left to do</source>
      <translation>Rien à faire</translation>
    </message>
    <message>
      <source>Point on the map</source>
      <translation>Pointer sur la carte</translation>
    </message>
    <message>
      <source>Preview before applying</source>
      <translation>Voir avant d'appliquer</translation>
    </message>
    <message>
      <source>Remove the landmark</source>
      <translation>Retirer le repère</translation>
    </message>
    <message>
      <source>Skip this milestone</source>
      <translation>Passer ce jalon</translation>
    </message>
    <message>
      <source>Take this milestone back</source>
      <translation>Reprendre ce jalon</translation>
    </message>
  </context>
  <context>
    <name>AccountBox</name>
    <message>
      <source>My Panoramax account</source>
      <translation>Mon compte Panoramax</translation>
    </message>
    <message>
      <source>Sign in</source>
      <translation>Se connecter</translation>
    </message>
    <message>
      <source>Open the sign-in page again</source>
      <translation>Rouvrir la page de connexion</translation>
    </message>
    <message>
      <source>Cancel</source>
      <translation>Annuler</translation>
    </message>
    <message>
      <source>Sign out</source>
      <translation>Se déconnecter</translation>
    </message>
    <message>
      <source>Sign in on the page opened in your web browser, then come back: it is noticed by itself.</source>
      <translation>Connectez-vous sur la page ouverte dans votre navigateur, puis revenez : c&apos;est détecté tout seul.</translation>
    </message>
    <message>
      <source>Sign in to see your own campaigns in blue on the map. Your password is typed in your web browser, never in QGIS.</source>
      <translation>Connectez-vous pour voir vos campagnes en bleu sur la carte. Votre mot de passe se saisit dans votre navigateur, jamais dans QGIS.</translation>
    </message>
    <message>
      <source>Signed in: {0} ({1})</source>
      <translation>Connecté : {0} ({1})</translation>
    </message>
  </context>
<context>
    <name>PublicationBox</name>
    <message>
        <source>See the tags which would change</source>
        <translation>Voir les tags qui changeraient</translation>
    </message>
    <message>
        <source>A replaced tag is erased from the instance. Your browser will open for you to allow the update.</source>
        <translation>Un tag remplacé est effacé de l’instance. Votre navigateur s’ouvrira pour autoriser la mise à jour.</translation>
    </message>
    <message>
        <source>Cancel</source>
        <translation>Annuler</translation>
    </message>
    <message>
        <source>Your corrections stay on this computer until you publish them. Only the tags, the pitch and the roll of your pictures change: no picture is sent.</source>
        <translation>Vos corrections restent sur ce poste tant que vous ne les publiez pas. Seuls les tags, le tangage et le roulis de vos photos changent : aucune photo n’est envoyée.</translation>
    </message>
</context>
<context>
    <name>PublicationFlow</name>
    <message>
        <source>Reading the pictures of the campaign…</source>
        <translation>Lecture des photos de la campagne…</translation>
    </message>
    <message>
        <source>The pictures could not all be read: try again.</source>
        <translation>Toutes les photos n’ont pas pu être lues : réessayez.</translation>
    </message>
    <message>
        <source>Update</source>
        <translation>Mettre à jour</translation>
    </message>
    <message>
        <source>lens model</source>
        <translation>modèle d’objectif</translation>
    </message>
    <message>
        <source>stretch</source>
        <translation>étirement</translation>
    </message>
    <message>
        <source>tilt tag</source>
        <translation>tag d’inclinaison</translation>
    </message>
    <message>
        <source>pitch and roll of the pictures</source>
        <translation>tangage et roulis des photos</translation>
    </message>
    <message>
        <source>shift</source>
        <translation>décalage</translation>
    </message>
    <message>
        <source>landmarks</source>
        <translation>repères</translation>
    </message>
    <message>
        <source>milestones without a landmark</source>
        <translation>jalons sans repère</translation>
    </message>
    <message>
        <source>accuracy</source>
        <translation>précision</translation>
    </message>
    <message>
        <source>added to {0}</source>
        <translation>ajout sur {0}</translation>
    </message>
    <message>
        <source>replaced on {0}</source>
        <translation>remplacement sur {0}</translation>
    </message>
    <message>
        <source>removed from {0}</source>
        <translation>retrait sur {0}</translation>
    </message>
    <message>
        <source>Allow the access in your browser: nothing is sent before.</source>
        <translation>Autorisez l’accès dans votre navigateur : rien n’est envoyé avant.</translation>
    </message>
    <message>
        <source>Try again</source>
        <translation>Réessayer</translation>
    </message>
    <message>
        <source>Open a picture of the campaign to publish.</source>
        <translation>Ouvrez une photo de la campagne à publier.</translation>
    </message>
    <message>
        <source>These pictures belong to another account: only their author publishes corrections.</source>
        <translation>Ces photos appartiennent à un autre compte : seul leur auteur publie des corrections.</translation>
    </message>
    <message>
        <source>{0}: {1} picture(s) in the campaign.</source>
        <translation>{0} : {1} photo(s) dans la campagne.</translation>
    </message>
    <message>
        <source>Update the tags of one picture</source>
        <translation>Mettre à jour les tags d’une photo</translation>
    </message>
    <message>
        <source>Lens</source>
        <translation>Objectif</translation>
    </message>
    <message>
        <source>Pitch and roll given here</source>
        <translation>Tangage et roulis donnés ici</translation>
    </message>
    <message>
        <source>Position fix</source>
        <translation>Recalage</translation>
    </message>
    <message>
        <source>No access was given in five minutes: nothing was changed.</source>
        <translation>Aucun accès n’a été donné en cinq minutes : rien n’a été modifié.</translation>
    </message>
    <message>
        <source>The instance could not be reached: nothing was changed.</source>
        <translation>L’instance n’a pas répondu : rien n’a été modifié.</translation>
    </message>
    <message>
        <source>The access was not accepted: nothing was changed.</source>
        <translation>L’accès n’a pas été accepté : rien n’a été modifié.</translation>
    </message>
    <message>
        <source>Update the tags of {0} pictures</source>
        <translation>Mettre à jour les tags de {0} photos</translation>
    </message>
    <message>
        <source>Camera height: {0:.2f} m</source>
        <translation>Hauteur de caméra : {0:.2f} m</translation>
    </message>
    <message>
        <source>These pictures belong to another account than the one you signed in with: nothing was changed.</source>
        <translation>Ces photos appartiennent à un autre compte que celui avec lequel vous vous êtes connecté : rien n’a été modifié.</translation>
    </message>
    <message>
        <source>Of another account, left as they are: {0}.</source>
        <translation>Photos d’un autre compte, laissées en l’état : {0}.</translation>
    </message>
    <message>
        <source>The lens model {0} is too long for a tag: it is not published.</source>
        <translation>Le modèle d’objectif {0} est trop long pour un tag : il n’est pas publié.</translation>
    </message>
    <message>
        <source>The tags of the {0} pictures are already up to date.</source>
        <translation>Les tags des {0} photos sont déjà à jour.</translation>
    </message>
    <message>
        <source>The tags were sent but the pictures could not be read again: try again to check them.</source>
        <translation>Les tags ont été envoyés mais les photos n’ont pas pu être relues : réessayez pour les vérifier.</translation>
    </message>
    <message>
        <source>The pictures could not be read: nothing was changed.</source>
        <translation>Les photos n’ont pas pu être lues : rien n’a été modifié.</translation>
    </message>
    <message>
        <source>Updating the tags: {0} of {1} pictures.</source>
        <translation>Mise à jour des tags : {0} photos sur {1}.</translation>
    </message>
    <message>
        <source>Tags up to date on {0} picture(s), unchanged on {1}: {2}</source>
        <translation>Tags à jour sur {0} photo(s), inchangés sur {1} : {2}</translation>
    </message>
    <message>
        <source>Retry the tags of this picture</source>
        <translation>Réessayer les tags de cette photo</translation>
    </message>
    <message>
        <source>Tags up to date on {0} picture(s), checked by reading them again.</source>
        <translation>Tags à jour sur {0} photo(s), vérifiés par relecture.</translation>
    </message>
    <message>
        <source>The instance answered: {0}</source>
        <translation>L’instance a répondu : {0}</translation>
    </message>
    <message>
        <source>Retry the tags of these {0} pictures</source>
        <translation>Réessayer les tags de ces {0} photos</translation>
    </message>
</context>
</TS>
