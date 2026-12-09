import os
import tempfile
import unittest

import json

from kreislauf.game import promotion_effects, PRESTIGE_EXP_DIV, PRESTIGE_MIN, PROMOTION_MIN, Game, milestones_for, next_milestone, promotion_level
from kreislauf.infinity import INF_LIMIT
from kreislauf.game import RING_DEFS
from kreislauf.kurven import tempo_faktor
from kreislauf.numbers import NUM_WIDTH, D, fmt, fmt_int, fmt_time, log10, plain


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
        speed = g.ring_speed(g.rings[0])   # Rot mit 5 Leveln (Form siehe kurven.py)
        g.tick(1.0)
        self.assertEqual(g.score, D(int(speed)))   # 1 Punkt je Runde am Anfang
        self.assertGreater(g.rings[0].mult, D(1))
        self.assertAlmostEqual(g.rings[0].progress, speed - int(speed))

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

    def test_buy_all_equals_cheapest_single_buys(self):
        """Schwelle und „alles bis zur Obergrenze“ kaufen dieselben Level wie Einzelkäufe des günstigsten."""
        def einzeln(g):
            while True:
                frei = [r for r in g.unlocked_rings() if g.can_buy(r.index)]
                if not frei:
                    return
                g.buy(min(frei, key=lambda r: r.cost).index)

        def stand(score, ringe):
            g = Game(score=score)
            for i, level in enumerate(ringe):
                g.rings[i].level = level
            return g

        faelle = [
            (D("1e60"), [5, 10, 10, 10, 10, 10, 10, 10, 10, 10]),   # alles bezahlbar, alle Ringe frei
            (D("1e40"), [50, 10, 10, 3]),                            # Ring 4 kann noch frei werden
            (D("1e25"), [5]),                                        # Ringe werden nacheinander frei
        ]
        for score, ringe in faelle:
            a, b = stand(score, ringe), stand(score, ringe)
            a.buy_all()
            einzeln(b)
            self.assertEqual([r.level for r in a.rings], [r.level for r in b.rings], score)
            self.assertAlmostEqual(float(a.score / score), float(b.score / score), places=12)


class UrknallRingTests(unittest.TestCase):
    def test_erst_nach_dem_urknall(self):
        from kreislauf.game import BASE_RINGS, UNLOCK_LEVEL
        g = Game()
        self.assertEqual(len(g.rings), 16)
        for r in g.rings[:BASE_RINGS]:
            r.level = UNLOCK_LEVEL
        self.assertFalse(g.is_unlocked(BASE_RINGS))
        g.urknalls = 1
        self.assertTrue(g.is_unlocked(BASE_RINGS))
        self.assertFalse(g.is_unlocked(BASE_RINGS + 1))

    def test_freischaltung_ueber_urknalls(self):
        g = Game()
        for n, ringe in [(0, 10), (1, 11), (2, 12), (4, 13), (5, 14), (11, 15), (12, 16)]:
            g.urknalls = n
            self.assertEqual(g.max_rings(), ringe, n)

    def test_mehr_effekt_und_teurer(self):
        g = Game(urknalls=1)
        weiss, nebel, kern = g.rings[9], g.rings[10], g.rings[15]
        self.assertGreater(nebel.cost, weiss.cost)
        self.assertGreater(nebel.cost_ratio, weiss.cost_ratio)
        self.assertEqual(g.ring_gain(nebel), g.ring_gain(weiss) * 3)
        self.assertEqual(g.ring_gain(kern), g.ring_gain(weiss) * 1000)

    def test_alter_spielstand_mit_zehn_ringen(self):
        g = Game()
        g.rings[9].level = 33
        d = g.to_dict()
        d["rings"] = d["rings"][:10]
        h = Game.from_dict(d)
        self.assertEqual(len(h.rings), 16)
        self.assertEqual(h.rings[9].level, 33)
        self.assertEqual(h.rings[10].level, 0)

    def test_ringmeister_zaehlt_die_grundringe(self):
        from kreislauf.abzeichen import _ringmeister
        g = Game(urknalls=1)
        for r in g.rings[:10]:
            r.level, r.asc = 10, 1
        self.assertEqual(_ringmeister(g), 3)          # Urknall-Ringe müssen nicht dabei sein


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
        for _ in range(25):
            g.buy(0)
        self.assertEqual(r.milestones, 1)
        ohne = RING_DEFS[0][3] * r.cap * tempo_faktor(0, r.level / r.cap) * g.modifiers().speed
        self.assertAlmostEqual(g.ring_speed(r), ohne * 1.5)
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
        self.assertEqual(g.p_exp, D(1) + D(6) / PRESTIGE_EXP_DIV)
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

    def test_vorschau_mit_geschenkten_leveln(self):
        g = Game()
        g.stars = {"lehrer"}
        g.promo_xp["ertrag"] = 7  # Level 3, mit Lehrer +10
        vorschau = g.promo_effects({**g.promo_levels(), "ertrag": 4})
        self.assertEqual(vorschau["ertrag"], promotion_effects({"ertrag": 14, "tempo": 10, "aufstieg": 10, "verstaerker": 10})["ertrag"])
        self.assertEqual(g.promo_effects(), g.promo_effects(g.promo_levels()))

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
        self.assertEqual(fmt(x), "  1,000e1000")

    def test_grosse_exponenten_behalten_breite_und_komma(self):
        for text, erwartet in [("1.2345e10000", "  1,23e10000"), ("9.9999e9999", "  1,00e10000"),
                               ("5.5e123456", "  5,5e123456"), ("1e1234567", "  1,e1234567")]:
            self.assertEqual(fmt(D(text)), erwartet)
            self.assertEqual(fmt(D(text)).index(","), 3)

    def test_fmt_examples(self):
        self.assertEqual(fmt(D(1)), "  1,000     ")
        self.assertEqual(fmt(D("0.1")), "  0,100     ")
        self.assertEqual(fmt(D("17.8")), " 17,800     ")
        self.assertEqual(fmt(D("9.575e47")), "  9,575e  47")
        self.assertEqual(fmt(D(123456)), "  1,235e   5")
        self.assertEqual(fmt(D("9.9996e9")), "  1,000e  10")
        self.assertEqual(fmt(D("999.9996")), "  1,000e   3")
        self.assertEqual(fmt(1.5), "  1,500     ")

    def test_fixed_width_everywhere(self):
        """Jede Stelle steht immer in derselben Spalte (kein Springen)."""
        values = [D(0), D("0.0004"), D("0.1"), D(1), D("9.9999"), D(10), D("17.8"), D("999.999"),
                  D("999.9996"), D(1000), D(123456), D("9.575e47"), D("9.9999e99"), D("1.797e308")]
        values += [D(2) ** k for k in range(0, 30000, 7)]
        for v in values:
            text = fmt(v)
            self.assertEqual(len(text), NUM_WIDTH, repr(text))
            self.assertEqual(text[3], ",", repr(text))
            self.assertIn(text[7], " e", repr(text))

    def test_fmt_int_and_time(self):
        for n in (0, 7, 999, 1234567, 10**7, 2**60):
            text = fmt_int(n)
            self.assertEqual(len(text), NUM_WIDTH, repr(text))
        self.assertEqual(fmt_int(42), "     42     ")
        for t in (0, 5, 65, 3599, 3600, 86400 * 3, 3600 * 9999):
            self.assertEqual(len(fmt_time(t)), NUM_WIDTH)
        self.assertEqual(fmt_time(3725), "     1:02:05")

    def test_plain(self):
        self.assertEqual(plain(D("9.575e47")), "9,575e47")
        self.assertEqual(plain(D(37)), "37")
        self.assertEqual(plain(D("17.8")), "17,800")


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


class InfinityTests(unittest.TestCase):
    def at_limit(self, **kw) -> Game:
        g = Game(**kw)
        g.score = INF_LIMIT
        return g

    def test_score_capped(self):
        g = Game(score=INF_LIMIT / 2, p_mult=D("1e307"))
        g.tick(10)
        self.assertEqual(g.score, INF_LIMIT)
        self.assertTrue(g.can_infinity())
        self.assertEqual(g.income_per_second(), 0)

    def test_infinity_resets_and_keeps(self):
        g = self.at_limit(p_mult=D("1e50"))
        g.promo_xp["tempo"] = 100
        g.upgrades.add("gens")
        g.gens[0].bought, g.gens[0].amount = 2, D(50)
        g.energy = D(1000)
        g.rings[0].level = 50
        self.assertEqual(g.infinity(), 1)
        self.assertEqual(g.up, 1)
        self.assertEqual(g.infinities, 1)
        self.assertEqual(g.score, 0)
        self.assertEqual(g.p_mult, 1)
        self.assertEqual(g.rings[0].level, 5)
        self.assertEqual(g.promo_xp["tempo"], 100)  # bleibt
        self.assertEqual(g.gens[0].amount, 50)      # bleibt
        self.assertEqual(g.energy, 1000)            # bleibt

    def test_no_infinity_below_limit(self):
        g = Game(score=INF_LIMIT / 10)
        self.assertEqual(g.infinity(), 0)

    def test_upgrade_needs_prerequisite_and_up(self):
        g = Game(up=D(100))
        self.assertFalse(g.buy_upgrade("auto_asc"))  # braucht auto_buy
        self.assertTrue(g.buy_upgrade("auto_buy"))
        self.assertTrue(g.buy_upgrade("auto_asc"))
        self.assertEqual(g.up, 98)
        self.assertFalse(g.buy_upgrade("auto_buy"))  # schon gekauft
        g.up = D(0)
        self.assertFalse(g.buy_upgrade("exp1"))

    def test_upgrade_effects(self):
        g = Game()
        speed, exp = g.modifiers().speed, g.exponent()
        g.upgrades |= {"speed1", "exp1", "asc_plus"}
        self.assertAlmostEqual(g.modifiers().speed, speed * 1.5)
        self.assertEqual(g.exponent(), exp + D("0.01"))
        self.assertEqual(g.modifiers().asc_power, 12)

    def test_auto_buy_runs_in_tick(self):
        g = Game(score=D(1000))
        g.upgrades.add("auto_buy")
        g.tick(0.5)
        self.assertEqual(g.rings[0].level, 5)        # Automatik im 1-s-Takt, unabhängig von der Bildrate
        g.tick(0.5)
        self.assertGreater(g.rings[0].level, 5)
        g2 = Game(score=D(1000))
        g2.upgrades.add("auto_buy")
        g2.auto["buy"] = False
        g2.tick(1.0)
        self.assertEqual(g2.rings[0].level, 5)

    def test_auto_prestige_respects_factor(self):
        g = Game(score=D("1e12"), p_mult=D(2))  # neuer Mult 8 = 4× aktueller
        g.upgrades |= {"auto_prestige"}
        g.auto["prestige_factor"] = 10.0
        g.automate()
        self.assertEqual(g.prestiges, 0)
        g.auto["prestige_factor"] = 3.0
        g.automate()
        self.assertEqual(g.prestiges, 1)

    def test_auto_infinity(self):
        g = self.at_limit()
        g.upgrades.add("auto_infinity")
        g.automate()
        self.assertEqual(g.infinities, 1)

    def test_automation_waits_at_limit(self):
        g = self.at_limit(p_mult=PROMOTION_MIN * 1000)
        g.upgrades |= {"auto_buy", "auto_asc", "auto_prestige", "auto_promote"}
        g.automate()
        self.assertTrue(g.can_infinity())  # kein Reset durch Prestige/Beförderung
        self.assertEqual(g.promotions, 0)
        self.assertEqual(g.prestiges, 0)

    def test_generators(self):
        g = Game(up=D(10))
        self.assertFalse(g.buy_generator(0))  # noch nicht freigeschaltet
        g.upgrades.add("gens")
        self.assertTrue(g.buy_generator(0))
        self.assertTrue(g.buy_generator(1))
        self.assertEqual(g.up, 10 - 1 - 5)
        g.tick(1.0)
        self.assertGreater(g.energy, 0)
        self.assertGreater(g.gens[0].amount, 1)     # G2 erzeugt G1
        self.assertGreater(g.energy_effect(), 1)
        gain_with = g.ring_gain(g.rings[0])
        g.energy = D(0)
        self.assertGreater(gain_with, g.ring_gain(g.rings[0]))


class ChallengeTests(unittest.TestCase):
    def test_start_needs_upgrade(self):
        g = Game()
        self.assertFalse(g.start_challenge("fuenf"))
        g.upgrades.add("challenges")
        self.assertTrue(g.start_challenge("fuenf"))
        self.assertFalse(g.start_challenge("kurz"))  # nur eine gleichzeitig

    def test_fuenf_limits_rings_and_completes(self):
        g = Game()
        g.upgrades.add("challenges")
        g.start_challenge("fuenf")
        for r in g.rings:
            r.level = 20
        self.assertEqual(len(g.unlocked_rings()), 5)
        speed = g.modifiers().speed
        g.score = INF_LIMIT
        g.infinity()
        self.assertIn("fuenf", g.challenges_done)
        self.assertIsNone(g.challenge)
        self.assertEqual(g.max_rings(), 10)
        self.assertAlmostEqual(g.modifiers().speed, speed * 1.5)
        self.assertEqual(g.up_gain(), 2)

    def test_kurz_and_teuer_rules(self):
        g = Game()
        g.upgrades.add("challenges")
        g.start_challenge("kurz")
        self.assertEqual(g.rings[0].cap, 50)
        g.abort_challenge()
        self.assertEqual(g.rings[0].cap, 100)
        g.start_challenge("teuer")
        self.assertEqual(g.rings[0].cost_ratio, D("1.28"))
        g.score = INF_LIMIT
        g.infinity()
        self.assertEqual(g.rings[0].cost_ratio, D("1.16"))

    def test_ohne_bef(self):
        g = Game(p_mult=PROMOTION_MIN * 1000)
        g.promo_xp["tempo"] = 1000
        g.upgrades.add("challenges")
        g.start_challenge("ohne_bef")
        g.p_mult = PROMOTION_MIN * 1000
        self.assertEqual(g.modifiers().speed, 1.0)
        self.assertEqual(g.promotion_xp_gain(), 0)
        self.assertFalse(g.promote("ertrag"))

    def test_save_roundtrip_v3(self):
        g = Game(up=D(42), infinities=3)
        g.upgrades |= {"auto_buy", "gens"}
        g.gens[2].bought, g.gens[2].amount = 4, D("1.5e9")
        g.challenges_done.add("kurz")
        g.challenge = "teuer"
        g.apply_rules()
        g.auto["prestige_factor"] = 50.0
        h = Game.from_dict(json.loads(json.dumps(g.to_dict())))
        self.assertEqual(h.up, 42)
        self.assertEqual(h.upgrades, {"auto_buy", "gens"})
        self.assertEqual(h.gens[2].amount, D("1.5e9"))
        self.assertEqual(h.challenge, "teuer")
        self.assertEqual(h.challenges_done, {"kurz"})
        self.assertEqual(h.auto["prestige_factor"], 50.0)
        self.assertEqual(h.rings[0].cost_ratio, D("1.28"))  # Regeln wieder aktiv


class GrenzbruchTest(unittest.TestCase):
    def broken_game(self, **kw):
        g = Game(**kw)
        g.upgrades |= {"auto_buy", "auto_asc", "auto_prestige", "auto_promote", "auto_infinity", "grenzbruch"}
        return g

    def test_score_passes_limit_after_break(self):
        g = Game(score=INF_LIMIT / 2, p_mult=D("1e307"))
        g.upgrades.add("grenzbruch")  # ohne Automatik, die sonst zurücksetzt
        g.rings[0].level = 20
        g.tick(10)
        self.assertGreater(g.score, INF_LIMIT)

    def test_warten_an_der_grenze_laesst_up_langsam_wachsen(self):
        from kreislauf.infinity import GRENZ_WARTEN
        g = Game(score=INF_LIMIT, up_total=D(1))      # ohne Upgrades: keine Automatik
        g.rings[0].level = 1
        base = g.up_gain()
        g.tick(1.0)
        g.tick(GRENZ_WARTEN - 1)
        self.assertEqual(g.grenz_zeit, GRENZ_WARTEN)
        self.assertAlmostEqual(float(g.grenz_faktor()), 1.5)
        g.grenz_zeit = 1e12
        self.assertLess(g.grenz_faktor(), 2)
        d = g.to_dict()
        self.assertEqual(Game.from_dict(d).grenz_zeit, 1e12)
        del d["grenz_zeit"]
        self.assertEqual(Game.from_dict(d).grenz_zeit, 0.0)  # alter Spielstand
        g.infinity()
        self.assertEqual((g.grenz_zeit, g.up_gain()), (0.0, base))

    def test_sofortige_unendlichkeit_bekommt_keinen_warte_bonus(self):
        g = Game(score=INF_LIMIT / 2, p_mult=D("1e307"))
        g.rings[0].level = 20
        g.tick(10)                                     # erreicht die Grenze in diesem Bild
        self.assertEqual(g.score, INF_LIMIT)
        self.assertEqual(g.grenz_zeit, 0.0)

    def test_break_bonus_grows_with_score(self):
        g = self.broken_game(score=INF_LIMIT)
        self.assertEqual(g.break_bonus(), 1)
        base = g.up_gain()
        g.score = INF_LIMIT ** 2  # doppelte Stellenzahl → ×2^3
        self.assertAlmostEqual(float(g.break_bonus()), 8.0, places=6)
        self.assertEqual(g.up_gain(), base * 8)

    def test_rebuy_cost_and_effects(self):
        g = Game(up=D("1e9"))
        self.assertFalse(g.buy_rebuy("tempo_plus"))  # erst nach Grenzbruch
        g.upgrades.add("grenzbruch")
        costs = []
        for _ in range(3):
            costs.append(g.rebuy_cost("tempo_plus"))
            self.assertTrue(g.buy_rebuy("tempo_plus"))
        self.assertEqual(costs, [D(1000), D(10_000), D(200_000)])
        self.assertEqual(g.up, D("1e9") - sum(costs))
        self.assertAlmostEqual(g.modifiers().speed, 1.5 ** 3)
        self.assertFalse(g.buy_rebuy("gibtsnicht"))

    def test_huge_tempo_does_not_overflow(self):
        g = Game()
        g.upgrades.add("grenzbruch")
        g.rebuy["tempo_plus"] = 5000
        g.rings[0].level = 50
        g.tick(1.0)  # darf keinen OverflowError werfen
        self.assertTrue(g.score.is_finite())

    def test_auto_infinity_threshold(self):
        g = self.broken_game(score=INF_LIMIT, up=D(1000))
        g.auto["infinity_factor"] = 1.0
        self.assertFalse(g.auto_infinity_ready())
        g.auto["infinity_factor"] = 0.0
        self.assertTrue(g.auto_infinity_ready())
        g.automate()
        self.assertEqual(g.infinities, 1)

    def test_save_roundtrip_rebuy(self):
        g = self.broken_game()
        g.rebuy["exp_plus"] = 3
        g.auto["infinity_factor"] = 5.0
        h = Game.from_dict(json.loads(json.dumps(g.to_dict())))
        self.assertEqual(h.rebuy["exp_plus"], 3)
        self.assertEqual(h.auto["infinity_factor"], 5.0)
        self.assertTrue(h.broken())

    def test_prestige_softcap_beyond_limit(self):
        g = Game(score=INF_LIMIT)
        _, exp_at_limit = g.prestige_gain()
        g.score = D("1e2308")  # 2000 Stellen mehr → nur √2000 ≈ 44,7 zählen
        _, exp = g.prestige_gain()
        self.assertAlmostEqual(float(exp - exp_at_limit), 2000 ** 0.5 / 130, places=4)


class ChronikTest(unittest.TestCase):
    def test_history_records_and_thins_out(self):
        from kreislauf.chronik import HISTORY_MAX, HISTORY_STEP, History
        h = History()
        h.record(0, 1.0)
        h.record(HISTORY_STEP * 2.5, 2.0)
        self.assertEqual(h.values, [1.0, 2.0, 2.0])
        h.record(HISTORY_STEP * (HISTORY_MAX + 5), 3.0)
        self.assertLessEqual(len(h.values), HISTORY_MAX)
        self.assertEqual(h.step, HISTORY_STEP * 2)
        self.assertEqual(h.points()[1][0], HISTORY_STEP * 2)

    def test_game_marks_events_and_records(self):
        g = Game(score=PRESTIGE_MIN * 10)
        g.rings[0].level = 10
        g.tick(1.0)
        self.assertEqual(len(g.history.values), 1)
        g.prestige()
        self.assertIn("prestige", g.events)
        t = g.events["prestige"]
        g.score = PRESTIGE_MIN * 1000
        g.prestige()
        self.assertEqual(g.events["prestige"], t)  # nur das erste Mal
        g.score = INF_LIMIT
        g.infinity()
        self.assertEqual(g.up_total, 1)
        self.assertIn("infinity", g.events)

    def test_progress_is_monotone_over_infinity(self):
        g = Game(score=INF_LIMIT, best_score=INF_LIMIT)
        before = g.progress()
        g.infinity()
        self.assertGreater(g.progress(), before)

    def test_reference_lead(self):
        from kreislauf.chronik import Reference, plain_lead
        ref = Reference(step=60, values=[0, 10, 20, 30], events={})
        self.assertEqual(ref.time_for(15), 90)
        self.assertEqual(ref.lead(60, 15), 30)     # 30 s voraus
        self.assertEqual(ref.lead(120, 15), -30)
        self.assertIsNone(ref.lead(200, 99))
        self.assertEqual(ref.value_at(30), 5)
        self.assertEqual(plain_lead(30), "gleichauf")
        self.assertEqual(plain_lead(-3900), "1 h 05 min zurück")
        self.assertEqual(plain_lead(None), "hinter dir gelassen")

    def test_shipped_reference_is_valid(self):
        from kreislauf.chronik import EVENTS, reference
        ref = reference()
        self.assertGreater(ref.duration, 6 * 3600)
        self.assertEqual(ref.values, sorted(ref.values))  # Fortschritt steigt nur
        for key, _ in EVENTS:
            self.assertIn(key, ref.events)

    def test_save_roundtrip_and_migration(self):
        g = Game(total_time=500.0)
        g.history.record(500, 7.0)
        g.mark("promotion")
        g.up_total = D(12)
        h = Game.from_dict(json.loads(json.dumps(g.to_dict())))
        self.assertEqual(h.history.values, g.history.values)
        self.assertEqual(h.events, {"promotion": 500.0})
        self.assertEqual(h.up_total, 12)
        old = g.to_dict()
        for k in ("history", "events", "up_total"):
            del old[k]
        old["upgrades"] = ["auto_buy", "exp1"]
        old["up"] = "3"
        h = Game.from_dict(old)
        self.assertEqual(h.history.start, 500.0)   # Aufzeichnung beginnt beim Laden
        self.assertEqual(h.up_total, 5)            # 3 UP + Upgrades für 1 + 1

    def test_plot(self):
        from kreislauf.diagramm import interpolate, plot
        rows = plot([interpolate([(0, 0), (10, 10)])], 10, 3, 0, 10, 0, 10)
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[2][0][1], 0)      # unten links gezeichnet
        self.assertEqual(rows[0][9][1], 0)      # oben rechts gezeichnet
        self.assertEqual(rows[0][0], (" ", -1))  # oben links leer

    def test_log_ticks(self):
        from kreislauf.diagramm import log_ticks
        self.assertEqual(log_ticks(0, 3500), [0, 1, 10, 100, 1000])
        self.assertEqual(log_ticks(400, 3500), [500, 1000, 2000])       # zu wenig → 1-2-5
        self.assertEqual(log_ticks(400, 3500, min_ticks=2), [1000, 3000])
        self.assertEqual(log_ticks(450, 520), [500])                   # notfalls weniger


class BalkenTest(unittest.TestCase):
    def test_fuellstand(self):
        from kreislauf.diagramm import balken
        for p in (0.0, 0.01, 0.3, 0.999, 1.0):
            b = balken(p, 0.1, 10, 4, 0.0)
            self.assertEqual(len(b), 12)
            self.assertTrue(all(0x2580 <= ord(c) <= 0x259F for c in b[1:-1]), b)
        self.assertEqual(balken(0.5, 0.1, 4, 4, 0.0), "[██░░]")
        self.assertEqual(balken(0.5625, 0.1, 4, 4, 0.0), "[██▎░]")

    def test_welle(self):
        from kreislauf.diagramm import balken
        # ab einer Runde in 2 s (bzw. 8 Bildern) ist der Balken voll und pendelt
        self.assertEqual(balken(0.3, 0.4, 10, 4, 0.0), "[███░░░░░░░]")   # 2,5 s je Runde: Füllstand
        self.assertEqual(balken(0.3, 0.5, 10, 4, 0.0), "[_.........]")     # Start links
        self.assertEqual(balken(0.3, 0.5, 10, 4, 75.0), "[........._]")    # halbe Pendel-Dauer: rechts
        self.assertEqual(balken(0.3, 0.2, 10, 30, 0.0)[1], "█")            # 30 Bilder/s: wieder Füllstand
        # frühe Stufen in ASCII: Grundmuster gekachelt, Profil am Pendel
        self.assertEqual(balken(0, 10, 8, 4, 0.0), "[:_._._._]")
        self.assertEqual(balken(0, 1e3, 9, 4, 37.5), "[:::#*#:::]")     # Viertel: Mitte
        self.assertEqual(balken(0, 3e5, 8, 4, 0.0), "[#******#]")       # zwei Wellen, gespiegelt
        # Komet: Kopf zeigt in Laufrichtung
        self.assertEqual(balken(0, 1e4, 9, 4, 37.5), "[##_:*####]")     # nach rechts
        self.assertEqual(balken(0, 1e4, 9, 4, 112.5), "[####*:_##]")    # nach links
        # ab 1e6 Runden/s Schattierungen
        self.assertEqual(balken(0, 1e6, 10, 4, 0.0), "[▒▓████████]")
        # je mehr Runden/s, desto heller: █ → ▓ → ▒ → ░
        self.assertEqual(balken(0, 1e21, 8, 4, 0.0), "[▒▓▓▓▓▓▓▓]")
        self.assertEqual(balken(0, 1e70, 8, 4, 0.0), "[░▒▒▒▒▒▒▒]")
        self.assertEqual(balken(0, 1e200, 8, 4, 0.0), "[▒░░░░░░░]")
        for t in (0.0, 3.3, 17.8, 123.4):
            for ring in range(10):
                self.assertEqual(len(balken(0, 1e250, 20, 4, t, ring)), 22)

    def test_fuellbalken_phase(self):
        from kreislauf.diagramm import FUELL_ASC, balken, fuell_dauer
        self.assertEqual(fuell_dauer(0), 8.0)
        self.assertAlmostEqual(fuell_dauer(FUELL_ASC - 1), 2.0)
        self.assertIsNone(fuell_dauer(FUELL_ASC))
        dauern = [fuell_dauer(k) for k in range(FUELL_ASC)]
        self.assertEqual(dauern, sorted(dauern, reverse=True))   # wird nur schneller
        # 12 Runden/s, 8 s je Füllung: Paket aus 128 Runden
        self.assertEqual(balken(0.0, 12.0, 8, 4, 0.0, 0, 64, 8.0), "[████░░░░]")
        self.assertEqual(balken(0.0, 12.0, 8, 4, 0.0, 0, 128 + 32, 8.0), "[██░░░░░░]")
        # langsame Runde: wie bisher der Füllstand der Runde
        self.assertEqual(balken(0.5, 0.1, 4, 4, 0.0, 0, 7, 8.0), "[██░░]")
        # nach der Phase: Wellen
        self.assertEqual(balken(0.0, 12.0, 8, 4, 0.0, 0, 64, None)[1:-1].strip("._:"), "")

    def test_runden_und_ascensions_zaehlen(self):
        g = Game()
        g.rings[0].level = 1
        g.tick(10.0)
        self.assertGreater(g.rings[0].runden, 0)
        g.rings[0].level = g.rings[0].cap
        self.assertTrue(g.ascend(0))
        self.assertEqual(g.ascensions, 1)
        g._reset_run(); g._reset_infinity(); g._reset_urknall()
        self.assertEqual(g.ascensions, 1)                  # kein Reset fasst den Zähler an
        h = Game.from_dict(json.loads(json.dumps(g.to_dict())))
        self.assertEqual(h.ascensions, 1)
        old = g.to_dict()
        del old["ascensions"]
        self.assertEqual(Game.from_dict(old).ascensions, 0)
        old["infinities"] = 1
        self.assertEqual(Game.from_dict(old).ascensions, 100)

    def test_ruhig(self):
        from kreislauf.diagramm import FRUEH_DAUER, LAUF_STUFEN, pendel_x
        # bei 4 Bildern/s bewegt sich die Mitte pro Bild höchstens ein Feld
        for dauer in [st[-1] for st in LAUF_STUFEN] + [FRUEH_DAUER]:
            schritte = [abs(pendel_x(20, dauer, (i + 1) / 4, 9) - pendel_x(20, dauer, i / 4, 9)) for i in range(400)]
            self.assertLess(max(schritte), 1.0)

    def test_pendel_laufen_auseinander_und_treffen_sich(self):
        from kreislauf.diagramm import pendel_x
        # zwei Ringe über 20 Minuten in Zehntelsekunden: mal gleich, mal weit auseinander
        abstand = [abs(pendel_x(20, 48.0, i / 10, 0) - pendel_x(20, 48.0, i / 10, 1)) for i in range(12000)]
        self.assertGreater(sum(a < 0.5 for a in abstand), 100)
        self.assertGreater(max(abstand), 15)
        gleich = max(len(s) for s in "".join("x" if a <= 1 else " " for a in abstand).split())
        self.assertGreater(gleich, 50)   # zeitweise > 5 s fast übereinander


class HilfeTest(unittest.TestCase):
    def seiten(self, g, width=100):
        from kreislauf import hilfe
        out = []
        for i in range(len(hilfe.SEITEN)):
            z = hilfe.zeilen(i, g, width, "[Tab] Ansicht  [q] beenden", [("Ringe", "[1-0] Ring kaufen  [m] max")])
            self.assertTrue(z)
            self.assertTrue(all(len(t) <= width for _, t in z), [t for _, t in z if len(t) > width])
            out.append("\n".join(t for _, t in z))
        return out

    def test_anfang_ohne_spaetere_ebenen(self):
        text = "\n".join(self.seiten(Game()))
        for wort in ("Urknall", "Funken", "Grenzbruch", "Beförderung setzt"):
            self.assertNotIn(wort, text)
        self.assertIn("[m]", text)

    def test_nach_urknall_bleiben_ebenen_sichtbar(self):
        from kreislauf import hilfe
        g = Game()
        g.urknalls = 1
        g.upgrades = set()  # vom Urknall zurückgesetzt
        titel = [t for s, t in hilfe.zeilen(0, g, 100, "", []) if s == "h"]
        for t in ("Beförderung", "Unendlichkeit", "Grenzbruch", "Urknall"):
            self.assertIn(t, titel)
        self.assertTrue(any(t.startswith("• Herausforderungen") for _, t in hilfe.zeilen(0, g, 100, "", [])))
        text = " ".join(t for _, t in hilfe.zeilen(0, g, 100, "", []))
        self.assertIn("Automatik", titel)
        self.assertIn("×0,1", text)                     # Rat, wenn Auto-Urknall nie auslöst

    def test_spaeter_mit_haken(self):
        g = Game()
        g.urknalls = 3
        g.promotions = 1
        g.upgrades = {"grenzbruch", "challenges"}
        g.events = {"prestige": 300.0, "urknall": 30000.0}
        regeln, _, meilen, abz = self.seiten(g, 60)
        self.assertIn("Urknall", regeln)
        self.assertIn("1,798e308", regeln)
        self.assertIn("✓ Grenzbruch", meilen)        # gekauft, auch ohne Eintrag in der Chronik
        self.assertIn("✓ Erste Beförderung", meilen)
        self.assertIn("→ Erste Unendlichkeit", meilen)
        self.assertIn("1,798e308", meilen)
        self.assertIn("✓ Erstes Prestige", meilen)
        self.assertIn("✓   3", meilen)
        self.assertIn("·   5", meilen)


class AbzeichenTest(unittest.TestCase):
    def test_symbole_einspaltig_und_eindeutig(self):
        import unicodedata
        from kreislauf.abzeichen import ABZEICHEN
        self.assertEqual(len({a.key for a in ABZEICHEN}), len(ABZEICHEN))
        self.assertEqual(len({a.symbol for a in ABZEICHEN}), len(ABZEICHEN))
        for a in ABZEICHEN:
            self.assertEqual(len(a.symbol), 1, a.key)
            self.assertNotIn(unicodedata.east_asian_width(a.symbol), ("W", "F"), a.key)

    def test_neues_spiel_ohne_abzeichen(self):
        g = Game()
        g.pruefe_abzeichen()
        self.assertEqual(g.abzeichen, {})

    def test_stufen_steigen_und_bleiben(self):
        g = Game()
        g.prestiges = 150
        g.pruefe_abzeichen()
        self.assertEqual(g.abzeichen["prestige"], 2)          # Silber
        self.assertEqual(g.abzeichen["neustart"], 1)
        self.assertIn(("prestige", 2), g.neue_abzeichen)
        g.neue_abzeichen.clear()
        g.prestiges = 0                                       # z. B. nach einem Zurücksetzen
        g._reset_urknall()
        g.pruefe_abzeichen()
        self.assertEqual(g.abzeichen["prestige"], 2)
        self.assertEqual(g.neue_abzeichen, [])
        g.prestiges = 1000
        g.pruefe_abzeichen()
        self.assertEqual(g.abzeichen["prestige"], 3)          # Gold
        self.assertEqual(g.neue_abzeichen, [("prestige", 3)])

    def test_tick_prueft_hoechstens_einmal_pro_sekunde(self):
        g = Game()
        g.prestiges = 10
        g.tick(0.5)
        self.assertNotIn("prestige", g.abzeichen)
        g.tick(0.6)
        self.assertEqual(g.abzeichen["prestige"], 1)

    def test_ausgeschlafen_nur_bei_langem_offline(self):
        from kreislauf.abzeichen import AUSGESCHLAFEN_S
        g = Game()
        g.catch_up(AUSGESCHLAFEN_S - 60, max_steps=10)
        self.assertNotIn("ausgeschlafen", g.abzeichen)
        g.catch_up(AUSGESCHLAFEN_S, max_steps=10)
        self.assertEqual(g.abzeichen["ausgeschlafen"], 1)

    def test_speichern_und_alte_staende(self):
        g = Game()
        g.abzeichen = {"prestige": 2, "blitz": 1}
        h = Game.from_dict(json.loads(json.dumps(g.to_dict())))
        self.assertEqual(h.abzeichen, {"prestige": 2, "blitz": 1})
        d = g.to_dict()
        d["version"] = 6
        del d["abzeichen"]
        d["prestiges"] = 12
        alt = Game.from_dict(d)
        self.assertEqual(alt.abzeichen, {})
        alt.pruefe_abzeichen()                                # erste Prüfung holt alles nach
        self.assertEqual(alt.abzeichen["prestige"], 1)
        d["abzeichen"] = {"prestige": 9, "gibts_nicht": 1, "blitz": 0}
        self.assertEqual(Game.from_dict(d).abzeichen, {"prestige": 3})

    def test_hilfe_verraet_geheime_nicht(self):
        from kreislauf import hilfe
        g = Game()
        text = "\n".join(t for _, t in hilfe.zeilen(3, g, 110, "", []))
        self.assertNotIn("Schatten", text)
        self.assertNotIn("Energie", text)                     # Ebene Unendlichkeit noch unbekannt
        self.assertIn("Prestiges", text)
        g.abzeichen["blitz"] = 1
        g.fastest_inf = 5.0
        self.assertIn("Blitz", "\n".join(t for _, t in hilfe.zeilen(3, g, 110, "", [])))


class UrknallTest(unittest.TestCase):
    def ready(self, **kw):
        from kreislauf.urknall import URKNALL_MIN
        g = Game(**kw)
        g.upgrades |= {"auto_buy", "exp1", "gens", "grenzbruch", "chronik"}
        g.score = URKNALL_MIN
        return g

    def test_unlock_and_spark_gain(self):
        from kreislauf.urknall import URKNALL_LOG
        g = Game(score=D(10) ** URKNALL_LOG)
        self.assertFalse(g.can_urknall())          # erst nach dem Grenzbruch
        g = self.ready()
        self.assertTrue(g.can_urknall())
        self.assertEqual(g.funken_gain(), 3)
        g.score = D(10) ** (URKNALL_LOG * 2)
        self.assertEqual(g.funken_gain(), 48)
        g.nodes.add("funkenflug")
        self.assertEqual(g.funken_gain(), 96)

    def test_spark_gain_uses_run_record(self):
        """Prestige senkt die Punkte, aber nicht den Funken-Gewinn (Rekord des Durchlaufs zählt)."""
        from kreislauf.urknall import URKNALL_MIN
        g = self.ready()
        g.urknall_rekord = URKNALL_MIN * 10
        g.score = D(0)
        self.assertTrue(g.can_urknall())
        self.assertEqual(g.funken_gain(), 3)
        self.assertEqual(g.urknall(), 3)
        self.assertEqual(g.urknall_rekord, 0)

    def test_first_urknall_resets(self):
        g = self.ready(up=D(500), p_mult=D(1e9))
        g.promo_xp["tempo"] = 2 ** 9 - 1      # Level 9
        g.challenges_done.add("kurz")
        g.gens[0].bought = 3
        g.rebuy["tempo_plus"] = 2
        self.assertEqual(g.urknall(), 3)
        self.assertEqual((g.funken, g.funken_total, g.urknalls), (3, 3, 1))
        self.assertEqual(g.upgrades, {"auto_buy", "chronik"})  # Meilenstein 1
        self.assertEqual(g.up, 0)
        self.assertEqual(g.promo_levels()["tempo"], 4)  # Meilenstein 1: Hälfte
        self.assertEqual(g.challenges_done, set())
        self.assertEqual(g.gens[0].bought, 0)
        self.assertEqual(g.rebuy["tempo_plus"], 0)
        self.assertEqual((g.score, g.p_mult), (0, 1))
        self.assertIn("urknall", g.events)
        self.assertFalse(g.urknall())  # Punkte sind weg

    def test_milestones(self):
        g = self.ready(urknalls=19)
        g.promo_xp["tempo"] = 2 ** 40 - 1   # Level 40
        g.challenges_done.add("kurz")
        g.urknall()
        self.assertEqual(g.up, 100)                   # ab 2
        self.assertEqual(g.challenges_done, {"kurz"})  # ab 5
        self.assertEqual(g.promo_levels()["tempo"], 36)  # ab 12: 90 % der Level
        self.assertIn("grenzbruch", g.upgrades)        # ab 20
        self.assertEqual(g.slots(), 4)                 # 2 + Meilensteine 3 und 8

    def test_stars_only_before_first_infinity(self):
        from kreislauf.infinity import INF_LIMIT
        g = Game()
        self.assertFalse(g.toggle_star("lehrer"))     # vor dem ersten Urknall
        g = self.ready()
        g.urknall()
        self.assertTrue(g.toggle_star("lehrer"))
        self.assertTrue(g.toggle_star("schmied"))
        self.assertFalse(g.toggle_star("dynamo"))     # nur 2 Plätze
        self.assertEqual(g.rings[0].cost_ratio, D("1.15"))
        g.score = INF_LIMIT
        g.infinity()
        self.assertFalse(g.toggle_star("lehrer"))     # nach der ersten Unendlichkeit gesperrt
        self.assertIn("lehrer", g.stars)

    def test_star_effects(self):
        g = Game(urknalls=3, funken_total=D(99), p_mult=PROMOTION_MIN * 1000)
        base_speed, base_gain = g.modifiers().speed, g.modifiers().gain
        g.stars |= {"laeufer", "sammler"}
        self.assertAlmostEqual(g.modifiers().speed, base_speed * 4)
        self.assertAlmostEqual(float(g.modifiers().gain), float(base_gain) * 10, places=6)
        g.stars.add("lehrer")
        self.assertEqual(g.promo_effects(), promotion_effects({k: 10 for k in g.promo_xp}))

    def test_erinnerung_keeps_three_quarters(self):
        g = self.ready()
        g.nodes.add("erinnerung")
        g.promo_xp["ertrag"] = 2 ** 20 - 1   # Level 20
        g.urknall()
        self.assertEqual(g.promo_levels()["ertrag"], 15)

    def test_nodes_need_parents_and_funken(self):
        g = Game(funken=D(3))
        self.assertFalse(g.buy_node("nachgluehen"))   # braucht Glut
        self.assertTrue(g.buy_node("glut"))
        self.assertTrue(g.buy_node("nachgluehen"))
        self.assertEqual(g.funken, 0)
        self.assertAlmostEqual(g.modifiers().speed, 3.0)
        self.assertTrue(g.has("glut"))

    def test_u_challenges(self):
        g = self.ready()
        g.urknall()
        self.assertTrue(g.start_u_challenge("einsamkeit"))
        self.assertFalse(g.start_u_challenge("gegenwind"))  # nur eine
        self.assertEqual(g.max_rings(), 6)
        g.abort_u_challenge()
        g.start_u_challenge("gegenwind")
        g.p_exp = D(2)
        self.assertEqual(g.exponent(), D("1.6"))  # 2 × 0,8
        g.upgrades.add("grenzbruch")
        from kreislauf.urknall import URKNALL_MIN
        g.score = URKNALL_MIN
        g.urknall()
        self.assertIn("gegenwind", g.u_challenges_done)
        self.assertIsNone(g.u_challenge)
        self.assertEqual(g.modifiers().exp_add, D("0.05"))

    def test_u_challenge_spaeter_setzt_den_durchlauf_zurueck(self):
        g = self.ready()
        g.urknall()
        funken, urknalls = g.funken, g.urknalls
        g.urknall_infs, g.up = 3, D(500)
        g.upgrades.add("gens")
        self.assertFalse(g.stars_editable())
        self.assertTrue(g.start_u_challenge("gegenwind"))
        self.assertEqual(g.u_challenge, "gegenwind")
        self.assertEqual((g.funken, g.urknalls, g.urknall_infs), (funken, urknalls, 0))
        self.assertNotIn("gens", g.upgrades)
        self.assertLess(g.up, D(500))
        self.assertFalse(Game().start_u_challenge("gegenwind"))   # erst nach dem ersten Urknall

    def test_stillstand_stops_generators(self):
        g = self.ready()
        g.urknall()
        g.upgrades.add("gens")
        g.up = D(10)
        g.start_u_challenge("stillstand")
        self.assertFalse(g.buy_generator(0))

    def test_auto_urknall(self):
        g = self.ready()
        g.tick(1.0)
        self.assertEqual(g.urknalls, 0)              # ohne Uhrwerk nicht
        g = self.ready()
        g.nodes.add("uhrwerk")
        g.tick(1.0)
        self.assertEqual(g.urknalls, 1)

    def test_auto_urknall_misst_am_letzten_gewinn(self):
        g = self.ready(funken_total=D(100))
        g.nodes.add("uhrwerk")
        self.assertEqual(g.urknall_need(), 1)        # nicht an den Funken insgesamt
        g.tick(1.0)
        self.assertEqual(g.urknalls, 1)
        self.assertEqual(g.last_funken, 3)
        self.assertEqual(g.urknall_need(), 3)
        g.u_challenge = "stillstand"
        self.assertEqual(g.urknall_need(), 1)        # in Herausforderungen reicht ein Funke

    def test_auto_unendlichkeit_wartet_auf_freie_sterne(self):
        from kreislauf.game import INF_LIMIT
        from kreislauf.urknall import STAR_GRACE
        g = self.ready()
        g.urknall()
        g.upgrades.add("auto_infinity")
        g.score = INF_LIMIT
        self.assertEqual(g.sterne_frei(), 2)
        g.automate()
        self.assertEqual(g.infinities, 0)            # Plätze frei: warten
        g.stars |= {"lehrer", "laeufer"}
        g.automate()
        self.assertEqual(g.infinities, 1)            # alles belegt: sofort
        h = self.ready()
        h.urknall()
        h.upgrades.add("auto_infinity")
        h.score = INF_LIMIT
        h.urknall_time = STAR_GRACE
        h.automate()
        self.assertEqual(h.infinities, 1)            # Wartezeit vorbei

    def test_save_roundtrip_v8(self):
        g = Game(last_funken=D(5))
        self.assertEqual(Game.from_dict(json.loads(json.dumps(g.to_dict()))).last_funken, D(5))
        d = g.to_dict()
        del d["last_funken"]                         # Stand bis Version 7
        self.assertEqual(Game.from_dict(d).last_funken, 0)

    def test_save_roundtrip_v6(self):
        g = Game(funken=D(4), funken_total=D(9), urknalls=2, urknall_infs=1)
        g.nodes |= {"glut"}
        g.stars |= {"lehrer"}
        g.u_challenge = "einsamkeit"
        g.u_challenges_done |= {"stillstand"}
        h = Game.from_dict(json.loads(json.dumps(g.to_dict())))
        for k in ("funken", "funken_total", "urknalls", "nodes", "stars", "u_challenge", "u_challenges_done", "urknall_infs"):
            self.assertEqual(getattr(h, k), getattr(g, k), k)


class FormelTests(unittest.TestCase):
    def test_formel_zeigt_nur_freigeschaltete_teile(self):
        from kreislauf.hilfe import formel

        def text(g):
            return "".join(t for t, _ in formel(g))
        g = Game()
        self.assertEqual(text(g), "Punkte/s = Ringe·Runden/s")
        g.gens_active = lambda: True
        self.assertEqual(text(g), "Punkte/s = Ringe(Energie)·Runden/s")
        g.prestiges, g.p_exp = 1, D("1.03")
        self.assertEqual(text(g), "Punkte/s = (Ringe(Energie)·Prestige)^Exp·Runden/s")
        g.upgrades |= {"prestige_time"}
        self.assertEqual(text(g), "Punkte/s = (Ringe(Energie)·Prestige·Zeit)^Exp·Runden/s")

    def test_geduld_waechst_spaet_mit_dem_prestige_mult(self):
        g = Game(p_mult=D(10), run_time=3 * 60.0)
        self.assertAlmostEqual(float(g.geduld()), 2.0)                # früh: √(1 + 3)
        g.p_mult = D("1e400")
        self.assertAlmostEqual(float(log10(g.geduld())), 400 * 0.05 * 2, places=6)   # log2(4) = 2

    def test_formel_einfluss(self):
        from kreislauf.hilfe import formel
        g = Game(prestiges=1, p_mult=D("1e50"), p_exp=D(2))
        anteile = {t: a for t, a in formel(g) if a is not None}
        self.assertEqual(anteile["Prestige"], 1.0)          # 100 von 100 Stellen
        self.assertAlmostEqual(anteile["Exp"], 0.5, 2)       # Exponent 2 verdoppelt: 50 Stellen
        self.assertTrue(all(0 <= a <= 1 for a in anteile.values()))

    def test_wirkung_wird_aufgezeichnet_und_gespeichert(self):
        g = Game()
        for _ in range(130):
            g.tick(1.0)
        self.assertIn("Ringe", g.wirkung_verlauf)
        self.assertEqual(len(g.wirkung_verlauf["Ringe"].values), len(g.history.values))
        self.assertTrue(all(0 <= v <= 100 for v in g.wirkung_verlauf["Runden/s"].values))
        h = Game.from_dict(json.loads(json.dumps(g.to_dict())))
        self.assertEqual(h.wirkung_verlauf["Ringe"].values, g.wirkung_verlauf["Ringe"].values)
        d = g.to_dict()
        del d["wirkung_verlauf"]                     # Stand bis Version 8
        self.assertEqual(Game.from_dict(d).wirkung_verlauf, {})


class RoguelikeTests(unittest.TestCase):
    def lauf(self):
        g = Game.neuer_rogue()
        g.rogue.seed = 7
        return g

    def test_start_mit_bonus_hand(self):
        g = self.lauf()
        g.tick(1.0)
        self.assertEqual(g.rogue.hand_art, "bonus")
        self.assertEqual(len(g.rogue.hand), 4)
        self.assertEqual(len(set(g.rogue.hand)), 4)

    def test_wahl_wirkt_und_laeuft_ab(self):
        g = self.lauf()
        g.tick(1.0)
        g.rogue.hand = ["rueckenwind"]
        speed = g.modifiers().speed
        self.assertTrue(g.rogue_waehle(0))
        self.assertEqual(g.rogue.hand, [])
        self.assertAlmostEqual(g.modifiers().speed, speed * 3)
        g.total_time += 30 * 60
        g.rogue_tick()
        self.assertEqual(g.rogue.aktiv, [])
        self.assertAlmostEqual(g.modifiers().speed, speed)

    def test_kosten_karte(self):
        g = self.lauf()
        cost = g.rings[0].cost
        g.rogue.hand = ["rabatt"]
        g.rogue_waehle(0)
        self.assertEqual(g.rings[0].cost, cost / 100)
        g.prestiges = 0
        g._reset_run()                                  # auch nach einem Prestige
        self.assertEqual(g.rings[0].cost_mult, D("0.01"))

    def test_malus_hand_wird_nach_frist_gezogen_und_gibt_glueck(self):
        from kreislauf.karten import MALUS_FRIST
        g = self.lauf()
        g.tick(1.0)
        g.rogue.hand, g.rogue.hand_art = ["gegenwind", "rost", "steuer", "zoll"], "malus"
        g.total_time += MALUS_FRIST
        g.rogue_tick()
        self.assertEqual(g.rogue.hand, [])
        self.assertEqual(len(g.rogue.aktiv), 1)
        self.assertEqual(g.rogue.glueck, 1)

    def test_naechste_ziehung(self):
        from kreislauf.karten import MIN_ABSTAND, ZIEHUNG_VOR_INF
        g = self.lauf()
        g.tick(1.0)
        g.rogue.hand = []
        self.assertFalse(g.rogue_faellig())
        g.total_time += ZIEHUNG_VOR_INF
        self.assertTrue(g.rogue_faellig())               # vor der ersten Unendlichkeit: Zeit
        g.rogue_ziehe()
        g.rogue.hand = []
        g.infinities = 5
        self.assertFalse(g.rogue_faellig())              # Mindestabstand
        g.total_time += MIN_ABSTAND
        self.assertTrue(g.rogue_faellig())

    def test_neu_laden_wuerfelt_nicht_neu(self):
        g = self.lauf()
        g.tick(1.0)
        h = Game.from_dict(json.loads(json.dumps(g.to_dict())))
        self.assertEqual(h.rogue.hand, g.rogue.hand)
        self.assertEqual(h.rogue.stapel, g.rogue.stapel)
        g.rogue_waehle(0)
        h.rogue_waehle(0)
        g.rogue.hand = h.rogue.hand = []
        g.total_time = h.total_time = 3600
        g.rogue_ziehe()
        h.rogue_ziehe()
        self.assertEqual(g.rogue.hand, h.rogue.hand)

    def test_ziel_und_bestenliste_und_neuer_lauf(self):
        g = self.lauf()
        g.infinities = 1
        g.total_time = 1234
        g.rogue_tick()
        self.assertEqual(g.rogue.geschafft, 1234)
        self.assertEqual(g.rogue.bestenliste[0]["zeit"], 1234)
        h = Game.neuer_rogue(g)
        self.assertEqual(h.rogue.bestenliste, g.rogue.bestenliste)
        self.assertIsNone(h.rogue.geschafft)

    def test_normales_spiel_ohne_karten(self):
        g = Game()
        self.assertIsNone(g.rogue)
        g.tick(1.0)
        self.assertIsNone(Game.from_dict(json.loads(json.dumps(g.to_dict()))).rogue)

    def test_jede_karte_laesst_sich_nehmen(self):
        from kreislauf.karten import KARTE
        for key in KARTE:
            g = self.lauf()
            g.upgrades |= {"gens", "challenges", "grenzbruch"}
            g.score = D("1e400")
            g.up = D(1000)
            g.tick(1.0)
            g.rogue.hand = [key]
            self.assertTrue(g.rogue_waehle(0), key)
            for _ in range(5):
                g.tick(1.0)
            g.infinity()
            g.prestige()
            g.total_time += 3600
            g.tick(1.0)
            self.assertGreaterEqual(g.score, 0, key)


class SchmiedeTests(unittest.TestCase):
    def nach_urknall(self):
        from kreislauf.urknall import URKNALL_MIN
        g = Game(upgrades={"auto_buy", "exp1", "gens", "grenzbruch", "chronik"}, score=URKNALL_MIN)
        g.urknall()
        return g

    def test_schmiede_kostet_funken_und_macht_asche(self):
        import kreislauf.urknall as ur
        g = self.nach_urknall()
        self.assertFalse(Game().baue_schmiede())            # erst nach dem ersten Urknall
        g.funken = D(100)
        self.assertTrue(g.baue_schmiede())
        self.assertEqual(g.funken, 100 - ur.SCHMIEDE_KOSTEN)
        self.assertGreater(g.schmiede_kosten(), ur.SCHMIEDE_KOSTEN)
        g.urknall_rekord = D("1e2000")                      # 2000 Stellen
        rate = ur.ASCHE_RATE * 2 ** ur.ASCHE_POWER
        self.assertAlmostEqual(g.asche_rate(), rate)
        g.tick(10.0)
        self.assertAlmostEqual(float(g.asche), 10 * rate, places=6)

    def test_veredeln_hebt_den_ring_mult(self):
        import kreislauf.urknall as ur
        g = self.nach_urknall()
        r = g.rings[0]
        r.mult = D("1e20")
        g.asche = ur.VEREDEL_KOSTEN
        before = g.mult_product()
        self.assertTrue(g.veredeln(0))
        self.assertEqual(g.asche, 0)
        self.assertAlmostEqual(float(log10(g.ring_mult(r))), 20 * (1 + ur.VEREDEL_STUFE), places=6)
        self.assertGreater(g.mult_product(), before)
        self.assertFalse(g.veredeln(15))                    # Kern gibt es erst ab 12 Urknalls

    def test_stufe_wirkt_nur_mit_dem_upgrade(self):
        g = self.nach_urknall()
        g.asche = D(10_000)
        g.upgrades.add("exp1")                              # der Urknall hat es zurückgesetzt
        exp = g.modifiers().exp_add
        self.assertTrue(g.kaufe_stufe("exp1"))              # 200 Asche
        self.assertTrue(g.kaufe_stufe("exp1"))              # 2000 Asche
        self.assertEqual(g.stufe_kosten("exp1"), 200 * 100 * 2)
        self.assertFalse(g.kaufe_stufe("exp1"))             # 40 000: zu teuer
        self.assertEqual(g.modifiers().exp_add - exp, D("0.04"))
        g.upgrades.discard("exp1")
        self.assertEqual(g.plus("exp1"), 0)

    def test_urknall_behaelt_die_schmiede(self):
        from kreislauf.urknall import URKNALL_MIN
        g = self.nach_urknall()
        g.schmieden, g.asche, g.stufen = 3, D(42), {"exp1": 2}
        g.veredelung[2] = 4
        g.upgrades.add("grenzbruch")
        g.score = g.urknall_rekord = URKNALL_MIN
        g.urknall()
        self.assertEqual((g.schmieden, g.asche, g.stufen, g.veredelung[2]), (3, D(42), {"exp1": 2}, 4))
        self.assertEqual(g.urknall_rekord, 0)

    def test_auto_schmiede_wartet_auf_die_knoten(self):
        from kreislauf.urknall import NODES
        g = self.nach_urknall()
        g.funken = D(1000)
        g.schmiede_auto()
        self.assertEqual(g.schmieden, 0)
        g.nodes = {n.key for n in NODES if n.key != "kartenspiel"}
        g.asche = D(1000)
        g.schmiede_auto()
        self.assertGreater(g.schmieden, 0)
        self.assertLess(g.asche, 1000)

    def test_speichern_und_alter_stand(self):
        g = self.nach_urknall()
        g.schmieden, g.asche, g.stufen, g.urknall_rekord = 2, D("12.5"), {"exp2": 3}, D("1e999")
        g.veredelung[1] = 3
        d = g.to_dict()
        h = Game.from_dict(d)
        self.assertEqual((h.schmieden, h.asche, h.stufen, h.veredelung, h.urknall_rekord),
                         (2, D("12.5"), {"exp2": 3}, g.veredelung, D("1e999")))
        d["stufen"] = ["exp1"]                              # Version 13/14: Liste
        self.assertEqual(Game.from_dict(d).stufen, {"exp1": 1})
        for k in ("schmieden", "asche", "stufen", "veredelung", "urknall_rekord"):
            del d[k]
        h = Game.from_dict(d)
        self.assertEqual((h.schmieden, h.asche, h.stufen, h.veredelung), (0, 0, {}, [0] * len(h.rings)))


class SterneVormerkenTests(unittest.TestCase):
    def test_vormerken_gilt_ab_dem_naechsten_urknall(self):
        from kreislauf.urknall import STARS, URKNALL_MIN
        g = Game(upgrades={"grenzbruch"}, score=URKNALL_MIN)
        g.urknall()
        a, b, c = (s.key for s in STARS[:3])
        g.toggle_star(a)
        g.urknall_infs = 1                                   # jetzt festgelegt
        self.assertFalse(g.toggle_star(b))
        self.assertTrue(g.toggle_star_next(b))
        self.assertEqual((g.stars, g.stars_next), ({a}, {a, b}))
        self.assertFalse(g.toggle_star_next(c))              # 2 Plätze, beide vorgemerkt
        d = Game.from_dict(g.to_dict())
        self.assertEqual(d.stars_next, {a, b})
        g.upgrades.add("grenzbruch")
        g.score = URKNALL_MIN
        g.urknall()
        self.assertEqual((g.stars, g.stars_next), ({a, b}, None))

    def test_ohne_vormerkung_bleibt_alles(self):
        from kreislauf.urknall import STARS, URKNALL_MIN
        g = Game(upgrades={"grenzbruch"}, score=URKNALL_MIN, urknalls=1, stars={STARS[0].key})
        g.urknall()
        self.assertEqual(g.stars, {STARS[0].key})
        self.assertIsNone(Game.from_dict({k: v for k, v in g.to_dict().items() if k != "stars_next"}).stars_next)


class AutoUpgradeTests(unittest.TestCase):
    def test_kauft_upgrades_und_bleibt_beim_urknall(self):
        from kreislauf.urknall import URKNALL_MIN
        g = Game(upgrades={"auto_upgrade", "auto_buy"}, up=D(10))
        g.tick(1.0)
        self.assertTrue({"exp1", "speed1", "chronik"} <= g.upgrades)
        self.assertLess(g.up, 10)
        g.auto["upgrade"] = False
        g.up = D(1000)
        g.tick(1.0)
        self.assertEqual(g.up, 1000)                        # aus: kauft nichts
        g.upgrades.add("grenzbruch")
        g.score = URKNALL_MIN
        g.urknall()
        self.assertIn("auto_upgrade", g.upgrades)


class AutoGeneratorenTests(unittest.TestCase):
    def test_kauft_generatoren_nur_wenn_an(self):
        g = Game(upgrades={"gens", "auto_gens"}, up=D(100))
        g.tick(1.0)
        self.assertGreater(sum(x.bought for x in g.gens), 0)
        self.assertLess(g.up, min(x.cost for x in g.gens))   # kauft, bis die UP nicht mehr reichen
        g.auto["gens"] = False
        g.up = D(1000)
        g.tick(1.0)
        self.assertEqual(g.up, 1000)


class AutoFuellstandTests(unittest.TestCase):
    def test_misst_nur_mit_verlauf_und_zeigt_zuenden(self):
        from collections import deque
        g = Game(score=D("1e12"), p_mult=D(2), upgrades={"auto_prestige"})
        g.auto["prestige_factor"] = 2.0          # neuer Mult 8 ≥ 2 × 2: zündet
        g.tick(1.0)
        self.assertEqual(g.prestiges, 1)         # ohne deque: Automatik läuft, misst aber nicht
        g = Game(score=D("1e12"), p_mult=D(2), upgrades={"auto_prestige"}, auto_verlauf=deque())
        g.auto["prestige_factor"] = 2.0
        g.tick(1.0)
        (_, stand, gezuendet), = g.auto_verlauf
        self.assertGreaterEqual(stand["prestige"], 1.0)
        self.assertEqual(gezuendet, "prestige")
        g.score, g.auto["prestige_factor"] = D("1e12"), 100.0   # 8 < 100 × 8: zündet nicht
        g.tick(1.0)
        self.assertLess(g.auto_verlauf[-1][1]["prestige"], 1.0)
        self.assertIsNone(g.auto_verlauf[-1][2])


class GeneratorKaufTests(unittest.TestCase):
    def test_kauft_immer_den_guenstigsten(self):
        g = Game(upgrades={"gens"}, up=D(10_000))
        n = g.generatoren_kaufen()
        self.assertGreater(n, 1)
        self.assertLess(g.up, min(x.cost for x in g.gens))      # nichts mehr bezahlbar
        self.assertEqual(Game(up=D(10_000)).generatoren_kaufen(), 0)   # ohne Upgrade „gens“ nichts
class VerbundTest(unittest.TestCase):
    def partner(self, fortschritt, pid="a1b2c3d4"):
        return {"id": pid, "name": "P", "fortschritt": fortschritt, "urknalls": 0, "zeit": 0.0}

    def test_ohne_partner_kein_bonus(self):
        g = Game()
        base = g.modifiers()
        g.set_partners([])
        self.assertEqual(g.vb_speed, 1.0)
        self.assertEqual(g.vb_gain, D(1))
        self.assertEqual(g.modifiers().speed, base.speed)

    def test_partner_bonus_gedeckelt(self):
        from kreislauf.game import VB_MAX_N, VB_PARTNER
        g = Game()
        g.set_partners([self.partner(0.0)])
        self.assertAlmostEqual(g.vb_speed, 1 + VB_PARTNER)
        g.set_partners([self.partner(0.0, f"0000000{i}") for i in range(9)])
        self.assertAlmostEqual(g.vb_speed, 1 + VB_PARTNER * VB_MAX_N)
        self.assertAlmostEqual(g.modifiers().speed, Game().modifiers().speed * g.vb_speed)

    def test_sog_nur_bei_rueckstand_und_gedeckelt(self):
        from kreislauf.game import VB_SOG_DIGITS, VB_SOG_MAX, VB_SOG_UP
        g = Game(best_score=D("1e50"))
        g.set_partners([self.partner(40.0)])        # Partner liegt hinten
        self.assertEqual((g.vb_gain, g.vb_up), (D(1), D(1)))
        g.set_partners([self.partner(70.0)])        # knapp 20 Punkte Rückstand
        s = (70.0 - g.progress()) / VB_SOG_MAX
        self.assertAlmostEqual(float(log10(g.vb_gain)), VB_SOG_DIGITS * s, places=5)
        self.assertAlmostEqual(float(g.vb_up), 1 + VB_SOG_UP * s, places=5)
        g.set_partners([self.partner(1e9)])         # gefälschter Riesenwert
        self.assertAlmostEqual(float(log10(g.vb_gain)), VB_SOG_DIGITS, places=5)
        self.assertAlmostEqual(float(g.vb_up), 1 + VB_SOG_UP, places=5)

    def test_sog_auf_up(self):
        g = Game(score=D("1e309"))
        g.challenges_done |= {"teuer"}
        base = g.up_gain()
        g.set_partners([self.partner(1e9)])
        self.assertGreater(g.up_gain(), base)

    def test_sog_hilft_beim_aufholen(self):
        g, h = Game(), Game()
        h.set_partners([self.partner(100.0)])
        for _ in range(300):
            for x in (g, h):
                x.tick(1.0)
                x.buy_all()
        self.assertGreater(h.progress(), g.progress() + 5)
        self.assertLess(h.progress(), 100.0 + 1)

    def test_save_roundtrip_v7(self):
        g = Game(pool_id="a1b2c3d4", pool_name="Laptop")
        g.set_partners([self.partner(12.5, "deadbeef")])
        h = Game.from_dict(json.loads(json.dumps(g.to_dict())))
        self.assertEqual((h.pool_id, h.pool_name, h.partners), (g.pool_id, g.pool_name, g.partners))
        self.assertEqual(h.vb_speed, g.vb_speed)

    def test_migration_v15(self):
        d = Game().to_dict()
        d["version"] = 15
        for k in ("pool_id", "pool_name", "partners"):
            del d[k]
        g = Game.from_dict(d)
        self.assertEqual((g.pool_id, g.pool_name, g.partners), ("", "", []))
        self.assertEqual(g.vb_speed, 1.0)

    def test_kaputte_partner_werden_uebergangen(self):
        d = Game().to_dict()
        d["partners"] = [{"id": "x"}, "unsinn", self.partner(3.0)]
        self.assertEqual(len(Game.from_dict(d).partners), 1)
