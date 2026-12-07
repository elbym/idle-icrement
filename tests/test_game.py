import os
import tempfile
import unittest

from kreislauf.game import PRESTIGE_MIN, Game
from kreislauf.numbers import D, fmt


class RingTests(unittest.TestCase):
    def test_start_state(self):
        g = Game()
        self.assertEqual(g.rings[0].level, 5)
        self.assertTrue(g.is_unlocked(0))
        self.assertFalse(g.is_unlocked(1))
        self.assertEqual(g.rings[0].cost, D(5))

    def test_buy_costs_and_scales(self):
        g = Game(score=D(100))
        self.assertTrue(g.buy(0))
        self.assertEqual(g.score, D(95))
        self.assertEqual(g.rings[0].level, 6)
        self.assertEqual(g.rings[0].cost, D(5) * D("1.18"))

    def test_buy_fails_without_score(self):
        g = Game()
        self.assertFalse(g.buy(0))

    def test_unlock_next_ring(self):
        g = Game()
        g.rings[1].level = 0
        g.rings[0].level = 9
        self.assertFalse(g.is_unlocked(1))
        g.rings[0].level = 10
        self.assertTrue(g.is_unlocked(1))

    def test_tick_produces_score_and_mult(self):
        g = Game()
        g.tick(1.0)  # 5 Level * 0.25 = 1.25 Runden/s -> 1 Runde
        self.assertEqual(g.score, D(1))
        self.assertGreater(g.rings[0].mult, D(1))
        self.assertAlmostEqual(g.rings[0].progress, 0.25)

    def test_ascension(self):
        g = Game()
        r = g.rings[0]
        r.level = r.cap
        cost_at_cap = r.cost
        gain_before = r.mult_gain
        self.assertTrue(g.ascend(0))
        self.assertEqual(r.asc, 1)
        self.assertEqual(r.level, 5)
        self.assertEqual(r.cap, 110)
        self.assertEqual(r.cost, cost_at_cap)
        self.assertEqual(r.mult_gain, gain_before * 10)

    def test_ascension_needs_cap(self):
        g = Game()
        self.assertFalse(g.ascend(0))

    def test_buy_all_buys_cheapest(self):
        g = Game(score=D(1000))
        n = g.buy_all()
        self.assertGreater(n, 0)
        self.assertLess(g.score, min(r.cost for r in g.unlocked_rings()))


class PrestigeTests(unittest.TestCase):
    def test_not_before_minimum(self):
        g = Game(score=PRESTIGE_MIN - 1)
        self.assertFalse(g.can_prestige())

    def test_prestige_resets_and_rewards(self):
        g = Game(score=D("1e15"))
        g.rings[0].level = 50
        self.assertTrue(g.prestige())
        self.assertEqual(g.score, 0)
        self.assertEqual(g.rings[0].level, 5)
        self.assertEqual(g.p_mult, D(2) ** 6)
        self.assertEqual(g.p_exp, D(1) + D(6) / 200)
        # gleicher Wert bringt danach nichts mehr
        g.score = D("1e15")
        self.assertFalse(g.can_prestige())


class NumberTests(unittest.TestCase):
    def test_beyond_float(self):
        x = D("1e500") * D("1e500")
        self.assertEqual(fmt(x), "1.00e1000")

    def test_fmt(self):
        self.assertEqual(fmt(D("12.5")), "12.50")
        self.assertEqual(fmt(D(123456)), "123456")
        self.assertEqual(fmt(D("9.999e9")), "1.00e10")


class SaveTests(unittest.TestCase):
    def test_roundtrip(self):
        g = Game(score=D("1.5e400"))
        g.rings[0].level = 42
        g.rings[0].asc = 2
        g.p_mult = D("123.4")
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "save.json")
            g.save(path)
            h = Game.load(path)
        self.assertEqual(h.score, g.score)
        self.assertEqual(h.rings[0].level, 42)
        self.assertEqual(h.rings[0].asc, 2)
        self.assertEqual(h.p_mult, g.p_mult)

    def test_offline_catch_up(self):
        g = Game()
        gained = g.catch_up(3600)
        self.assertGreater(gained, 0)


if __name__ == "__main__":
    unittest.main()
