#! python3  # noqa: E265

"""State machine driving the digitizing of objects seen in Panoramax pictures.

A vertex is obtained from two sightings taken in two different pictures, or,
for a point lying on the ground, from a single sighting and a terrain model. An
optional further sighting, aimed at the top of the object in one of those two
pictures, yields its height and therefore its Z.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from enum import Enum, auto

from qgis.core import QgsPointXY
from qgis.PyQt.QtCore import QObject, pyqtSignal

from panoramax2vector.logic.locate import locate
from panoramax2vector.logic.photogrammetry import (
    DEFAULT_ANGULAR_ACCURACY_DEG,
    DEFAULT_POSITION_ACCURACY_M,
    Sighting,
    TriangulationResult,
    compute_height,
)

#: Camera height assumed until the operator measures or sets it.
DEFAULT_CAMERA_HEIGHT_M: float = 2.0
#: a top this far beside the vertical of the foot is reported
LEANING_M = 0.15
LEANING_PART = 0.08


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
    ground_source: str = ""
    notes: list[str] = field(default_factory=list)
    #: the aim at the top, when the height was measured
    top: Sighting | None = None
    #: a height measured from the form is an attribute: Z stays at the foot
    height_in_z: bool = True
    #: uncertainty along the ray of a single aim, in meters
    radial: float | None = None
    #: aims added to check the position, which can be taken back
    checks: int = 0

    @property
    def z(self) -> float:
        """Z of the vertex: ground elevation when known, plus object height."""
        base = self.ground_elevation if self.ground_elevation is not None else 0.0
        return base + ((self.height or 0.0) if self.height_in_z else 0.0)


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
        #: how a surface of three corners is closed, empty when it is not
        self.shape: str = ""
        #: the corners as aimed, when the shape replaced them
        self._as_aimed: list[Vertex] = []
        #: the target takes a single point: no further aim once it is located
        self.single_point: bool = False
        #: locate ground points from one aim instead of two
        self.single_aim: bool = False
        #: height of the camera above the ground, used by single aims
        self.camera_height: float = DEFAULT_CAMERA_HEIGHT_M
        #: point being aimed at again, the last one when None
        self.refining: int | None = None
        #: callable returning (altitudes, source name) for a list of points
        self.terrain = None
        #: computes a position from aims; the plugin runs it through Processing
        self.solver = locate

    # -- lifecycle ---------------------------------------------------------

    def start(self) -> None:
        """Begin a new feature."""
        self.vertices, self.shape, self._as_aimed = [], "", []
        self.pending = self.refining = None
        self.state = SessionState.AWAIT_FIRST
        self.changed.emit()

    def abort(self) -> None:
        """Drop everything and go back to idle."""
        self.vertices, self.shape, self._as_aimed = [], "", []
        self.pending = self.refining = None
        self.state = SessionState.IDLE
        self.changed.emit()

    @property
    def is_active(self) -> bool:
        return self.state is not SessionState.IDLE

    @property
    def last_vertex(self) -> Vertex | None:
        return self.vertices[-1] if self.vertices else None

    @property
    def refined_vertex(self) -> Vertex | None:
        """The point one more aim goes to."""
        if self.refining is not None and 0 <= self.refining < len(self.vertices):
            return self.vertices[self.refining]
        return self.last_vertex

    # -- sightings ---------------------------------------------------------

    def add_sighting(self, sighting: Sighting) -> bool:
        """Feed a new aim into the session.

        :param sighting: aim performed by the operator
        :return: ``True`` when the aim was accepted
        """
        if self.state is SessionState.IDLE:
            return False
        if self.state is SessionState.AWAIT_FIRST:
            # one point only: every further click makes it better
            if self.single_point and self.vertices:
                return self._store_refinement(sighting)
            if self.single_aim:
                return self._store_single(sighting)
            return self._store_first(sighting)
        if self.state is SessionState.AWAIT_SECOND:
            return self._store_second(sighting)
        if self.state is SessionState.AWAIT_REFINE:
            return self._store_refinement(sighting)
        return self._store_apex(sighting)

    def take(self, sightings: list) -> bool:
        """The first vertex from aims already taken, those of a detection."""
        if self.state is not SessionState.AWAIT_FIRST or self.vertices:
            return False
        located = self._solve(sightings)
        if located.result is None:
            self.message.emit(located.error, True)
            return False
        vertex = self._vertex(located, list(sightings))
        self.vertices.append(vertex)
        self.shape = ""
        self.vertexAdded.emit(vertex)
        self.changed.emit()
        return True

    # -- corners which cannot be aimed at twice, or at all -----------------

    def ground_pending(self) -> bool:
        """The point waiting for its second aim is on the ground: one aim does."""
        if self.state is not SessionState.AWAIT_SECOND or self.pending is None:
            return False
        sighting, self.pending = self.pending, None
        self.state = SessionState.AWAIT_FIRST
        if self._store_single(sighting):
            return True
        self.pending, self.state = sighting, SessionState.AWAIT_SECOND
        return False

    def close_shape(self, shape: str) -> bool:
        """Three corners are known: the surface is closed with this shape.

        When one picture shows all three, they are placed from it alone: its
        errors move the three together and leave the shape as it is.
        """
        if self.state is not SessionState.AWAIT_FIRST or len(self.vertices) != 3:
            return False
        self.open_shape()
        together = self._from_one_picture()
        if together:
            self._as_aimed, self.vertices = self.vertices, together
        self.shape = shape
        self.changed.emit()
        return True

    def open_shape(self) -> None:
        """Back to the corners as they were aimed."""
        if self._as_aimed:
            self.vertices = self._as_aimed
        self.shape, self._as_aimed = "", []

    def _from_one_picture(self) -> list:
        """The corners placed from a picture showing them all, else nothing.

        The nearest such picture wins. Nothing changes when each corner already
        has this single aim.
        """
        aims = [
            {sighting.picture_id: sighting for sighting in vertex.sightings}
            for vertex in self.vertices
        ]
        common = set.intersection(*(set(corner) for corner in aims))
        if all(len(corner) == 1 for corner in aims):
            return []
        best, reach = [], None
        for picture in sorted(common):
            found = [
                (self._solve([corner[picture]]), corner[picture]) for corner in aims
            ]
            if any(located.result is None for located, _ in found):
                continue
            total = sum(located.result.distances[0] for located, _ in found)
            if reach is None or total < reach:
                reach = total
                best = [
                    replace(
                        vertex,
                        point=located.result.point,
                        result=located.result,
                        sightings=[sighting],
                        camera_height=located.camera_height,
                        ground_elevation=located.ground_elevation,
                        ground_source=located.ground_source,
                        notes=list(located.notes),
                        radial=located.radial,
                        checks=0,
                    )
                    for vertex, (located, sighting) in zip(self.vertices, found)
                ]
        return best

    # -- computation -------------------------------------------------------

    def locate(self, sightings: list):
        """Where these aims put a point, without touching the object."""
        return self._solve(sightings)

    def _solve(self, sightings: list):
        return self.solver(
            sightings,
            angular_accuracy=self.angular_accuracy,
            position_accuracy=self.position_accuracy,
            camera_height=self.camera_height,
            terrain=self.terrain,
        )

    @staticmethod
    def _vertex(located, sightings: list) -> Vertex:
        return Vertex(
            point=located.result.point,
            result=located.result,
            sightings=sightings,
            camera_height=located.camera_height,
            ground_elevation=located.ground_elevation,
            ground_source=located.ground_source,
            notes=list(located.notes),
            radial=located.radial,
        )

    def _store_single(self, sighting: Sighting) -> bool:
        """Locate the foot of an object where the aim meets the terrain."""
        located = self._solve([sighting])
        if located.result is None:
            self.message.emit(located.error, True)
            return False

        vertex = self._vertex(located, [sighting])
        warnings = located.result.warnings
        self.open_shape()
        self.vertices.append(vertex)
        self.state = (
            SessionState.AWAIT_APEX if self.measure_height else SessionState.AWAIT_FIRST
        )
        text = self.tr(
            "Vertex {} on the ground, {:.1f} m away (± {:.1f} m along the aim)."
        ).format(len(self.vertices), located.result.distances[0], located.radial)
        if self.measure_height:
            text += " " + self.tr("Now aim at the top of the object.")
        self.message.emit(" ".join([text] + warnings), bool(warnings))
        self.vertexAdded.emit(vertex)
        self.changed.emit()
        return True

    def _store_first(self, sighting: Sighting) -> bool:
        self.pending = sighting
        self.state = SessionState.AWAIT_SECOND
        self.message.emit(
            self.tr(
                "Aim 1: azimuth {:.0f}°, elevation {:+.1f}°. Check on the map that the "
                "orange ray points at the object, then aim at it from another picture."
            ).format(sighting.azimuth, sighting.elevation),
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
                self.tr(
                    "The second aim must come from another picture: move with the arrows."
                ),
                True,
            )
            return False

        located = self._solve([self.pending, sighting])
        if located.result is None:
            self.message.emit(located.error, True)
            return False
        result = located.result
        vertex = self._vertex(located, [self.pending, sighting])

        self.open_shape()
        self.vertices.append(vertex)
        self.pending = None
        self.state = (
            SessionState.AWAIT_APEX if self.measure_height else SessionState.AWAIT_FIRST
        )
        if self.measure_height:
            # the instruction says what to click: only a weak intersection here
            self.message.emit(" ".join(vertex.notes), bool(vertex.notes))
        elif vertex.notes:
            # a weak intersection deserves better than a neutral banner
            self.message.emit(
                self.tr("Vertex {} located, but not reliable (± {:.1f} m): {}").format(
                    len(self.vertices),
                    result.horizontal_accuracy,
                    " ".join(vertex.notes),
                ),
                True,
            )
        else:
            self.message.emit(
                self.tr("Vertex {} located (± {:.1f} m).").format(
                    len(self.vertices), result.horizontal_accuracy
                ),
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
        if not self._set_height(vertex, sighting):
            return False
        self.state = SessionState.AWAIT_FIRST
        self.changed.emit()
        return True

    def ask_top(self) -> bool:
        """Ask for the top of the last point, located before it was wanted."""
        if not self.vertices or self.vertices[-1].height is not None:
            return False
        self.pending = self.refining = None
        self.state = SessionState.AWAIT_APEX
        self.message.emit("", False)  # the instruction says what to click
        self.changed.emit()
        return True

    def measure_top(self, sighting: Sighting) -> float | None:
        """Height of an object already located, from one more aim at its top.

        With several vertices, the one whose foot was aimed closest to the same
        direction in that picture. Z is not touched.

        :return: the height in meters, ``None`` when the aim cannot be used
        """
        aimed = [
            (abs((base.azimuth - sighting.azimuth + 180) % 360 - 180), number, vertex)
            for number, vertex in enumerate(self.vertices)
            for base in vertex.sightings
            if base.picture_id == sighting.picture_id
        ]
        vertex = min(aimed, key=lambda item: item[:2])[2] if aimed else None
        if not self._set_height(vertex or self.last_vertex, sighting):
            return None
        vertex.height_in_z = False
        self.changed.emit()
        return vertex.height

    def _set_height(self, vertex: Vertex | None, sighting: Sighting) -> bool:
        index = None
        for position, base in enumerate(vertex.sightings if vertex else []):
            if base.picture_id == sighting.picture_id:
                index = position
                break
        if index is None:
            text = self.tr(
                "The top must be aimed at from one of the two pictures used for this point."
            )
            if vertex is not None and len(vertex.sightings) == 1:
                text = self.tr(
                    "The top must be aimed at on the picture used for this point."
                )
            self.message.emit(text, True)
            return False

        distance = vertex.result.distances[index]
        height = compute_height(
            distance, vertex.sightings[index].elevation, sighting.elevation
        )
        if height <= 0:
            self.message.emit(
                self.tr("The top aimed at is below the base: check your two aims."),
                True,
            )
            return False

        vertex.height = height
        vertex.top = sighting
        if vertex.radial is None:
            accuracy = _height_accuracy(distance, vertex.result, height)
        else:
            # one aim: the GPS error moves camera and object together, only the
            # distance between them and the two pointings matter
            accuracy = height * vertex.radial / distance + distance * math.radians(
                self.angular_accuracy
            )
        text = self.tr("Height measured: {:.2f} m (± {:.2f} m).").format(
            height, accuracy
        )
        # how far the aim at the top passes beside the vertical of the foot
        turn = (sighting.azimuth - vertex.sightings[index].azimuth + 180) % 360 - 180
        aside = distance * abs(math.sin(math.radians(turn)))
        leaning = aside > max(LEANING_M, LEANING_PART * height)
        if leaning:
            text += " " + self.tr(
                "The top is {:.1f} m aside from the vertical of the foot: leaning "
                "object, or another detail."
            ).format(aside)
        self.message.emit(text, leaning)
        return True

    # -- undo --------------------------------------------------------------

    def start_refinement(self, index: int | None = None) -> bool:
        """Ask for one more aim on a vertex, the last one by default.

        A point half aimed at is kept: its first aim waits meanwhile.

        Two rays always meet somewhere, so a pair cannot contradict itself. A
        third aim over-determines the position: it averages out the pointing
        noise and, above all, produces a residual that exposes an aim which
        does not belong with the others.
        """
        if not self.vertices:
            self.message.emit(self.tr("No vertex to refine yet."), True)
            return False
        self.refining = index if isinstance(index, int) else None
        if isinstance(self.refining, bool):  # a button saying it was clicked
            self.refining = None
        self.state = SessionState.AWAIT_REFINE
        self.message.emit(
            self.tr(
                "Aim at the same point once more, from another picture: move with "
                "the arrows."
            ),
            False,
        )
        self.changed.emit()
        return True

    def _store_refinement(self, sighting: Sighting) -> bool:
        """Add a sighting to a vertex and adjust it again."""
        vertex = self.refined_vertex
        if vertex is None:
            self.state = SessionState.AWAIT_FIRST
            self.changed.emit()
            return False

        previous = vertex.result.horizontal_accuracy
        candidates = vertex.sightings + [sighting]
        if not self._adjust(vertex, candidates, previous):
            return False
        vertex.checks += 1
        self._resume()
        self.changed.emit()
        return True

    def remove_last_aim(self) -> bool:
        """Take back the last checking aim of the last vertex."""
        vertex = self.last_vertex
        if vertex is None or not vertex.checks:
            return False
        previous = vertex.result.horizontal_accuracy
        if not self._adjust(vertex, vertex.sightings[:-1], previous):
            return False
        vertex.checks -= 1
        self.state = SessionState.AWAIT_FIRST
        self.changed.emit()
        return True

    def _adjust(self, vertex: Vertex, sightings: list, previous: float) -> bool:
        """Locate a vertex again from another set of aims."""
        located = self._solve(sightings)
        if located.result is None:
            self.message.emit(located.error, True)
            return False
        result = located.result

        vertex.sightings = sightings
        vertex.result = result
        vertex.point = result.point
        vertex.notes = list(located.notes)
        vertex.radial = located.radial
        vertex.camera_height = located.camera_height
        vertex.ground_elevation = located.ground_elevation
        vertex.ground_source = located.ground_source

        # the aim at the top still holds: the distance it is read at has moved
        top, in_z = vertex.top, vertex.height_in_z
        vertex.height, vertex.top, vertex.height_in_z = None, None, True
        if top is not None and self._set_height(vertex, top):
            vertex.height_in_z = in_z

        self.message.emit(
            self.tr(
                "Position adjusted on {} aims: ± {:.1f} m (before: ± {:.1f} m)."
            ).format(len(sightings), result.horizontal_accuracy, previous)
            + "".join(f" {warning}" for warning in result.warnings),
            bool(result.warnings),
        )
        return True

    def cancel_pending(self) -> None:
        """Forget the sighting currently waiting for its counterpart."""
        if self.state is SessionState.AWAIT_REFINE:
            self._resume()
        elif self.state is SessionState.AWAIT_APEX:
            self.state = SessionState.AWAIT_FIRST
        else:
            self.pending = None
            self.state = SessionState.AWAIT_FIRST
        self.changed.emit()

    def _resume(self) -> None:
        """Back to where the operator was before aiming at a point again."""
        self.refining = None
        last = self.last_vertex
        if self.pending:
            self.state = SessionState.AWAIT_SECOND
        elif self.measure_height and last is not None and last.height is None:
            self.state = SessionState.AWAIT_APEX
        else:
            self.state = SessionState.AWAIT_FIRST

    def remove_last_vertex(self) -> None:
        """Drop the last computed vertex, or first the one deduced."""
        if self.shape:
            self.open_shape()
            self.changed.emit()
            return
        if self.vertices:
            self.vertices.pop()
        self.pending = self.refining = None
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
