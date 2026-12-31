#! python3  # noqa: E265

from __future__ import annotations

import math
import os
import typing
from collections import OrderedDict

from qgis.core import (
    Qgis,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsCoordinateTransformContext,
    QgsDistanceArea,
    QgsGeometry,
    QgsProject,
    QgsVectorTileLayer,
)
from qgis.gui import QgsMapToolPan, QgsVertexMarker
from qgis.PyQt.QtCore import Qt, QUrl, pyqtSignal
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtGui import QColor

if typing.TYPE_CHECKING:
    from qgis.core import QgisInterface
    from qgis.gui import QgsMapCanvas

from panoramax2vector.logic.nearby import (
    AHEAD_DEG,
    AROUND_M,
    ahead,
    angle_between,
    day_of,
    per_campaign,
)
from panoramax2vector.gui import own_campaigns
from panoramax2vector.gui.dlg_image_viewer import DlgImageViewer
from panoramax2vector.service.api_client import ApiClient
from panoramax2vector.toolbelt import PlgLogger, PlgOptionsManager

TILED_LAYER_STYLE_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "../resources/styles/style.json")
)


def tiled_layer_uri(instance_url: str) -> str:
    """Build the vector tile source of a given Panoramax instance.

    Every Panoramax server exposes the same tile endpoint, so switching
    instance is only a matter of rebuilding this URI.

    :param instance_url: base URL of the instance
    :type instance_url: str
    :return: QGIS vector tile data source URI
    :rtype: str
    """
    base = (instance_url or API_URL).rstrip("/")
    # "file://" before a Windows path is not an address: the style was not read
    style = QUrl.fromLocalFile(os.path.normpath(TILED_LAYER_STYLE_PATH)).toString()
    return "&".join(
        [
            f"{key}={value}"
            for key, value in {
                "type": "xyz",
                "url": base + "/api/map/{z}/{x}/{y}.mvt",
                "styleUrl": style,
                "zmin": 0,
                "zmax": 15,
            }.items()
        ]
    )


# Image search radius in meters
IMAGE_SEARCH_RADIUS = 300

# Default instance: the federated meta catalogue
API_URL = "https://explore.panoramax.fr"

# Custom layer property tagging the layers created by the plugin
LAYER_PROPERTY_INSTANCE = "panoramax/instance_url"

#: Where the viewer may be docked, as stored in the settings.
DOCK_AREAS = {
    "bottom": Qt.DockWidgetArea.BottomDockWidgetArea,
    "right": Qt.DockWidgetArea.RightDockWidgetArea,
    "left": Qt.DockWidgetArea.LeftDockWidgetArea,
    "top": Qt.DockWidgetArea.TopDockWidgetArea,
}

#: Decoded pictures kept in memory: the two on screen and their neighbours.
PIXMAPS_KEPT = 4


class PanoramaxMapTool(QgsMapToolPan):

    #: emitted with the :class:`Picture` every time a picture is displayed
    pictureDisplayed = pyqtSignal(object)

    def __init__(self, canvas: QgsMapCanvas, iface: QgisInterface) -> None:
        """
        Custom map control to display closest panoramax picture from clicked coordinates.
        :param canvas: map canvas
        :type canvas: QgsMapCanvas
        :param iface: qgis interface
        :type iface: QgsInterface
        """
        super().__init__(canvas)
        self.iface = iface
        self.drag_start_position = None
        #: given the next click instead of opening a picture there
        self.pick = None
        #: told of each click, True when it had something under it
        self.hit = None
        #: number of the last picture asked for: late answers are ignored
        self._asked_picture = 0
        self.loading = False
        self._sequences: dict = {}

        # toolbelt
        self.log = PlgLogger().log
        self.plg_settings_mngr = PlgOptionsManager()

        # map tool
        self.current_picture = None
        self.current_heading: float | None = None
        self.dlg_image_viewer = DlgImageViewer()
        # under the map unless the user moved it elsewhere
        self.imageViewerDockArea = DOCK_AREAS.get(
            PlgOptionsManager().get_plg_settings().viewer_dock_area,
            Qt.DockWidgetArea.BottomDockWidgetArea,
        )
        #: decoded pictures, so sliding through a sequence downloads each once
        self.pixmaps: OrderedDict = OrderedDict()

        self.dlg_image_viewer.dockLocationChanged.connect(
            self.on_image_dock_location_changed
        )
        self.dlg_image_viewer.visibilityChanged.connect(
            self.on_image_viewer_visibility_changed
        )
        self.marker_triangle = QgsVertexMarker(self.canvas())
        self.marker_circle = QgsVertexMarker(self.canvas())
        self.clear_markers()
        self.dlg_image_viewer.pano_widget.orientationChanged.connect(
            self.update_marker_orientation
        )
        self.dlg_image_viewer.btn_next.clicked.connect(self.on_btn_next_clicked)
        self.dlg_image_viewer.btn_previous.clicked.connect(self.on_btn_previous_clicked)
        #: pictures around the one on screen, of all campaigns
        self.nearby: list = []
        self.dlg_image_viewer.cbo_dates.activated.connect(self.show_date)
        self.dlg_image_viewer.btn_straight.clicked.connect(self.go_straight)
        self.dlg_image_viewer.btn_center_map.clicked.connect(
            self.on_btn_center_map_clicked
        )

    @property
    def instance_url(self) -> str:
        """Base URL of the Panoramax instance currently selected."""
        url = PlgOptionsManager().get_plg_settings().instance_url
        return (url or API_URL).rstrip("/")

    @property
    def instance_name(self) -> str:
        """Display name of the instance currently selected."""
        name = PlgOptionsManager().get_plg_settings().instance_name
        return name or self.instance_url.split("//")[-1]

    @property
    def api_client(self):
        current_url = self.instance_url
        if not hasattr(self, "_api_client") or self._api_client.base_url != current_url:
            self._api_client = ApiClient(current_url)
        return self._api_client

    def tile_layer_name(self) -> str:
        """Name given to the vector tile layer of the current instance."""
        return f"Panoramax - {self.instance_name}"

    def existing_tile_layers(self) -> list:
        """Vector tile layers previously added by the plugin."""
        return [
            layer
            for layer in QgsProject.instance().mapLayers().values()
            if layer.customProperty(LAYER_PROPERTY_INSTANCE)
        ]

    def ensure_tile_layer(self) -> None:
        """Add the vector tile layer of the current instance if it is missing."""
        instance_url = self.instance_url
        for layer in self.existing_tile_layers():
            if layer.customProperty(LAYER_PROPERTY_INSTANCE) == instance_url:
                self.mark_own_campaigns()
                return

        # legacy layers created before instances were selectable
        if QgsProject.instance().mapLayersByName("Panoramax"):
            return

        uri = tiled_layer_uri(instance_url)
        self.log(
            message=f"Adding Panoramax layer for {instance_url}",
            log_level=Qgis.MessageLevel.Info,
        )
        vector_layer = QgsVectorTileLayer()
        vector_layer.setDataSource(uri, self.tile_layer_name(), "panoramax_tile_layer")
        vector_layer.setCustomProperty(LAYER_PROPERTY_INSTANCE, instance_url)
        QgsProject.instance().addMapLayer(vector_layer)
        error = ""
        warnings = []
        vector_layer.loadDefaultStyleAndSubLayers(error, warnings)
        if error:
            self.log(
                message=f"Error loading style : {error}",
                log_level=Qgis.MessageLevel.Info,
            )
        if warnings:
            self.log(
                message=f"Warnings loading style : {warnings}",
                log_level=Qgis.MessageLevel.Info,
            )
        self.mark_own_campaigns()

    def mark_own_campaigns(self) -> None:
        """The campaigns of the user in their own colour, on the layer of their
        instance or of the meta-catalogue, which keeps the same numbers."""
        settings = PlgOptionsManager().get_plg_settings()
        account = settings.my_account_id
        if self.instance_url not in (settings.my_account_instance, API_URL):
            account = ""
        for layer in self.existing_tile_layers():
            if layer.customProperty(LAYER_PROPERTY_INSTANCE) == self.instance_url:
                own_campaigns.mark(layer, account, settings.only_mine)

    def reload_instance(self) -> None:
        """Apply an instance change: reset the client, the layer and the viewer.

        The pictures of the previous instance are dropped, since their
        identifiers are meaningless on another server.
        """
        if hasattr(self, "_api_client"):
            del self._api_client
        self.pixmaps.clear()
        self._sequences.clear()
        self.stop_loading()
        self.current_picture = None
        self.current_sequence = None
        self.current_heading = None
        self.current_pixmap = None
        self.clear_markers()

        instance_url = self.instance_url
        obsolete = [
            layer
            for layer in self.existing_tile_layers()
            if layer.customProperty(LAYER_PROPERTY_INSTANCE) != instance_url
        ]
        if obsolete:
            QgsProject.instance().removeMapLayers([layer.id() for layer in obsolete])
        self.ensure_tile_layer()

        self.dlg_image_viewer.header_label.setText(
            self.tr("Instance: {}. Click on the map to display a picture.").format(
                self.instance_name
            )
        )
        self.log(
            message=self.tr("Panoramax instance switched to {}").format(
                self.instance_name
            ),
            log_level=Qgis.MessageLevel.Success,
            push=True,
        )

    def toolName(self):
        return "Panoramax2Vector"

    def on_image_dock_location_changed(self, area):
        for name, known in DOCK_AREAS.items():
            if area == known:
                self.imageViewerDockArea = area
                PlgOptionsManager.set_value_from_key("viewer_dock_area", name)

    def remember_pixmap(self, url: str, pixmap) -> None:
        """Keep the last few decoded pictures."""
        self.pixmaps[url] = pixmap
        self.pixmaps.move_to_end(url)
        while len(self.pixmaps) > PIXMAPS_KEPT:
            self.pixmaps.popitem(last=False)

    def heading_of(self, picture) -> float:
        """Azimuth of the centre of a picture, from its metadata or the track."""
        heading = picture.get_heading()
        if heading is not None:
            return float(heading)
        bearing = self.compute_bearing(picture.get_geom(), picture.get_next_geom())
        if bearing is None:
            bearing = self.compute_bearing(
                picture.get_previous_geom(), picture.get_geom()
            )
        return 0.0 if bearing is None else float(bearing)

    def request_neighbour(self, picture_id: str, sequence_id: str, callback) -> None:
        """Fetch another picture of the sequence without blocking."""

        def done(picture, pixmap) -> None:
            if picture is not None:
                self.remember_pixmap(picture.get_url(), pixmap)
            callback(picture, pixmap)

        self.api_client.request_picture(
            picture_id, sequence_id, done, cached=self.pixmaps.get
        )

    def request_picture_by_id(self, picture_id: str, callback) -> None:
        """Fetch any picture of the instance without blocking."""

        def done(picture, pixmap) -> None:
            if picture is not None:
                self.remember_pixmap(picture.get_url(), pixmap)
            callback(picture, pixmap)

        self.api_client.request_picture_by_id(picture_id, done, cached=self.pixmaps.get)

    def preload_picture(self, picture_id: str, callback) -> None:
        """Fetch a picture which may be shown soon.

        It does not take the place of the pictures kept for the views.
        """
        self.api_client.request_picture_by_id(
            picture_id, callback, cached=self.pixmaps.get
        )

    def on_image_viewer_visibility_changed(self, visible):
        """Hide picture markers when the image viewer is closed."""
        if not visible:
            self.clear_markers()

    def clear_markers(self):
        """Hide map markers associated with the current picture."""
        self.marker_triangle.setVisible(False)
        self.marker_circle.setVisible(False)

    def update_marker_orientation(self, angle):
        """
        Update map marker orientation
        :param angle: angle between 0° and 360° from the north
        :type angle: float
        """
        self.current_heading = angle
        self.marker_triangle.setRotation(angle)

    def transformed_geom(self, geometry, source_crs, target_crs) -> QgsGeometry:
        """
        Reproject and buffer geom
        :param geometry: Geometry point
        :type geometry: QgsGeometry
        :param source_crs: CRS code source
        :param source_crs: string
        :param target_crs: CRS code target
        :param target_crs: string
        :return: transformed geometry
        :rtype: QgsGeometry
        """
        pt_geom = QgsGeometry().fromWkt(geometry.asWkt())
        xform = QgsCoordinateTransform(source_crs, target_crs, QgsProject.instance())
        pt_geom.transform(xform)
        buffered_geom = pt_geom.buffer(1, 8)
        bb_geom = QgsGeometry.fromRect(buffered_geom.boundingBox())
        return bb_geom

    def canvasPressEvent(self, event):
        """On press mouse"""
        if event.button() != Qt.MouseButton.LeftButton:
            return
        self.drag_start_position = event.pos()

    def canvasMoveEvent(self, event):
        """On move mouse"""
        # pass the event to the parent class to enable panning
        super().canvasMoveEvent(event)
        self.iface.mapCanvas().setCursor(
            Qt.CursorShape.ArrowCursor
            if self.pick is None
            else Qt.CursorShape.CrossCursor
        )

    def canvasReleaseEvent(self, event):
        """On release mouse"""
        self.iface.mapCanvas().setCursor(Qt.CursorShape.ArrowCursor)
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if self.drag_start_position is None:
            return
        if (event.pos() - self.drag_start_position).manhattanLength() > 3:
            # this was a drag, not a click
            self.drag_start_position = None
            super().canvasReleaseEvent(event)
            return

        if self.pick is not None:  # a point of the map was asked for
            self.drag_start_position = None
            self.pick(self.toMapCoordinates(event.pos()))
            return
        if self.hit is not None and self.hit(self.toMapCoordinates(event.pos())):
            self.drag_start_position = None
            return

        self.open_at(self.toMapCoordinates(event.pos()))

    def open_at(self, point) -> None:
        """Look for a picture around a point of the map and show it."""
        point_geom = QgsGeometry.fromPointXY(point)

        # Convert the point to metric coordinates
        self.canvas_to_metric_coordinates(point_geom)

        # create buffer around the clicked point
        buffer_segments = 2
        search_buffer_geom = point_geom.buffer(IMAGE_SEARCH_RADIUS, buffer_segments)

        # reproject the buffer geometry from the map canvas CRS to WGS84
        self.metric_to_geographic_coordinates(search_buffer_geom)

        # search area as the buffer bbox
        search_area = search_buffer_geom.boundingBox().asWktCoordinates()
        search_area_param = search_area.replace(" ", ",").replace(",,", ",")

        self.log(
            message=self.tr(f"Searching picture with area: {search_area_param}"),
            log_level=Qgis.MessageLevel.Info,
        )
        ticket = self._start_loading()

        def found(picture, answered: bool) -> None:
            if ticket != self._asked_picture:
                return
            if picture is None:
                self.stop_loading()
                self.log(
                    message=(
                        self.tr("No pictures found in the area")
                        if answered
                        else self.tr(
                            "Error while searching picture: check the instance "
                            "and your network connection."
                        )
                    ),
                    log_level=Qgis.MessageLevel.Info,
                    push=True,
                    duration=5,
                )
                return
            self.show_picture(picture)

        self.api_client.request_newest(search_area_param, found)

    def canvas_to_metric_coordinates(self, geometry):
        """
        Transforms the given geometry from the current map canvas coordinate reference system to EPSG:3857 (Web Mercator) coordinates.

        Note: The transformation is applied in-place to the provided geometry and the function returns None.

        :param geometry: QgsGeometry, the geometry to be transformed
        :type geometry: QgsGeometry
        :return: None
        :rtype: None
        """

        source_crs = self.canvas().mapSettings().destinationCrs()
        dest_crs = QgsCoordinateReferenceSystem("EPSG:3857")
        canvas_to_3857 = QgsCoordinateTransform(
            source_crs, dest_crs, QgsProject.instance()
        )
        geometry.transform(canvas_to_3857)

    def metric_to_geographic_coordinates(self, geometry):
        source_crs = QgsCoordinateReferenceSystem("EPSG:3857")
        dest_crs = QgsCoordinateReferenceSystem("EPSG:4326")
        source_to_dest = QgsCoordinateTransform(
            source_crs, dest_crs, QgsProject.instance()
        )
        geometry.transform(source_to_dest)

    def geographic_to_canvas_coordinates(self, geometry):
        """
        Transforms the given geometry from WGS84 (EPSG:4326) coordinates to the current map canvas coordinate reference system.
        :param sourceCrs: QgsCoordinateReferenceSystem, the source CRS (WGS84)
        :param destCrs: QgsCoordinateReferenceSystem, the destination CRS (current map canvas CRS)
        :type destCrs: QgsCoordinateReferenceSystem
        :param geometry: QgsGeometry, the geometry to be transformed
        :type geometry: QgsGeometry
        """

        source_crs = QgsCoordinateReferenceSystem("EPSG:4326")  # WGS84
        dest_crs = self.canvas().mapSettings().destinationCrs()
        wgs84_to_canvas = QgsCoordinateTransform(
            source_crs, dest_crs, QgsProject.instance()
        )
        geometry.transform(wgs84_to_canvas)

    def get_current_picture_canvas_point(self):
        """Return the current picture position in the map canvas CRS."""
        if self.current_picture is None or self.current_picture.get_geom() is None:
            return None

        marker_geom = QgsGeometry.fromPointXY(self.current_picture.get_geom())
        self.geographic_to_canvas_coordinates(marker_geom)
        return marker_geom.asPoint()

    def log_picture_geometry(self, image_pixmap) -> None:
        """Report the geometry aiming relies on, and flag it when it is off.

        Aiming assumes a full equirectangular picture: the width spans the
        whole field of view and the height half of it. A cropped or partial
        panorama silently distorts every computed azimuth, so it is worth
        saying out loud rather than leaving it to be guessed from bad results.
        """
        width = image_pixmap.width()
        height = image_pixmap.height()
        if not width or not height:
            return
        field_of_view = self.current_field_of_view or 0
        ratio = width / height
        details = f"{width}x{height} px, ratio {ratio:.3f}"
        if field_of_view:
            details += (
                f", field of view {field_of_view}deg, "
                f"{field_of_view / width:.5f} deg/px"
            )
        self.log(
            message=f"Panoramax picture geometry: {details}",
            log_level=Qgis.MessageLevel.Info,
        )
        if field_of_view == 360 and abs(ratio - 2.0) > 0.02:
            self.log(
                message=(
                    f"Picture {self.current_picture.get_id()} is declared as a "
                    f"360 panorama but its ratio is {ratio:.3f} instead of 2.0: "
                    "it is probably cropped, and aiming will be distorted."
                ),
                log_level=Qgis.MessageLevel.Warning,
                push=True,
            )

    # -- pictures are read without blocking QGIS ------------------------------

    def _start_loading(self) -> int:
        """Say that a picture is on its way; return the number of the request."""
        self._asked_picture += 1
        if not self.loading:
            self.loading = True
            self.iface.mainWindow().setCursor(Qt.CursorShape.BusyCursor)
        self.dlg_image_viewer.set_loading(True)
        return self._asked_picture

    def stop_loading(self) -> None:
        """Nothing is expected any more: what still arrives is ignored."""
        if not self.loading:
            return
        self._asked_picture += 1
        self._loaded()

    def _loaded(self) -> None:
        self.loading = False
        self.iface.mainWindow().setCursor(Qt.CursorShape.ArrowCursor)
        self.dlg_image_viewer.set_loading(False)

    def _failed(self, message: str) -> None:
        self._loaded()
        self.log(
            message=message,
            log_level=Qgis.MessageLevel.Critical,
            push=True,
            duration=5,
        )

    def show_picture(self, picture, then=None) -> None:
        """Show a picture, at once when its image is already there.

        :param then: called when it is on screen
        """
        ticket = self._start_loading()
        url = picture.get_url()

        def with_image(pixmap) -> None:
            if ticket != self._asked_picture:
                return
            if pixmap is None:
                self._failed(
                    self.tr(
                        "The picture could not be loaded: check the instance and "
                        "your network connection."
                    )
                )
                return
            self.remember_pixmap(url, pixmap)
            self._loaded()
            self.display_image(picture, pixmap)
            if then is not None:
                then()

        self.log(
            message=self.tr(f"Getting image from URL: {url}"),
            log_level=Qgis.MessageLevel.Info,
        )
        pixmap = self.pixmaps.get(url)
        if pixmap is not None:
            with_image(pixmap)
        else:
            self.api_client.request_image(url, with_image)

    def _count_pictures(self, picture) -> int:
        """Pictures of the sequence, 0 until it has been read."""
        sequence_id = picture.get_sequence_id()
        if not sequence_id:
            return 0
        known = self._sequences.get(sequence_id)
        if known is not None:
            return known.get_pictures_count()

        def read(sequence) -> None:
            if sequence is None:
                return
            self._sequences[sequence_id] = sequence
            shown = self.current_picture
            if shown is not None and shown.get_sequence_id() == sequence_id:
                self.dlg_image_viewer.set_content_infos(
                    shown, sequence.get_pictures_count()
                )

        self.api_client.request_sequence(sequence_id, read)
        return 0

    def display_image(self, picture, image_pixmap) -> None:
        """
        Displays a picture in the image viewer, updates sequence information,
        and creates map markers for the image location.
        """
        # the picture and its pixmap change together: aims are read from both
        self.current_picture = picture
        self._show_image_viewer()
        self.dlg_image_viewer.set_content_infos(picture, self._count_pictures(picture))

        # keep the decoded picture around: the digitizing second view needs it
        self.current_pixmap = image_pixmap
        settle = getattr(picture, "settle_field", None)
        if settle is not None:
            settle(image_pixmap.width(), image_pixmap.height())
        self.current_field_of_view = self.current_picture.get_field_of_view()

        self.log_picture_geometry(image_pixmap)

        # Display image in the viewer dialog without given bearing
        self.log(
            message=f"Image field of view: {self.current_picture.get_field_of_view()}",
            log_level=Qgis.MessageLevel.Info,
        )
        self.dlg_image_viewer.set_pixmap(
            image_pixmap, self.current_picture.get_field_of_view()
        )

        # Compute bearing using the forward segment when available.
        # On the last image of a sequence, fallback to previous -> current segment.
        road_bearing = self.compute_bearing(
            self.current_picture.get_geom(),
            self.current_picture.get_next_geom(),
        )
        if road_bearing is None:
            road_bearing = self.compute_bearing(
                self.current_picture.get_previous_geom(),
                self.current_picture.get_geom(),
            )

        # Azimuth of the centre column of the picture. This is the anchor every
        # aim is measured from, so it must be set on every picture and never
        # inherited from the previous one: `view:azimuth` when the instance
        # publishes it, the road bearing otherwise.
        picture_heading = self.current_picture.get_heading()
        if picture_heading is not None:
            reference_heading = float(picture_heading)
        elif road_bearing is not None:
            reference_heading = float(road_bearing)
        else:
            reference_heading = 0.0
            self.log(
                message=self.tr(
                    "Picture {} has neither an azimuth nor a computable road "
                    "bearing: aiming would be unreliable."
                ).format(self.current_picture.get_id()),
                log_level=Qgis.MessageLevel.Warning,
            )
        self.dlg_image_viewer.pano_widget.initial_heading = reference_heading
        self.dlg_image_viewer.initial_orientation = (
            road_bearing if road_bearing is not None else reference_heading
        )
        self.log(
            message=f"Road bearing: {road_bearing}, Picture heading: {self.current_picture.get_heading()}",
            log_level=Qgis.MessageLevel.Info,
        )

        display_heading = self.current_heading
        if display_heading is None:
            display_heading = road_bearing
        if display_heading is None:
            display_heading = self.current_picture.get_heading()
        if display_heading is None:
            display_heading = self.dlg_image_viewer.pano_widget.initial_heading

        # Center image to the road bearing or the heading explicitely changed by user
        self.dlg_image_viewer.pano_widget.center_on_heading(display_heading)

        # Create marker for the picture location
        marker_point = self.get_current_picture_canvas_point()
        if marker_point is None:
            self.clear_markers()
            self.pictureDisplayed.emit(self.current_picture)
            self.look_around()
            return

        self.marker_triangle.setVisible(True)
        self.marker_circle.setVisible(True)
        self.marker_triangle.setCenter(marker_point)
        self.marker_circle.setCenter(marker_point)
        self.marker_triangle.setIconSize(30)
        self.marker_circle.setIconSize(20)
        self.marker_triangle.setColor(QColor(255, 255, 255))
        self.marker_circle.setColor(QColor(255, 255, 255))
        self.marker_triangle.setFillColor(QColor(26, 35, 126))
        self.marker_circle.setFillColor(QColor(30, 136, 229))
        self.marker_triangle.setIconType(
            QgsVertexMarker.IconType.ICON_INVERTED_TRIANGLE
        )
        self.marker_circle.setIconType(QgsVertexMarker.IconType.ICON_CIRCLE)

        # Set rotation of the map marker to the road bearing
        self.marker_triangle.setRotation(float(display_heading))
        self.marker_triangle.setPenWidth(2)
        self.marker_circle.setPenWidth(2)
        self.marker_triangle.setZValue(1000)
        self.marker_circle.setZValue(1001)

        # let the digitizing workflow know which picture is on screen
        self.pictureDisplayed.emit(self.current_picture)
        self.look_around()

    # -- several campaigns at the same place ---------------------------------

    def look_around(self) -> None:
        """Ask for the pictures around the one on screen."""
        picture = self.current_picture
        self.nearby = []
        self.dlg_image_viewer.set_surroundings([])

        def done(pictures) -> None:
            shown = self.current_picture
            if pictures is None or shown is None or shown.get_id() != picture.get_id():
                return
            self.nearby = pictures
            self.show_surroundings()

        self.api_client.request_nearby(picture.get_geom(), AROUND_M, done)

    def show_surroundings(self) -> None:
        current = self.current_picture
        others = per_campaign(self.nearby, current)
        dates = sorted([current] + others, key=day_of, reverse=True)
        straight = self.straight_ahead()
        self.dlg_image_viewer.set_surroundings(
            [
                (
                    f"{picture.get_date()} · {picture.get_author() or ''}".strip(" ·"),
                    picture.get_id(),
                )
                for picture in dates
            ],
            current.get_id(),
            (
                self.tr("Go straight on ({0})").format(straight.get_date())
                if straight is not None
                else ""
            ),
        )

    def travel_bearing(self) -> float | None:
        """Where the sequence was heading when it reached the picture."""
        current = self.current_picture
        bearing = self.compute_bearing(current.previous_geom, current.get_geom())
        if bearing is None:
            bearing = self.compute_bearing(current.get_geom(), current.next_geom)
        return bearing

    def straight_ahead(self):
        """Another sequence to follow, when this one stops or turns away."""
        current = self.current_picture
        travel = self.travel_bearing()
        if travel is None:
            return None
        onward = self.compute_bearing(current.get_geom(), current.next_geom)
        if current.get_next() and (
            onward is None or angle_between(onward, travel) <= AHEAD_DEG
        ):
            return None
        return ahead(self.nearby, current, travel)

    def open_picture(self, picture_id: str, azimuth=None, elevation=None) -> None:
        """Show a picture by its id, turned towards what is asked about."""

        def done(picture, pixmap) -> None:
            if picture is None:  # not served by this instance: the web knows
                url = f"https://explore.panoramax.fr?pic={picture_id}"
                QDesktopServices.openUrl(QUrl(url))
                return
            self.dlg_image_viewer.show()
            self.dlg_image_viewer.raise_()
            if azimuth is None:
                self.show_picture(picture)
                return
            view = self.dlg_image_viewer.pano_widget
            self.show_picture(
                picture, lambda: view.center_on_direction(azimuth, elevation)
            )

        self.request_picture_by_id(picture_id, done)

    def show_date(self, index: int) -> None:
        """Another campaign, at the same place."""
        wanted = self.dlg_image_viewer.cbo_dates.itemData(index)
        picture = next((p for p in self.nearby if p.get_id() == wanted), None)
        if picture is not None and picture.get_id() != self.current_picture.get_id():
            self.show_picture(picture)

    def go_straight(self, *_args) -> None:
        picture = self.straight_ahead()
        if picture is not None:
            self.jump(picture)

    def jump(self, picture) -> None:
        """Go on in another sequence, and say so."""
        self.show_picture(picture)
        self.log(
            message=self.tr("Another campaign: {0}").format(picture.get_date()),
            log_level=Qgis.MessageLevel.Info,
            push=True,
            duration=4,
        )

    def compute_bearing(self, point1, point2):
        """
        Computes the bearing between two points.

        If either point is None, returns None.

        :param point1: First point as QgsPointXY
        :param point2: Second point as QgsPointXY
        :return: Bearing in degrees, or None if either point is None
        """
        if point1 is None or point2 is None:
            return None

        distance_area = QgsDistanceArea()
        context = QgsCoordinateTransformContext()
        distance_area.setSourceCrs(
            QgsCoordinateReferenceSystem("EPSG:4326"), context
        )  # WGS84
        # without an ellipsoid the bearing is computed flat on lon/lat degrees,
        # which is off by more than 10 degrees at French latitudes
        distance_area.setEllipsoid("WGS84")

        bearing = math.degrees(distance_area.bearing(point1, point2)) % 360
        return bearing

    def on_btn_next_clicked(self):
        """Handle next button click."""
        self.nav_to(DlgImageViewer.Direction.NEXT)

    def on_btn_previous_clicked(self):
        """Handle previous button click."""
        self.nav_to(DlgImageViewer.Direction.PREVIOUS)

    def on_btn_center_map_clicked(self):
        """Recenter the map on the displayed picture."""
        picture_point = self.get_current_picture_canvas_point()
        if picture_point is None:
            self.log(
                message=self.tr("No picture location available to center the map"),
                log_level=Qgis.MessageLevel.Info,
                push=True,
                duration=5,
            )
            return

        self.canvas().setCenter(picture_point)
        self.canvas().refresh()

    def nav_to(self, direction: DlgImageViewer.Direction) -> None:
        """
        Navigate to the next or previous picture in the sequence.
        :param direction: direction
        :type direction: DlgImageViewer.Direction
        If no picture is available in the sequence, logs a message and returns.
        :return: None
        :rtype: None
        """
        new_picture_id = None
        if direction == DlgImageViewer.Direction.NEXT:
            new_picture_id = self.current_picture.get_next()
        elif direction == DlgImageViewer.Direction.PREVIOUS:
            new_picture_id = self.current_picture.get_previous()
        else:
            self.log(
                message=f"Unknown direction: {direction}",
                log_level=Qgis.MessageLevel.Critical,
                push=True,
                duration=5,
            )
            return

        if not new_picture_id:
            bearing = self.travel_bearing()
            if bearing is None:
                return
            if direction == DlgImageViewer.Direction.PREVIOUS:
                bearing = (bearing + 180) % 360
            further = ahead(self.nearby, self.current_picture, bearing)
            if further is not None:
                self.jump(further)
            return

        if getattr(self, "loading", False):
            return  # the arrow is pressed faster than the pictures arrive
        ticket = self._start_loading()

        def read(picture, pixmap) -> None:
            if ticket != self._asked_picture:
                return
            if picture is None:
                self._failed(
                    self.tr(
                        "The picture could not be loaded: check the instance and "
                        "your network connection."
                    )
                )
                return
            self.remember_pixmap(picture.get_url(), pixmap)
            self.show_picture(picture)

        self.api_client.request_picture(
            new_picture_id,
            self.current_picture.get_sequence_id(),
            read,
            cached=self.pixmaps.get,
        )

    def _show_image_viewer(self) -> None:
        """Add the image viewer to the dock area and display it"""
        if (
            self.iface.mainWindow().dockWidgetArea(self.dlg_image_viewer)
            == Qt.DockWidgetArea.NoDockWidgetArea
        ):
            self.iface.addDockWidget(self.imageViewerDockArea, self.dlg_image_viewer)
            if self.imageViewerDockArea == Qt.DockWidgetArea.BottomDockWidgetArea:
                window = self.iface.mainWindow()
                window.resizeDocks(
                    [self.dlg_image_viewer],
                    [int(window.height() * 0.5)],
                    Qt.Orientation.Vertical,
                )

        self.dlg_image_viewer.show()

    def activate(self) -> None:
        """Activate the custom map tool

        1. Add the panoramax layer if it does not exist
        2. Add the image viewer to the dock area if missing
        """
        self.canvas().setCursor(Qt.CursorShape.ArrowCursor)
        self.log(
            message=self.tr("Panoramax map tool activated"),
            log_level=Qgis.MessageLevel.Info,
        )
        self.current_heading = None

        # Create the panoramax layer of the selected instance if it is missing
        self.ensure_tile_layer()

        self._show_image_viewer()

    def deactivate(self):
        """Deactivate the custom map tool"""
        self.log(
            message=self.tr("Panoramax map tool deactivated"),
            log_level=Qgis.MessageLevel.Info,
        )
        self.current_heading = None
        super().deactivate()

    def cleanup(self):
        """Release resources used by the map tool."""
        self._asked_picture += 1  # what still arrives is for nobody
        if self.dlg_image_viewer:
            self.iface.removeDockWidget(self.dlg_image_viewer)
