from cvora.app.orb import clamp_rect

LEFT = (-1920, 0, 1920, 1040)      # monitor left of the primary
PRIMARY = (0, 0, 2560, 1400)
TOP = (0, -1080, 1920, 1040)       # monitor above the primary


def test_inside_a_screen_is_unchanged():
    assert clamp_rect(100, 100, 76, 76, [PRIMARY, LEFT]) == (100, 100)
    assert clamp_rect(-500, 300, 76, 76, [PRIMARY, LEFT]) == (-500, 300)


def test_off_screen_snaps_to_nearest_monitor():
    assert clamp_rect(2600, 500, 76, 76, [PRIMARY, LEFT]) == (2484, 500)          # past the right edge
    assert clamp_rect(-2100, 200, 76, 76, [PRIMARY, LEFT]) == (-1920, 200)        # past the far left
    assert clamp_rect(300, -60, 76, 76, [PRIMARY, TOP]) == (300, -116)            # nearer to the top monitor (56 px vs 60 px)


def test_monitor_unplugged_brings_orb_back():
    # saved on the left monitor, which is now gone
    assert clamp_rect(-800, 400, 76, 76, [PRIMARY]) == (0, 400)


def test_straddling_two_monitors_picks_one():
    x, y = clamp_rect(-30, 500, 76, 76, [PRIMARY, LEFT])
    assert (x, y) in ((0, 500), (-76, 500))
