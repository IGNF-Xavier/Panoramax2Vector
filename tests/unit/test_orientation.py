from panoramax2vector.logic.image_viewer import compute_center_x_for_heading


def test_center_on_heading_0deg():
    w = 1000
    initial_heading = 0
    heading = 0
    assert compute_center_x_for_heading(w, initial_heading, heading) == 1500


def test_center_on_heading_90deg():
    w = 1000
    initial_heading = 0
    heading = 90
    assert compute_center_x_for_heading(w, initial_heading, heading) == 1750


def test_center_on_heading_360deg():
    w = 1000
    initial_heading = 0
    heading = 360
    assert compute_center_x_for_heading(w, initial_heading, heading) == 1500


def test_center_on_heading_from_90_to_360():
    w = 1000
    initial_heading = 90
    heading = 360
    assert compute_center_x_for_heading(w, initial_heading, heading) == 2250


def test_center_on_heading_from_200_to_360():
    w = 1000
    initial_heading = 8
    heading = 98
    assert compute_center_x_for_heading(w, initial_heading, heading) == 1750
