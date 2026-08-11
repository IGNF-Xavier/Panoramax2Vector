# Panoramax - QGIS Plugin

[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)
[![Imports: isort](https://img.shields.io/badge/%20imports-isort-%231674b1?style=flat&labelColor=ef8336)](https://pycqa.github.io/isort/)
[![pre-commit](https://img.shields.io/badge/pre--commit-enabled-brightgreen?logo=pre-commit&logoColor=white)](https://github.com/pre-commit/pre-commit)
[![flake8](https://img.shields.io/badge/linter-flake8-green)](https://flake8.pycqa.org/)

[![pipeline status](https://gitlab.com/panoramax/clients/qgis-plugin/badges/main/pipeline.svg)](https://gitlab.com/panoramax/clients/qgis-plugin/-/commits/main)
[![coverage report](https://gitlab.com/panoramax/clients/qgis-plugin/badges/main/coverage.svg)](https://gitlab.com/panoramax/clients/qgis-plugin/-/commits/main)
[![Latest Release](https://gitlab.com/panoramax/clients/qgis-plugin/-/badges/release.svg)](https://gitlab.com/panoramax/clients/qgis-plugin/-/releases)

> ## ⚠️ Experimental prototype
>
> **This is a test, not a finished product.** The digitizing feature added here
> works end to end and its photogrammetric core is covered by tests, but it has
> only been exercised on a handful of sequences by one person, and it is known
> to be imperfect.
>
> In particular, positioning an object accurately still depends on a heading
> calibration that has to be done by hand and does not always behave like a
> constant, and absolute accuracy remains capped by the GNSS of the pictures.
> Read **[Known limits](#known-limits)** before using any output for anything
> that matters.
>
> It is published to be reviewed, criticised and improved - not to be relied
> upon as is. Issues, corrections and better ideas are very welcome.

## Installation

Download the packaged plugin and install it from **Plugins → Manage and
Install Plugins → Install from ZIP**, or build it from this repository.

Requires QGIS 3.28 or newer.

> If a previous version is still loaded, restart QGIS after installing: QGIS
> keeps the old Python module in memory, so a hot reload can keep running the
> previous code.

## What this plugin does

Two things:

1. **Browse Panoramax immersive views inside QGIS.** Click on the map, the
   nearest picture opens in a panel; navigate along the sequence from there.
2. **Digitize objects seen in those pictures.** Aim at an object in two
   different shots and the plugin computes its position on the ground, then
   opens the attribute form of the layer you chose so you can describe it.

Everything lives in a single dock: the pictures on top, the digitizing controls
underneath, all panes resizable.

---

## Choosing a Panoramax instance

Panoramax is a federation of independent servers. A combo box in the plugin
toolbar switches between them in one click, and **Choose a Panoramax
instance...** opens a searchable browser listing, for each server, its
geographic coverage, licence and description.

The default is the **meta catalogue**, which searches across every public
instance at once. Pick a specific instance when you only want its pictures -
for example to stay within a single licence.

The list is fetched from the federation endpoint
(`https://api.panoramax.xyz/api/instances`), cached in your QGIS profile for 7
days, and shipped with an offline snapshot. The toolbar therefore never waits
for the network at startup. Use **Refresh** in the browser to force an update.

To use a server that is not federated - a private or in-house instance - click
**Add an instance...** and paste its address. The plugin queries its STAC API
before registering it, so a typo or a non-Panoramax URL is caught immediately.

Switching instance replaces the Panoramax vector tile layer and clears the
picture on screen: picture identifiers are only meaningful on the server that
issued them. A capture in progress is dropped for the same reason.

---

## Digitizing objects from the pictures

### Why two sightings

A single picture cannot tell how far away an object is. The plugin therefore
locates it by **intersecting two sightings** taken from two different shooting
positions. Only the horizontal directions are used for the intersection, which
means no assumption is made about the camera height or the terrain slope.

### Workflow

1. Open the picture viewer and click on the map to display a first picture.
2. Click **Digitize objects from pictures** in the toolbar. The digitizing
   pane appears under the picture.
3. Pick the **target layer**. It does not need to be in edit mode - editing is
   started for you.
4. Click **New object**, then aim at the object in the picture.
5. Navigate to another shot with the arrows. A graduated orange guide shows
   where the object has to be, with distance marks.
6. Aim at the same point. The vertex appears in the table with its
   intersection angle and estimated accuracy, and on the map as a blue dot.
7. For a line or a polygon, repeat steps 4 to 6 for every vertex.
8. Click **Finish and fill the form**. The attribute form configured on the
   layer opens, with its own widgets, default values and constraints. The
   feature is added once the form is validated.

The plugin never commits: save the layer edits yourself afterwards.

### More than two aims

Two rays always meet somewhere, so a pair can never contradict itself: a wrong
aim produces a wrong point, with nothing to signal it. **Add an aim to last
vertex** lets you aim at the same vertex from a third, fourth, fifth shot. The
position is then adjusted by least squares, which does two things a pair cannot:

- it averages out the pointing noise - on a simulation with 1.5° of aiming
  noise, five aims divide the actual error by four;
- it leaves a **residual**, the distance from the solution to each ray. A large
  residual means one aim does not belong with the others, and it is reported.

Use it whenever the position matters, and always when the intersection angle is
poor.

### Two pictures far apart, or in different sequences

Navigating back and forth between two shots is tedious, and impossible when
they belong to different sequences. Click **Pin 2nd view**: the picture on
screen is frozen beside the main one, which goes back to being free. You can
then browse anywhere - another sequence, the opposite side of the street - and
take the two sightings in whichever view you like. Both panes carry their own
aim markers and their own epipolar guide. **Close 2nd view** hides it again.

### Measuring heights

Tick **Measure height** to add a third aim, at the top of the object, taken in
one of the two pictures already used. The horizontal distance is known at that
point, so the vertical angles give the height directly - and here again the
camera altitude cancels out.

The measured height feeds the Z of the geometry when the target layer has a Z
dimension, and the numeric field selected in **Height field** when one is
chosen. Without an elevation raster the Z is relative to the base of the
object; select an **Elevation model** to get an absolute Z instead.

### Keeping track of the source pictures

Pick a text field in **Source field** and the plugin writes into it, for every
captured object, the instance and each picture used with its shooting date:

```text
IGN - fd83eb26-99f3 (05/09/2025 06:53) + 9a1c4d55-77ba (05/09/2025 06:55)
```

The value is written before the form opens, so it is shown to you and stays
editable. It makes any object auditable later: you can go back to the exact
shots it was measured on.

---

## Calibrating the heading

### The problem

The azimuth of an aim is measured from `view:azimuth`, the orientation the
instance publishes for each picture. Panoramax derives it from the EXIF tag
`GPSImgDirection`, which describes where the **vehicle** was heading. That is
only the same thing as where the **image centre** points when the camera is
mounted perfectly aligned with the direction of travel. A camera fixed at an
angle offsets every aim by that same angle, over the whole run.

Nothing in the picture metadata gives that mounting angle: these images carry
no `Xmp.GPano.PoseHeadingDegrees`. It has to be calibrated.

A rig that is not rigidly attached - a camera on a helmet, on a backpack, on a
bike handlebar - does not hold a constant angle at all: it yaws from one shot
to the next. No single correction can fix that, and the remedy is to average
several aims rather than to trust two (see *More than two aims* above).

### The symptom

After the first aim, the orange ray drawn on the map is consistently off to one
side, always by the same amount. The first sighting message reports the azimuth
it computed, so you can compare it with the direction of the object on the map.

### Calibrating

Take one aim at an object you can identify on the map, then adjust **Heading
correction** in the Options: the ray rotates live, so stop when it points at
the object. The value is remembered between sessions.

### Panoramas and flat pictures are aimed at differently

Panoramax hosts both. A 360 rig produces an **equirectangular** picture, where
the angle varies linearly with the pixel. A phone or a flat camera produces a
**rectilinear** picture, where it does not: the tangent of the angle is linear,
not the angle. The plugin picks the model from the declared field of view, so
nothing is needed from you - but it is worth knowing that a flat picture aimed
at with the panoramic formula is exact at the centre of the frame and several
degrees off near the edges.

For flat pictures, lens distortion is not modelled. Aim near the centre of the
frame when precision matters.

### If the correction does not behave like a constant

A mounting offset shifts every aim by the *same* angle. If the error instead
grows the further you click from the centre of the picture, the problem is the
angular scale, not the origin: the picture is probably not a full
equirectangular panorama, even though it declares a 360 field of view.

The plugin logs the geometry of every picture it displays - dimensions, ratio,
degrees per pixel - in the QGIS log panel, under the `Panoramax` tab, and warns
when a picture declared as 360 is not 2:1. That is the first thing to check
when a correction cannot be made to hold.

### One calibration per session

A correction measures how a **rig** was mounted: a given camera, by a given
operator, on a given day. All three matter:

- two operators with the same camera mount it their own way;
- the same operator with two cameras has two different offsets;
- and a rig is taken apart and put back between outings, so the same operator
  with the same camera can mount it differently from one day to the next.

A calibration therefore identifies a **session**: camera model, author,
shooting day. The model comes from `pers:interior_orientation.camera_model`
(falling back on `Exif.Image.Model`), the author from `geovisio:producer`.

Calibrations are kept in a library rather than in a single value, so each
session keeps its own, and revisiting an old sequence restores the value that
was measured on it.

### What happens as you move between pictures

| Situation | Behaviour |
| :-- | :-- |
| A picture of a session you calibrated | Its own value is applied, reported as verified. |
| A new day, same camera and operator | The most recent value of that equipment is applied **as a starting point** and flagged in orange: take one aim and check the ray. |
| Another camera, or another operator | Nothing is inherited. The correction goes to zero, or to that equipment's own calibration if it has one. |
| Nothing known for this equipment | A neutral reminder that the correction can be adjusted if the ray misses. |

The middle row is the interesting one. Starting from zero every morning would
be needlessly punishing, since the mounting usually has *not* moved; carrying
yesterday's value silently would be dishonest, since it might have. So the
value is offered, clearly marked as unverified, and one aim is enough to
confirm or correct it - after which it becomes that session's own calibration.

The library is stored in the QGIS settings and survives restarts.

---

## Reading the quality indicators

| Indicator | Meaning |
| :-- | :-- |
| Intersection angle | Below 20° the position is poorly conditioned; below 12° it is refused. Move further between the two shots. |
| Accuracy | Pointing uncertainty amplified by the intersection geometry, combined with the accuracy of the shooting positions. |
| Red row | Hover it: the tooltip explains what looks wrong. |

A useful check runs behind the scenes: the height of the camera above the base
of the object is deduced from the aims. A Panoramax camera sits between 1 and 3
metres above the ground, so a wildly different value almost always means the
two aims did not target the same point.

### Accuracy in practice

The *relative* geometry is good: with careful aiming, the shape and dimensions
of a captured object are accurate to a few decimetres. The *absolute* position
inherits the GNSS accuracy of the shooting positions, usually 3 to 5 metres.
This is fine for a street furniture inventory, and not enough for as-built
surveying.

Both assumptions can be adjusted in the Options; they only affect the reported
figures, not the computed position.

### When an object cannot be located

Two sightings that are nearly parallel are refused rather than turned into a
meaningless point. This happens when the object sits **in the axis of the
trajectory** - straight ahead, or behind you after you have driven past it.
Both rays then run along the same line and their intersection is undefined.

The fix is geometric: aim from a position offset sideways, or pick two shots
that **frame** the object rather than two shots on the same side of it.

The same reasoning applies, less obviously, to an object far **ahead** down the
road. Two shots taken a few metres apart, both looking forward at something
30 m away, see it from almost the same direction: the intersection angle stays
around 15°, and the residual uncertainty on each aim is amplified by
`1 / sin(angle)`, close to a factor of four. The direction of the result is
right, its distance is not - the point slides along the ray.

Watch the **Angle** column. Below 20° the row turns red and the banner turns
orange: the position should not be trusted, whatever the aims look like in the
picture. Drive up to the object and take one shot before it and one after,
looking sideways: the angle climbs above 60° and the accuracy improves several
fold, for the same aiming effort.

---

## Known limits

Stated plainly, because they bound what the tool can be used for.

**Absolute accuracy is capped by the GNSS of the pictures.** The position of an
object is computed from the positions of the shots it was seen in. Those are
accurate to 3-5 m on a typical bike or pedestrian capture, and no amount of
careful aiming goes below that. Only a survey-grade rig (RTK) changes this.
Relative geometry - the shape and dimensions of a captured object - is much
better, a few decimetres.

**The reference azimuth has to be calibrated, and may not be constant.**
`view:azimuth` describes where the vehicle was heading, not where the image
centre points. A rigidly mounted camera offsets every aim by a constant angle,
which the heading correction fixes. A camera on a helmet, a backpack or a
handlebar yaws between shots: no single correction applies, and only averaging
several aims mitigates it.

**Geometry beats effort.** Two shots a few metres apart, both looking at
something far down the road, cannot locate it well however carefully you aim:
the intersection angle stays low and the point slides along the ray. Watch the
`Angle` column before trusting anything.

**Two aims cannot contradict themselves.** A pair always intersects somewhere.
Use `Add an aim to last vertex` whenever the result matters: three or more aims
produce a residual, which is the only evidence available that one aim is wrong.

**Heights are estimates.** They come from vertical angles and the computed
horizontal distance, so they inherit its error. Without an elevation raster the
Z is relative to the base of the object, not an absolute altitude.

**Lens distortion is not modelled** for flat pictures. Aim near the centre of
the frame when precision matters. Equirectangular panoramas are unaffected.

**No bundle adjustment.** Shot positions and orientations are taken as
published; the plugin never adjusts them. It is a monoplotting tool, not a
photogrammetric suite.

---

## Architecture of the digitizing feature

| Module | Responsibility |
| :-- | :-- |
| `panoramax/logic/photogrammetry.py` | Pixel to angle conversion, two-ray intersection, heights, epipolar guide. No GUI. |
| `panoramax/logic/digitizing.py` | Session state machine: pending sighting, vertices, undo. |
| `panoramax/logic/calibration.py` | Scope of a heading calibration. |
| `panoramax/gui/panoramax_widget.py` | Picture display, panning, aiming, overlays. |
| `panoramax/gui/dlg_digitizing.py` | The digitizing pane. |
| `panoramax/gui/dlg_second_view.py` | The pinned picture pane. |
| `panoramax/gui/digitizing_controller.py` | Wires the panes, the map canvas and the target layer together. |
| `panoramax/model/instance.py`, `panoramax/service/instance_registry.py` | Instance discovery, caching and validation. |

The photogrammetric core is deliberately free of GUI code and covered by
`tests/qgis/test_photogrammetry.py`, which checks that a synthetic target is
recovered and that degenerate configurations are refused.

## Development

### Generated options

#### Plugin

| Cookiecutter option | Picked value |
| :-- | :--: |
| Plugin name | Panoramax |
| Plugin name slugified | panoramax |
| Plugin name class (used in code) | PluginPanoramax |
| Plugin category | Web |
| Plugin description short | Tools related to Panoramax project. |
| Plugin description long | Extends QGIS with revolutionary features that every single GIS end-users was expected (or not)! |
| Plugin tags | panoramax,mapillary,geovisio,street view,imme |
| Plugin icon | default_icon.png |
| Plugin with processing provider | yes |
| Author name | Julien Moura |
| Author organization | Oslandia |
| Author email | <julien.moura@oslandia.com> |
| Minimum QGIS version | 3.28 |
| Maximum QGIS version | 3.99 |
| Git repository URL | <https://gitlab.com/panoramax/clients/qgis-plugin/> |
| Git default branch | main |
| License | GPLv2+ |
| Python linter | Flake8 |
| CI/CD platform | GitLab |
| IDE | VSCode |

#### Tooling

This project is configured with the following tools:

- [Black](https://black.readthedocs.io/en/stable/) to format the code without any existential question
- [iSort](https://pycqa.github.io/isort/) to sort the Python imports

Code rules are enforced with [pre-commit](https://pre-commit.com/) hooks.  
Static code analisis is based on: Flake8

See also: [contribution guidelines](CONTRIBUTING.md).

### CI/CD

Plugin is linted, tested, packaged and published with GitLab.

If you mean to deploy it to the [official QGIS plugins repository](https://plugins.qgis.org/), remember to set your OSGeo credentials (`OSGEO_USER_NAME` and `OSGEO_USER_PASSWORD`) as environment variables in your CI/CD tool.

#### Documentation

The documentation is generated using Sphinx and is automatically generated through the CI and published on Pages.

- homepage: <https://gitlab.com/panoramax/clients/qgis-plugin/>
- repository: <https://gitlab.com/panoramax/clients/qgis-plugin/>
- tracker: <https://gitlab.com/panoramax/clients/qgis-plugin//-/issues>

----

### Next steps

#### Set up development environment

> Typical commands on Linux (Ubuntu).

1. If you don't pick the `git init` option, initialize your local repository:

    ```sh
    git init
    ```

1. Follow the [embedded documentation to set up your development environment](./docs/development/environment.md)
1. Add all files to git index to prepare initial commit:

    ```sh
    git add -A
    ```

1. Run the git hooks to ensure that everything runs OK and to start developing on quality standards:

    ```sh
    pre-commit run -a
    ```

#### Try to build documentation locally

1. Have a look to the [plugin's metadata.txt file](panoramax/metadata.txt): review it, complete it or fix it if needed (URLs, etc.).
1. Follow the [embedded documentation to build plugin documentation locally](./docs/development/environment.md)

----

## License

Distributed under the terms of the [`GPLv2+` license](LICENSE).
