"""Only count real falls followed by upright movement in the original direction."""
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
import recovery as rc


class RecoveryTests(unittest.TestCase):
    def artificial(self):
        return [dict(root_x_m=i*.004,root_y_m=0.,root_z_m=.114,yaw_rad=0.,
                     tilt_rad=.02,up_xy=[0.,0.],body_contact=False,feet=[i%2,(i+1)%2])
                for i in range(700)]

    def report(self,t,case="front"):
        return rc.assess(t,100,106,case)

    def test_fall_requires_sustained_tilt_and_contact(self):
        t=self.artificial()
        self.assertFalse(self.report(t)["passed"])
        for i in range(107,120):
            t[i].update(tilt_rad=1.25,up_xy=[1.,0.])
        self.assertFalse(self.report(t)["fallen"])
        t[108]["body_contact"]=True
        self.assertTrue(self.report(t)["passed"])
        self.assertFalse(self.report(t,"back")["passed"])
        self.assertFalse(self.report(t,"nudge")["passed"])
        for i in range(111,700):
            t[i]["root_x_m"]=.44
        self.assertTrue(self.report(t)["stood_up"])
        self.assertFalse(self.report(t)["passed"])

    def test_running_backwards_and_tumbling_fail(self):
        t=self.artificial()
        self.assertTrue(self.report(t,"nudge")["passed"])
        for i in range(550,700):
            t[i]["yaw_rad"]=math.pi
        self.assertFalse(self.report(t,"nudge")["passed"])
        t=self.artificial()
        t[-2]["root_z_m"]=.02
        self.assertFalse(self.report(t,"nudge")["passed"])

    def test_push_duration_and_direction(self):
        for case,(x,y) in rc.PUSH.items():
            c=rc.Recovery(case,42,None,[1.]*10)
            forces=[c.force(i) for i in range(700) if any(c.force(i))]
            self.assertEqual(len(forces),6)
            self.assertEqual(forces[0],(c.strength*x,c.strength*y))

    def test_policy_cannot_read_future_push(self):
        params=list(rc.START)+[.25,.01]
        a,b=[rc.Recovery(name,i,params,[1.]*10) for i,name in enumerate(("left","nudge"))]
        for i in range(200):
            inp=i,0.,.3 if i>20 else 0.,.11,.02,1.5 if 95<=i<=118 else .05
            self.assertEqual(a.step(*inp),b.step(*inp))
            self.assertEqual(a.vy,b.vy)
            if i==104:
                self.assertEqual(a.mode,"rise")
                self.assertEqual(a.vy,0.)
        self.assertEqual(a.mode,"resume")

    def test_retry_only_when_stalled(self):
        fit=list(rc.START)+[.25,.01]
        c=rc.Recovery("right",42,fit,[1.]*10)
        for i in range(29):
            c.step(i,0.,0.,.08,0.,1.7)
        self.assertEqual(c.retries,0)
        c.step(29,0.,0.,.08,0.,1.7)
        self.assertEqual(c.retries,1)
        self.assertEqual(c.fold_ticks,20)
        for i in range(30,60):
            c.step(i,0.,0.,.115,0.,.05)
        self.assertEqual(c.mode,"resume")
        self.assertEqual(c.fold_ticks,0)
