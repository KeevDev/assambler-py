import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "assembler"), str(ROOT / "debugger")]

from session import Session


class SessionTest(unittest.TestCase):
    def setUp(self):
        self.s = Session()
        self.assertTrue(self.s.load((ROOT / "assembler/examples/sum.asm").read_text()))
        self.s.mode = "run"

    def test_forward_and_back(self):
        states = []
        for i in range(self.s.total + 1):
            self.s.go(i)
            states.append(self.s.machine())
        for i in reversed(range(self.s.total + 1)):
            self.s.go(i)
            self.assertEqual(self.s.machine(), states[i])
        self.assertEqual(states[-1][0][10], 150)

    def test_limits(self):
        self.s.go(-5)
        self.assertEqual(self.s.position, 0)
        self.s.go(9999)
        self.assertEqual(self.s.position, self.s.total)

    def test_breakpoints(self):
        self.s.toggle_breakpoint(20)
        visits = []
        while self.s.position < self.s.total:
            self.s.go(self.s.next_stop())
            visits.append(self.s.position)
        self.assertEqual(len(visits), 6)  # cinco vueltas y el final
        self.assertEqual(self.s.previous_stop(), visits[-2])
        self.s.go(visits[0])
        self.assertEqual(self.s.previous_stop(), 0)

    def test_breakpoint_snaps_and_stops_once_per_line(self):
        self.s.toggle_breakpoint(11)  # solo tiene la etiqueta start
        self.assertEqual(self.s.breakpoints, {12})
        self.assertEqual(self.s.stops(), [0])  # la son dos instrucciones, pero una sola parada
        self.s.toggle_breakpoint(12)
        self.assertEqual(self.s.breakpoints, set())

    def test_errors_keep_the_session_usable(self):
        self.assertFalse(self.s.load("add a0"))
        self.assertEqual((self.s.total, self.s.errors[0]["line"]), (0, 1))
        self.assertTrue(self.s.load("nop"))
        self.assertTrue(self.s.load(""))


if __name__ == "__main__":
    unittest.main()
