from __future__ import annotations

from qgis.core import Qgis, QgsApplication, QgsPointXY
from qgis.PyQt.QtCore import QDateTime, QLocale, Qt

from panoramax2vector.logic import calibration_tags, picture_checks
from panoramax2vector.logic.lens import TAG, WARP_TAG
from panoramax2vector.toolbelt.log_handler import PlgLogger

#: EXIF/XMP keys giving the height of the camera above the ground, in meters
CAMERA_HEIGHT_TAGS = ("Xmp.Camera.AboveGroundAltitude",)


def _camera_height(exif: dict) -> float | None:
    """Height above the ground recorded at acquisition, when plausible."""
    for tag in CAMERA_HEIGHT_TAGS:
        text = str(exif.get(tag) or "")
        top, _, bottom = text.partition("/")
        try:
            value = float(top) / float(bottom or 1)
        except (ValueError, ZeroDivisionError):
            continue
        if 0.5 <= value <= 5.0:  # a drone above a street is not concerned
            return value
    return None


def _position_accuracy(properties: dict) -> float | None:
    """Horizontal accuracy the picture publishes for its position, in meters."""
    try:
        value = float(properties.get("quality:horizontal_accuracy"))
    except (TypeError, ValueError):
        return None
    return value if 0 < value <= 100 else None


def _number(value) -> float | None:
    """A number of the metadata, written as such or as a fraction."""
    try:
        top, _, bottom = str(value).partition("/")
        return float(top) / float(bottom or 1)
    except (ValueError, ZeroDivisionError):
        return None


def _tag_value(properties: dict, key: str) -> str:
    """The camera sent with a picture, as JSON text, empty when there is none."""
    return next(iter(calibration_tags.tag_values(properties, key)), "")


class Picture:
    def __init__(self, picture_object):
        """
        Initialize a Picture object.

        :param picture_object: The picture object from the API response.
        :type picture_object: dict
        """
        self.id = picture_object["id"]
        self.sequence_id = picture_object["collection"]

        # retrieve infos from links
        self.previous_geom = None
        self.next_geom = None
        self.instance_url = None
        self.instance_name = None
        self.license_href = None
        self.previous = None
        self.next = None
        for el in picture_object.get("links", []):
            if el.get("rel") == "prev":
                self.previous = el.get("id")
                self.previous_geom = QgsPointXY(
                    *el.get("geometry", {}).get("coordinates", [])
                )
            elif el.get("rel") == "next":
                self.next = el.get("id")
                self.next_geom = QgsPointXY(
                    *el.get("geometry", {}).get("coordinates", [])
                )
            elif el.get("rel") == "via":
                self.instance_url = el.get("href")
                self.instance_name = el.get("instance_name")
            elif el.get("rel") == "license":
                self.license_href = el.get("href")

        # get properties
        properties = picture_object.get("properties", {})
        # the serial number of the camera is nobody's business: never kept
        exif = properties.get("exif")
        if exif:
            exif = {k: v for k, v in exif.items() if "SerialNumber" not in k}
            properties = {**properties, "exif": exif}
        #: what the instance said of it, to read its tags again
        self.properties = properties
        #: tags its campaign gave it back: see logic/kept_tags
        self.kept_tags: list = []
        self.heading = properties.get("view:azimuth")
        self.url = properties.get("geovisio:image")
        self.author = properties.get("geovisio:producer")
        #: account which sent it: only its owner publishes corrections
        self.owner = next(
            (
                str(provider.get("id") or "")
                for provider in picture_object.get("providers") or []
                if "producer" in (provider.get("roles") or [])
            ),
            "",
        )
        self.date = properties.get("datetime")
        # the same instant, written with the offset of where it was taken
        self.date_local = properties.get("datetimetz")
        self.license_name = properties.get("license")
        # some pictures say nothing of their optics: they are still shown
        interior_orientation = properties.get("pers:interior_orientation") or {}
        self.field_of_view = interior_orientation.get("field_of_view")
        # Camera model: the mounting offset and the projection both belong to
        # the rig, so the model is part of the identity of a calibration.
        self.camera_model = interior_orientation.get("camera_model") or (
            properties.get("exif") or {}
        ).get("Exif.Image.Model")

        #: (width, height) of the camera sensor, which lens models depend on
        self.sensor = interior_orientation.get("sensor_array_dimensions")
        # what helps the operator recognise the lens and the mode of the camera
        exif = properties.get("exif") or {}
        self.manufacturer = interior_orientation.get("camera_manufacturer") or ""
        self.focal_length = _number(interior_orientation.get("focal_length"))
        self.focal_35mm = _number(exif.get("Exif.Photo.FocalLengthIn35mmFilm"))
        self.digital_zoom = _number(exif.get("Exif.Photo.DigitalZoomRatio"))

        # height above the ground, written by a few acquisition systems only
        self.camera_height = _camera_height(properties.get("exif") or {})

        # accuracy of the shooting position: centimeters with a fixed RTK
        exif = properties.get("exif") or {}
        #: the one of the instance, without what ``position:accuracy`` says
        self.published_accuracy = _position_accuracy(properties)
        self.rtk_fix = "RTK_FIX" in str(
            exif.get("Exif.GPSInfo.GPSProcessingMethod") or ""
        )

        self.read_tags()

        # attribute not always present:
        self.rank_in_sequence = properties.get("geovisio:rank_in_collection")

        # get geometry
        geometry = picture_object.get("geometry", {})
        if not geometry or "coordinates" not in geometry:
            raise ValueError("Invalid geometry in picture object")
        coordinates = geometry["coordinates"]
        self.geom = QgsPointXY(*coordinates)

    def read_tags(self) -> None:
        """What the tags of the picture say: lens, calibrations, accuracy."""
        #: lens model sent with the picture, JSON text, may be empty
        self.lens_tag = _tag_value(self.properties, TAG)
        # a stretched picture (SuperView, HyperView): no lens model can correct it
        self.warp_tag = _tag_value(self.properties, WARP_TAG)
        self.stretched = bool(self.warp_tag)
        # tilt, camera height and position fix the picture carries
        self.calibration = calibration_tags.read(self.properties)
        attitude = self.calibration.attitude
        self.pitch = None if attitude is None else attitude.pitch
        self.roll = None if attitude is None else attitude.roll
        #: ``position:accuracy``, else what the instance publishes
        self.position_accuracy = picture_checks.position_accuracy(self)
        #: (meters moved, pixels of rotation) when probably blurred, else None
        self.blur = picture_checks.blur(
            self.properties.get("exif") or {}, self.calibration.motion
        )

    def get_id(self):
        return self.id

    def get_sequence_id(self):
        return self.sequence_id

    def get_rank_in_sequence(self):
        return self.rank_in_sequence

    def get_heading(self) -> float:
        return self.heading

    def get_previous(self):
        return self.previous

    def get_next(self):
        return self.next

    def get_url(self):
        return self.url

    def get_instance(self):
        return f"<a href='{self.instance_url}'>{self.instance_name}</a>"

    def get_author(self):
        return self.author

    def get_date(self):
        try:
            taken = self.date_local or self.date
            dt = QDateTime.fromString(taken, Qt.DateFormat.ISODate)
            locale_name = QgsApplication.locale()
            qt_locale = QLocale(locale_name)
            date_format_type = QLocale.FormatType(QLocale.FormatType.ShortFormat)
            return qt_locale.toString(dt, date_format_type)
        except Exception as e:
            PlgLogger().log(
                message=f"Unexpected error formatting date '{self.date}': {e}",
                log_level=Qgis.MessageLevel.Warning,
            )
            return self.date

    def get_license(self):
        return f"<a href='{self.license_href}'>{self.license_name}</a>"

    def get_field_of_view(self):
        return self.field_of_view

    def settle_field(self, width: int, height: int) -> None:
        """Field of view of a picture which gives none, once its pixels are read.

        An image twice as wide as high is taken for a 360° one. Any other stays
        unknown, and is read as a flat picture.
        """
        if not self.field_of_view and height and abs(width / height - 2.0) <= 0.02:
            self.field_of_view = 360

    def has_tilt(self) -> bool:
        """Whether the picture declares how the camera was tilted."""
        return self.pitch is not None or self.roll is not None

    def get_camera_model(self) -> str:
        """Model of the camera that took the picture, may be empty."""
        return self.camera_model or ""

    def get_geom(self):
        return self.geom

    def get_previous_geom(self):
        return self.previous_geom

    def get_next_geom(self):
        return self.next_geom

    def __str__(self):
        return f"Picture(id={self.id}, sequence_id={self.sequence_id}, rank_in_sequence={self.get_rank_in_sequence()})"
