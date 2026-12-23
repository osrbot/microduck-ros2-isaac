"""Exercise command signs, braking and measured motion checks without a simulator."""
from pathlib import Path
import math
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
import walk_commands as w


class CommandTests(unittest.TestCase):
    def test_courses(self):
        self.assertEqual(sum(s.steps for s in w.route("course")),1450)
        turns = lambda n: [s.degrees for s in w.route(n) if s.degrees]
        self.assertEqual(turns("course"), [90,-90])
        self.assertEqual(turns("mirror"), [-90,90])
        with self.assertRaises(ValueError):
            w.route("spin")

    def test_heading_sign_and_brake(self):
        for sign in [1,-1]:
            control = w.Driver([w.Segment(4,.16,90*sign), w.Segment(2,0)], w.INITIAL)
            for _ in range(200):
                v, yaw = control.step(0,0,0)
                self.assertGreater(sign*yaw,0)
                self.assertGreater(v,0)
            self.assertAlmostEqual(control.yaw, sign*math.pi/2)
            for _ in range(100):
                v,yaw = control.step(0,0,0)
            self.assertEqual((v,yaw),(0,0))

    def test_no_overlapping_controls(self):
        args = SimpleNamespace(maneuver="left",straight=True)
        with self.assertRaises(ValueError):
            w.configure(args)
        with self.assertRaises(ValueError):
            w.configure(SimpleNamespace(command_fit="bad"))

    def test_measured_motion_required(self):
        still = dict(tilt_rad=0,root_z_m=.11,root_x_m=0,root_y_m=0,yaw_rad=0,feet=[True,True])
        rows = [still]*100
        score = lambda seg: w.assess([seg],rows)["passed"]
        self.assertTrue(score(w.Segment(2,0)))
        self.assertFalse(score(w.Segment(2,.13)))
        rows[75] = dict(still,root_y_m=.03)
        self.assertFalse(score(w.Segment(2,0)))
        rows[75] = dict(still,tilt_rad=1.)
        self.assertFalse(score(w.Segment(2,0)))
        with self.assertRaises(ValueError):
            w.assess([w.Segment(3,0)],rows)

    def test_new_direction_after_turn(self):
        control = w.Driver([w.Segment(4,.16,90),w.Segment(2,.2)],w.INITIAL)
        for k in range(200):
            control.step(0,0,math.pi/2*min(1,k/170))
        control.step(1,0,math.pi/2)
        for _ in range(50):
            _,turn = control.step(1,1,math.pi/2)
        self.assertAlmostEqual(turn,0.,places=4)
        self.assertGreater(control.step(1.1,1,math.pi/2)[1],0)
        self.assertAlmostEqual(w.wrap(2*math.pi-.2),-.2)
