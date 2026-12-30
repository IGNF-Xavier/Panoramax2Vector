"""The route of a sequence: distances, cuts, coverage, milestones, suspects."""

import math
import unittest

from panoramax2vector.logic import route, shift_math
from panoramax2vector.logic.route import EXTENDED, FRAMED, NOT_FIXED, RTK

START = (2.44, 48.86)
NORTH, EAST, SOUTH, WEST = (math.radians(a) for a in (0, 90, 180, 270))


class Walk:
    """Pictures taken while going along streets, one every 5 m and second."""

    def __init__(self, step: float = 5.0) -> None:
        self.step, self.place, self.time = step, START, 0.0
        self.shots = []
        self._shoot()

    def _shoot(self) -> None:
        self.shots.append(
            route.Shot(f"p{len(self.shots)}", *self.place, time=self.time)
        )

    def go(self, meters: float, bearing: float = NORTH) -> "Walk":
        for _ in range(round(meters / self.step)):
            self.place = shift_math.direct(self.place, self.step, bearing)
            self.time += 1.0
            self._shoot()
        return self

    def stand(self, seconds: float, noise: float = 1.0) -> "Walk":
        """Still, the position jittering; one picture at the end."""
        for index in range(6):
            self.time += seconds / 6
            jitter = shift_math.direct(self.place, noise, index * 2.0)
            self.shots.append(
                route.Shot(f"p{len(self.shots)}", *jitter, time=self.time)
            )
        return self

    def jump(self, meters: float, bearing: float = EAST) -> "Walk":
        self.place = shift_math.direct(self.place, meters, bearing)
        self.time += 1.0
        self._shoot()
        return self

    def steps(self) -> list:
        return route.walk(self.shots)


def mark(step, east=1.0, north=0.0, name="", **more) -> shift_math.Landmark:
    """A landmark measured from the picture of a step."""
    shot = step.shot
    return shift_math.Landmark(
        shot.lon,
        shot.lat,
        east,
        north,
        shot.id,
        more.pop("time", shot.time),
        id=name or f"r-{shot.id}",
        **more,
    )


def at(steps: list, along: float):
    return min(steps, key=lambda step: abs(step.along - along))


def state_at(steps: list, marks: list, along: float) -> str:
    states = route.coverage(steps, marks)
    return states[steps.index(at(steps, along))]


class TestWalk(unittest.TestCase):
    def test_a_picture_every_five_meters_and_a_red_light(self) -> None:
        steps = Walk().go(100).stand(90).go(100).steps()
        self.assertEqual({step.section for step in steps}, {0})
        self.assertAlmostEqual(steps[-1].along, 200, delta=3)

    def test_slow_pictures_add_up(self) -> None:
        steps = Walk(step=1.0).go(60).steps()
        self.assertAlmostEqual(steps[-1].along, 60, delta=3)

    def test_a_long_stop_cuts_the_route(self) -> None:
        steps = Walk().go(100).stand(900).go(100).steps()
        self.assertEqual(len(route.sections(steps)), 1)  # jitter every 150 s
        walk = Walk().go(100)
        walk.time += 900
        steps = walk.go(100).steps()
        self.assertEqual([len(part) for part in route.sections(steps)], [21, 20])

    def test_a_jump_cuts_the_route_without_being_travelled(self) -> None:
        steps = Walk().go(300).jump(80).go(300).steps()
        self.assertEqual(len(route.sections(steps)), 2)
        self.assertAlmostEqual(steps[-1].along, 600, delta=1)

    def test_a_way_back_is_another_stretch(self) -> None:
        steps = Walk().go(300).go(300, SOUTH).steps()
        self.assertAlmostEqual(steps[-1].along, 600, delta=1)
        there, back = at(steps, 100), at(steps, 500)
        self.assertLess(
            shift_math.inverse(
                (there.shot.lon, there.shot.lat), (back.shot.lon, back.shot.lat)
            )[0],
            1.0,
        )
        self.assertNotEqual(there.shot.id, back.shot.id)

    def test_a_loop_ends_where_it_began_not_at_its_start(self) -> None:
        walk = Walk().go(200).go(200, EAST).go(200, SOUTH).go(200, WEST)
        self.assertAlmostEqual(walk.steps()[-1].along, 800, delta=2)


class TestCoverage(unittest.TestCase):
    def test_framed_between_two_and_extended_beyond(self) -> None:
        steps = Walk().go(600).steps()
        marks = [mark(at(steps, 100)), mark(at(steps, 275))]
        self.assertEqual(state_at(steps, marks, 180), FRAMED)
        self.assertEqual(state_at(steps, marks, 50), EXTENDED)
        self.assertEqual(state_at(steps, marks, 350), EXTENDED)
        self.assertEqual(state_at(steps, marks, 590), NOT_FIXED)

    def test_two_landmarks_frame_up_to_two_hundred_meters(self) -> None:
        steps = Walk().go(400).steps()
        for apart, wanted in ((200, FRAMED), (205, EXTENDED)):
            marks = [mark(at(steps, 100)), mark(at(steps, 100 + apart))]
            self.assertEqual(state_at(steps, marks, 200), wanted, apart)

    def test_landmarks_800_meters_apart_leave_the_middle(self) -> None:
        steps = Walk().go(800).steps()
        marks = [mark(steps[0]), mark(steps[-1])]
        self.assertEqual(state_at(steps, marks, 150), EXTENDED)
        self.assertEqual(state_at(steps, marks, 400), NOT_FIXED)
        self.assertEqual(state_at(steps, marks, 650), EXTENDED)

    def test_reach_in_meters_and_in_seconds(self) -> None:
        # without time, in a straight line
        walk = Walk(step=1.0).go(210)
        steps = route.walk(
            [route.Shot(shot.id, shot.lon, shot.lat) for shot in walk.shots]
        )
        marks = [mark(steps[0], time=None)]
        states = route.coverage(steps, marks)
        self.assertEqual((states[199], states[201]), (EXTENDED, NOT_FIXED))
        # with time, by the clock
        here = walk.shots[0]
        for late, wanted in ((599, EXTENDED), (601, NOT_FIXED)):
            shots = [here, route.Shot("late", here.lon, here.lat, time=late)]
            steps = route.walk(shots)
            self.assertEqual(route.coverage(steps, [mark(steps[0])])[1], wanted)

    def test_nothing_frames_across_a_cut(self) -> None:
        steps = Walk().go(100).jump(60, NORTH).go(100).steps()
        marks = [mark(at(steps, 50)), mark(at(steps, 150))]
        self.assertEqual(state_at(steps, marks, 80), EXTENDED)
        self.assertEqual(state_at(steps, marks, 120), EXTENDED)

    def test_an_inactive_landmark_and_rtk(self) -> None:
        steps = Walk().go(100).steps()
        marks = [mark(steps[0], active=False)]
        self.assertEqual(set(route.coverage(steps, marks)), {NOT_FIXED})
        fixed = route.walk([route.Shot("a", *START, rtk=True)])
        self.assertEqual(route.coverage(fixed, []), [RTK])

    def test_the_tags_without_landmarks(self) -> None:
        shots = [
            route.Shot("a", *START),
            route.Shot("b", *START, tagged=True, tag_marks=1),
            route.Shot("c", *START, tagged=True, tag_marks=2),
        ]
        states = route.coverage(route.walk(shots), [])
        self.assertEqual(states, [NOT_FIXED, EXTENDED, FRAMED])

    def test_runs_share_the_point_where_the_colour_changes(self) -> None:
        steps = Walk().go(600).steps()
        marks = [mark(at(steps, 100)), mark(at(steps, 275))]
        found = route.runs(steps, route.coverage(steps, marks))
        self.assertEqual(
            [state for state, _points in found],
            [EXTENDED, FRAMED, EXTENDED, NOT_FIXED],
        )
        for (_, before), (_, after) in zip(found, found[1:]):
            self.assertEqual(before[-1], after[0])
        # and not across a cut
        cut = Walk().go(50).jump(80).go(50).steps()
        first, second = route.runs(cut, route.coverage(cut, []))
        self.assertNotEqual(first[1][-1], second[1][0])


class TestMilestones(unittest.TestCase):
    def places(self, steps, marks=()) -> list:
        states = route.coverage(steps, list(marks))
        return route.milestones(steps, states, list(marks))

    def test_every_175_meters(self) -> None:
        found = self.places(Walk().go(700).steps())
        self.assertEqual([round(one.along) for one in found], [0, 175, 350, 525, 700])
        self.assertEqual([one.number for one in found], [1, 2, 3, 4, 5])
        self.assertFalse(any(one.done or one.after_turn for one in found))

    def test_done_with_a_landmark_or_framed_anyway(self) -> None:
        steps = Walk().go(700).steps()
        marks = [mark(at(steps, 180), name="r1")]
        found = self.places(steps, marks)
        self.assertEqual(
            [one.done for one in found], [False, True, False, False, False]
        )
        self.assertEqual(found[1].marks, ("r1",))

    def test_each_section_has_its_own_but_not_a_stray_picture(self) -> None:
        steps = Walk().go(200).jump(80).go(200).steps()
        found = self.places(steps)
        self.assertEqual([one.step.section for one in found], [0, 0, 1, 1])
        stray = Walk().go(200).jump(80).jump(80, WEST).go(200).steps()
        self.assertEqual({one.step.section for one in self.places(stray)}, {0, 2})

    def test_suggested_after_a_turn(self) -> None:
        steps = Walk().go(90).go(250, EAST).steps()
        found = [one for one in self.places(steps) if one.after_turn]
        self.assertEqual(len(found), 1)
        self.assertAlmostEqual(found[0].along, 110, delta=10)
        # a gentle bend is none
        bend = Walk().go(90).go(250, math.radians(30)).steps()
        self.assertFalse(any(one.after_turn for one in self.places(bend)))

    def test_a_turn_close_to_a_milestone_adds_none(self) -> None:
        steps = Walk().go(160).go(200, EAST).steps()
        self.assertFalse(any(one.after_turn for one in self.places(steps)))

    def test_no_picture_and_one(self) -> None:
        self.assertEqual(self.places([]), [])
        self.assertEqual(len(self.places(route.walk([route.Shot("a", *START)]))), 1)


class TestSuspects(unittest.TestCase):
    def setUp(self) -> None:
        self.steps = Walk().go(700).steps()

    def marks(self, *easts) -> list:
        return [
            mark(at(self.steps, 175 * rank), east=east)
            for rank, east in enumerate(easts)
        ]

    def test_agreeing_landmarks_are_not_suspect(self) -> None:
        found = route.review(self.marks(1.0, 1.2, 1.4, 1.5, 1.7))
        self.assertFalse(any(suspect for _gap, suspect in found))
        self.assertTrue(all(gap < 0.5 for gap, _suspect in found))

    def test_the_wrong_one_is_found_not_its_neighbours(self) -> None:
        for wrong in range(5):
            easts = [1.0] * 5
            easts[wrong] = 5.0
            found = route.review(self.marks(*easts))
            self.assertEqual(
                [suspect for _gap, suspect in found],
                [rank == wrong for rank in range(5)],
                wrong,
            )
            self.assertAlmostEqual(found[wrong][0], 4.0, places=1)

    def test_one_of_three(self) -> None:
        found = route.review(self.marks(1.0, 4.8, 1.1))
        self.assertEqual([suspect for _gap, suspect in found], [False, True, False])

    def test_two_cannot_be_checked(self) -> None:
        self.assertEqual(route.review(self.marks(1.0, 9.0)), [(None, False)] * 2)

    def test_the_operator_sets_one_aside(self) -> None:
        marks = self.marks(1.0, 5.0, 1.0, 1.0)
        marks[1] = mark(at(self.steps, 175), east=5.0, active=False)
        found = route.review(marks)
        self.assertEqual(found[1], (None, False))
        self.assertFalse(any(suspect for _gap, suspect in found))


if __name__ == "__main__":
    unittest.main()
