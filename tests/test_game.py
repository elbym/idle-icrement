import os
import tempfile
import unittest

import json

from kreislauf.game import PRESTIGE_MIN, PROMOTION_MIN, Game, milestones_for, next_milestone, promotion_level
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
        gain_before = g.ring_gain(r)
        self.assertTrue(g.ascend(0))
        self.assertEqual(r.asc, 1)
        self.assertEqual(r.level, 5)
        self.assertEqual(r.cap, 110)
        self.assertEqual(r.cost, cost_at_cap)
        self.assertEqual(g.ring_gain(r), gain_before * 10)

    def test_ascension_needs_cap(self):
        g = Game()
        self.assertFalse(g.ascend(0))

    def test_buy_all_buys_cheapest(self):
        g = Game(score=D(1000))
        n = g.buy_all()
        self.assertGreater(n, 0)
        self.assertLess(g.score, min(r.cost for r in g.unlocked_rings()))


class MilestoneTests(unittest.TestCase):
    def test_thresholds(self):
        self.assertEqual(milestones_for(0), 0)
        self.assertEqual(milestones_for(24), 0)
        self.assertEqual(milestones_for(25), 1)
        self.assertEqual(milestones_for(50), 2)
        self.assertEqual(milestones_for(99), 2)
        self.assertEqual(milestones_for(100), 3)
        self.assertEqual(milestones_for(250), 4)
        self.assertEqual(next_milestone(30), 50)
        self.assertEqual(next_milestone(120), 200)

    def test_milestone_speeds_up_and_survives_ascension(self):
        g = Game(score=D("1e30"))
        r = g.rings[0]
        before = g.ring_speed(r) / r.level
        for _ in range(25):
            g.buy(0)
        self.assertEqual(r.milestones, 1)
        self.assertAlmostEqual(g.ring_speed(r) / r.level, before * 1.5)
        r.level = r.cap
        g.ascend(0)
        self.assertEqual(r.milestones, 1)  # zählt über Ascensions hinweg

    def test_prestige_resets_milestones(self):
        g = Game(score=D("1e15"))
        g.rings[0].bought = 60
        g.prestige()
        self.assertEqual(g.rings[0].milestones, 0)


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


class PromotionTests(unittest.TestCase):
    def test_level_curve(self):
        self.assertEqual(promotion_level(0), 0)
        self.assertEqual(promotion_level(1), 1)
        self.assertEqual(promotion_level(2), 1)
        self.assertEqual(promotion_level(3), 2)
        self.assertEqual(promotion_level(7), 3)

    def test_locked_below_minimum(self):
        g = Game(p_mult=PROMOTION_MIN / 2)
        self.assertFalse(g.promotion_unlocked())
        self.assertEqual(g.promotion_xp_gain(), 0)
        self.assertFalse(g.promote("ertrag"))

    def test_promote_resets_and_boosts(self):
        g = Game(score=D("1e20"), p_mult=PROMOTION_MIN * 1000, p_exp=D("1.1"))
        g.rings[0].level = 40
        speed_before = g.modifiers().speed
        self.assertTrue(g.promote("tempo"))
        self.assertEqual(g.promotions, 1)
        self.assertEqual(g.score, 0)
        self.assertEqual(g.p_mult, 1)
        self.assertEqual(g.p_exp, 1)
        self.assertEqual(g.rings[0].level, 5)
        self.assertGreater(g.promo_levels()["tempo"], 0)
        self.assertGreater(g.modifiers().speed, speed_before)

    def test_uses_pending_prestige(self):
        # P.Mult selbst ist klein, aber das nächste Prestige wäre groß genug
        g = Game(score=D("1e40"))
        self.assertTrue(g.promotion_unlocked())
        self.assertGreater(g.promotion_xp_gain(), 0)

    def test_promote_needs_level_up(self):
        g = Game(p_mult=PROMOTION_MIN)  # genau 1 Erfahrung
        g.promo_xp["ertrag"] = 1         # Level 1, nächstes Level braucht 3
        self.assertFalse(g.can_promote("ertrag"))
        self.assertTrue(g.can_promote("tempo"))

    def test_aufstieg_raises_ascension_power(self):
        g = Game()
        g.promo_xp["aufstieg"] = 15
        self.assertGreater(g.modifiers().asc_power, 10)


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

    def test_roundtrip_promotions(self):
        g = Game()
        g.promo_xp["ertrag"] = 10**40
        g.promotions = 3
        g.rings[2].bought = 77
        h = Game.from_dict(json.loads(json.dumps(g.to_dict())))
        self.assertEqual(h.promo_xp["ertrag"], 10**40)
        self.assertEqual(h.promotions, 3)
        self.assertEqual(h.rings[2].bought, 77)

    def test_load_version_1(self):
        d = Game().to_dict()
        d["version"] = 1
        del d["promo_xp"], d["promotions"]
        for r in d["rings"]:
            del r["bought"]
        h = Game.from_dict(d)
        self.assertEqual(h.promotions, 0)
        self.assertEqual(h.promo_levels()["ertrag"], 0)
        self.assertEqual(h.rings[0].bought, 0)

    def test_offline_catch_up(self):
        g = Game()
        gained = g.catch_up(3600)
        self.assertGreater(gained, 0)


if __name__ == "__main__":
    unittest.main()
