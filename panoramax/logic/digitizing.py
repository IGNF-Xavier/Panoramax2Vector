#! python3  # noqa: E265

"""State machine driving the digitizing of objects seen in Panoramax pictures.

A vertex is obtained from two sightings taken in two different pictures. An
optional third sighting, aimed at the top of the object in one of those two
pictures, yields its height and therefore its Z.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto

from qgis.core import QgsPointXY
from qgis.PyQt.QtCore import QObject, pyqtSignal

from panoramax.logic.photogrammetry import (
    DEFAULT_ANGULAR_ACCURACY_DEG,
    DEFAULT_POSITION_ACCURACY_M,
    Sighting,
    TriangulationError,
    TriangulationResult,
    camera_height_above_base,
    compute_height,
    triangulate_many,
    is_camera_height_plausible,
    triangulate,
)


class SessionState(Enum):
    """Where the operator stands in the capture of the current vertex."""

    IDLE = auto()
    AWAIT_FIRST = auto()
    AWAIT_SECOND = auto()
    AWAIT_APEX = auto()
    AWAIT_REFINE = auto()


@dataclass
class Vertex:
    """A vertex located by triangulation, ready to feed a geometry."""

    point: QgsPointXY
    result: TriangulationResult
    sightings: list
    height: float | None = None
    camera_height: float | None = None
    ground_elevation: float | None = None
    notes: list[str] = field(default_factory=list)

    @property
    def z(self) -> float:
        """Z of the vertex: ground elevation when known, plus object height."""
        base = self.ground_elevation if self.ground_elevation is not None else 0.0
        return base + (self.height or 0.0)


class DigitizingSession(QObject):
    """Accumulates sightings and turns them into vertices."""

    changed = pyqtSignal()
    vertexAdded = pyqtSignal(object)
    message = pyqtSignal(str, bool)  # text, is_error

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.state: SessionState = SessionState.IDLE
        self.vertices: list[Vertex] = []
        self.pending: Sighting | None = None
        self.measure_height: bool = False
        self.angular_accuracy: float = DEFAULT_ANGULAR_ACCURACY_DEG
        self.position_accuracy: float = DEFAULT_POSITION_ACCURACY_M

    # -- lifecycle ---------------------------------------------------------

    def start(self) -> None:
        """Begin a new feature."""
        self.vertices = []
        self.pending = None
        self.state = SessionState.AWAIT_FIRST
        self.changed.emit()

    def abort(self) -> None:
        """Drop everything and go back to idle."""
        self.vertices = []
        self.pending = None
        self.state = SessionState.IDLE
        self.changed.emit()

    @property
    def is_active(self) -> bool:
        return self.state is not SessionState.IDLE

    @property
    def last_vertex(self) -> Vertex | None:
        return self.vertices[-1] if self.vertices else None

    # -- sightings ---------------------------------------------------------

    def add_sighting(self, sighting: Sighting) -> bool:
        """Feed a new aim into the session.

        :param sighting: aim performed by the operator
        :return: ``True`` when the aim was accepted
        """
        if self.state is SessionState.IDLE:
            return False
        if self.state is SessionState.AWAIT_FIRST:
            return self._store_first(sighting)
        if self.state is SessionState.AWAIT_SECOND:
            return self._store_second(sighting)
        if self.state is SessionState.AWAIT_REFINE:
            return self._store_refinement(sighting)
        return self._store_apex(sighting)

    def _store_first(self, sighting: Sighting) -> bool:
        self.pending = sighting
        self.state = SessionState.AWAIT_SECOND
        self.message.emit(
            "Visée 1 : azimut %.0f°, site %+.1f°. Vérifiez sur la carte que le "
            "rayon orange pointe bien vers l'objet, puis visez-le depuis une "
            "autre prise de vue." % (sighting.azimuth, sighting.elevation),
            False,
        )
        self.changed.emit()
        return True

    def _store_second(self, sighting: Sighting) -> bool:
        if self.pending is None:
            self.state = SessionState.AWAIT_FIRST
            self.changed.emit()
            return False
        if sighting.picture_id == self.pending.picture_id:
            self.message.emit(
                "La seconde visée doit être faite depuis une autre prise de "
                "vue : utilisez les flèches de navigation.",
                True,
            )
            return False

        try:
            result = triangulate(
                self.pending,
                sighting,
                angular_accuracy=self.angular_accuracy,
                position_accuracy=self.position_accuracy,
            )
        except TriangulationError as error:
            self.message.emit(str(error), True)
            return False

        vertex = Vertex(
            point=result.point,
            result=result,
            sightings=[self.pending, sighting],
            notes=list(result.warnings),
        )

        # free plausibility check on the camera mounting height
        closest = 0 if result.distances[0] <= result.distances[1] else 1
        camera_height = camera_height_above_base(
            result.distances[closest], vertex.sightings[closest].elevation
        )
        vertex.camera_height = camera_height
        if not is_camera_height_plausible(camera_height):
            vertex.notes.append(
                "Hauteur de caméra déduite inhabituelle "
                f"({camera_height:.1f} m) : les deux visées ne portent "
                "peut-être pas sur le même point."
            )

        self.vertices.append(vertex)
        self.pending = None
        self.state = (
            SessionState.AWAIT_APEX if self.measure_height else SessionState.AWAIT_FIRST
        )
        if self.measure_height:
            self.message.emit(
                "Sommet n°%d positionné. Visez maintenant le haut de l'objet "
                "pour en déduire la hauteur." % len(self.vertices),
                False,
            )
        elif vertex.notes:
            # a weak intersection deserves better than a neutral banner
            self.message.emit(
                "Sommet n°%d positionné, mais peu fiable (± %.1f m) : %s"
                % (
                    len(self.vertices),
                    result.horizontal_accuracy,
                    " ".join(vertex.notes),
                ),
                True,
            )
        else:
            self.message.emit(
                "Sommet n°%d positionné (± %.1f m)."
                % (len(self.vertices), result.horizontal_accuracy),
                False,
            )
        self.vertexAdded.emit(vertex)
        self.changed.emit()
        return True

    def _store_apex(self, sighting: Sighting) -> bool:
        vertex = self.last_vertex
        if vertex is None:
            self.state = SessionState.AWAIT_FIRST
            self.changed.emit()
            return False

        index = None
        for position, base in enumerate(vertex.sightings):
            if base.picture_id == sighting.picture_id:
                index = position
                break
        if index is None:
            self.message.emit(
                "La visée du sommet doit être faite depuis l'une des deux "
                "prises de vue utilisées pour ce point.",
                True,
            )
            return False

        distance = vertex.result.distances[index]
        height = compute_height(
            distance, vertex.sightings[index].elevation, sighting.elevation
        )
        if height <= 0:
            self.message.emit(
                "Le sommet visé est plus bas que la base : vérifiez vos deux "
                "visées.",
                True,
            )
            return False

        vertex.height = height
        self.state = SessionState.AWAIT_FIRST
        self.message.emit(
            "Hauteur mesurée : %.2f m (± %.2f m)."
            % (height, _height_accuracy(distance, vertex.result, height)),
            False,
        )
        self.changed.emit()
        return True

    # -- undo --------------------------------------------------------------

    def start_refinement(self) -> bool:
        """Ask for one more aim on the last vertex.

        Two rays always meet somewhere, so a pair cannot contradict itself. A
        third aim over-determines the position: it averages out the pointing
        noise and, above all, produces a residual that exposes an aim which
        does not belong with the others.
        """
        if not self.vertices:
            self.message.emit("Aucun sommet à affiner pour l'instant.", True)
            return False
        self.state = SessionState.AWAIT_REFINE
        self.message.emit(
            "Visez à nouveau le sommet n°%d, depuis une prise de vue "
            "supplémentaire." % len(self.vertices),
            False,
        )
        self.changed.emit()
        return True

    def _store_refinement(self, sighting: Sighting) -> bool:
        """Add a sighting to the last vertex and adjust it again."""
        vertex = self.last_vertex
        if vertex is None:
            self.state = SessionState.AWAIT_FIRST
            self.changed.emit()
            return False

        candidates = vertex.sightings + [sighting]
        try:
            result = triangulate_many(
                candidates,
                angular_accuracy=self.angular_accuracy,
                position_accuracy=self.position_accuracy,
            )
        except TriangulationError as error:
            self.message.emit(str(error), True)
            return False

        previous = vertex.result.horizontal_accuracy
        vertex.sightings = candidates
        vertex.result = result
        vertex.point = result.point
        vertex.notes = list(result.warnings)
        vertex.height = None

        self.state = SessionState.AWAIT_FIRST
        self.message.emit(
            "Sommet n°%d ajusté sur %d visées : ± %.1f m (avant : ± %.1f m).%s"
            % (
                len(self.vertices),
                len(candidates),
                result.horizontal_accuracy,
                previous,
                " " + " ".join(result.warnings) if result.warnings else "",
            ),
            bool(result.warnings),
        )
        self.changed.emit()
        return True

    def cancel_pending(self) -> None:
        """Forget the sighting currently waiting for its counterpart."""
        if self.state in (SessionState.AWAIT_APEX, SessionState.AWAIT_REFINE):
            self.state = SessionState.AWAIT_FIRST
        else:
            self.pending = None
            self.state = SessionState.AWAIT_FIRST
        self.changed.emit()

    def remove_last_vertex(self) -> None:
        """Drop the last computed vertex."""
        if self.vertices:
            self.vertices.pop()
        self.pending = None
        self.state = SessionState.AWAIT_FIRST
        self.changed.emit()


def _height_accuracy(
    distance: float, result: TriangulationResult, height: float
) -> float:
    """Rough uncertainty of a measured height, in meters.

    The height is proportional to the horizontal distance, so it inherits its
    relative uncertainty, to which the pointing uncertainty is added.
    """
    if distance <= 0:
        return 0.0
    relative = result.horizontal_accuracy / distance
    return abs(height) * relative + 0.5
