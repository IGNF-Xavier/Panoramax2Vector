# Usage

## Displaying immersive views

Activate the Panoramax map tool by clicking on the Panoramax icon in the toolbar or in the menu `Extensions` → `Panoramax2Vector` → `Geolocated picture viewer`.
The panoramax metacatalog instance tiled layer "Panoramax" should be automatically added to the map with the name "Panoramax" if not already present.
Then click on the map to open the viewer at the clicked location if there is an immersive view nearby.

## Choosing a Panoramax instance

Panoramax is a federation of independent servers. The combo box in the plugin
toolbar switches between them in one click, and `Choose a Panoramax
instance...` opens a searchable browser showing, for each server, its
geographic coverage, its licence and its description.

By default the plugin talks to the **meta catalogue**, which searches across
every public instance at once. Pick a specific instance instead when you only
want its pictures, for example to stay within a single licence.

The list itself comes from the federation and is refreshed at most once a week,
cached inside your QGIS profile. A snapshot ships with the plugin, so the
selector still works offline and never delays QGIS startup. Use `Refresh` in
the browser to force an update.

To use a server that is not federated - a private or an in-house instance -
paste its address in the field under the list and click `Add`. The plugin queries its STAC
API before registering it, so a typo or a non-Panoramax URL is caught
immediately rather than failing later.

Switching instance replaces the Panoramax vector tile layer and clears the
picture on screen: picture identifiers are only meaningful on the server that
issued them. A capture in progress is dropped for the same reason.

## Digitize objects from the pictures

The `Digitize objects from pictures` button turns the viewer into a capture
tool: an object visible in the immersive views can be positioned on the map,
then described through the attribute form of the layer that receives it.

### Principle

The plugin locates an object by **intersecting two sightings** taken from two
different shooting positions; only the horizontal directions are used, so no
assumption is made on the camera height nor on the slope of the terrain. With
**Single aim** ticked in the Settings tab, one click at the foot of the object is
crossed with the terrain instead.

### Workflow

1. Open the picture viewer and turn digitizing on. When nothing can receive an
   object yet, the panel asks **what you survey**: tick models (one or several)
   and, if wanted, layers of your project, then **Start**.
2. Click on a street of the map: its latest picture opens, the next one beside it.
3. Aim at the object in one picture, then in the other.
4. Say what it is: the list holds every type of every ticked layer, by model. A
   missing type or layer is added from the same list.
5. Check the form, which opens beside the pictures, and save the object.
6. A line or an area goes on being aimed, corner after corner, until **Finish
   and fill the form**.

Remember to save the layer edits afterwards: the plugin never commits for you.

### What is surveyed

The **Survey** tab holds the choice; `Change...` in the capture tab leads to it.

- Only ticked layers receive objects. Without a choice of yours, those made for
  the capture (they have a `url_photo` field) are ticked.
- Each model has a colour, a group in the layer tree and a filter above the list
  of types. A type known to two models is offered once, from the upper one on
  the page (PCRS 2.0 by default), with a two-colour dot.
- Layers to create go beside the ones already surveyed, else into `releve.gpkg`
  next to the project (in `Documents/Panoramax` for an unsaved project).
- `Open existing layers...` loads your own GeoPackages. Unticking removes
  nothing.

### One panel, three panes

The whole workflow lives in the Panoramax viewer panel: the pictures on top,
the digitizing controls underneath. The separators are draggable, so give each
part the room you need - and dock or float the panel as usual.

### Two pictures far apart, or in different sequences

Navigating back and forth between two shots is tedious, and impossible when
they belong to different sequences. Click **Pin this picture**:
the picture on screen is frozen beside the main one, which goes back to being
free. The main view keeps two thirds of the width; drag the handle to change
that. You can then browse anywhere - another sequence, the opposite
side of the street - and take the two sightings in whichever view you like.
Both panels show their own aim markers and their own epipolar guide.

### Calibrating the heading, once per camera

The azimuth of an aim is measured from `view:azimuth`, the orientation the
instance publishes for each picture. That value comes from the GPS receiver and
describes where the *vehicle* was heading - which is only the same thing as
where the *image centre* points when the camera is mounted perfectly aligned
with it. A camera fixed at an angle offsets every aim by that same angle.

The symptom is unmistakable: after the first aim, the orange ray drawn on the
map is consistently off to one side, always by the same amount.

To correct it, take one aim at an object you can identify on the map, then
adjust **Heading correction** in the Settings tab: the ray rotates live, so stop
when it points at the object. The value is remembered, and stays valid for
every picture taken with that camera setup.

### Keeping track of the source pictures

Pick a text field in **Source field** and the plugin writes into it, for every
captured object, the instance and each picture used, with its shooting date:

```
IGN - fd83eb26-99f3 (05/09/2025 06:53) + 9a1c4d55-77ba (05/09/2025 06:55)
```

The field is optional, and the value can still be edited in the form before
validating. It makes any object auditable later: you can go back to the exact
shots it was measured on.

### Measuring heights

Tick **Measure height (extra aim at the top)** in the Settings tab, or press
**Measure the height (aim at the top)** on the form, and aim at the top of the
object in a picture where its foot was aimed. Since the horizontal distance is known at
that point, the vertical angles give the height directly - and here again the
camera altitude cancels out.

The measured height feeds:

- the Z of the geometry, when the target layer has a Z dimension;
- the numeric field selected in **Height field**, when one is chosen.

Without an elevation raster the Z is relative to the base of the object. Select
an **Elevation model** to get an absolute Z instead.

### Reading the quality indicators

| Indicator | Meaning |
| --- | --- |
| Intersection angle | Below 20° the position is poorly conditioned; below 12° it is refused. Move further between the two shots. |
| Accuracy | Combination of the pointing uncertainty, amplified by the intersection geometry, and of the accuracy of the shooting positions. |
| Red row | Hover it: the tooltip explains what looks wrong. |

A useful free check runs behind the scenes: the height of the camera above the
aimed point is deduced from the aims. A value above 4.5 meters almost always
means the two aims did not target the same point. A value under 0.8 meter only
says that the aimed detail stands above the ground, as a sign does.

### Accuracy in practice

The *relative* geometry is good: with careful aiming, the shape and the
dimensions of a captured object are accurate to a few decimeters. The
*absolute* position, however, inherits the GNSS accuracy of the shooting
positions, usually 3 to 5 meters. This is fine for a street furniture
inventory, and not enough for as-built surveying.

**Aim accuracy** and **Shooting position accuracy** are in the Settings tab of the
panel. The second follows what the picture publishes, when it does. With two
aims, they only affect the reported figures, not the computed position.
