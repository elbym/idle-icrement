import unittest

from kreislauf import kurven
from kreislauf.kurven import FORMEN, GRUND_RINGE, URKNALL_DAUER, tempo_faktor, zeit_faktor


class KurvenTests(unittest.TestCase):
    def test_enden_und_flaeche(self):
        for i, form in enumerate(FORMEN):
            self.assertAlmostEqual(form.f(0.0), 0.0, places=6, msg=i)
            self.assertAlmostEqual(form.f(1.0), 1.0, places=6, msg=i)
            n = 4000
            mittel = sum(form.g((j + 0.5) / n) for j in range(n)) / n
            self.assertAlmostEqual(mittel, 0.5, places=3, msg=i)

    def test_faellt_nie(self):
        # Ein gekauftes Level darf einen Ring nie langsamer machen
        for i, form in enumerate(FORMEN):
            last = -1.0
            for j in range(3001):
                v = form.f(j / 3000)
                self.assertGreaterEqual(v, last - 1e-12, msg=(i, j))
                last = v

    def test_rot_flacht_ab_weiss_steigt_spaet(self):
        rot, weiss = FORMEN[0], FORMEN[GRUND_RINGE - 1]
        self.assertGreater(rot.g(0.25), 0.25)    # früh schneller als die Gerade
        self.assertLess(rot.g(1.0), 1.0)         # am Ende langsamer
        self.assertLess(weiss.g(0.5), 0.5)       # lange langsamer
        self.assertGreater(weiss.g(1.0), 2.0)    # am Ende viel schneller

    def test_wendepunkte_wandern(self):
        # Jeder Grund-Ring erreicht die Hälfte seines Endwerts später als der vorige
        def halb(form):
            lo, hi = 0.0, 1.0
            for _ in range(40):
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if form.f(mid) < 0.5 else (lo, mid)
            return lo
        stellen = [halb(FORMEN[i]) for i in range(GRUND_RINGE)]
        self.assertEqual(stellen, sorted(stellen))

    def test_formstaerke_null_ist_linear(self):
        for i in range(len(FORMEN)):
            for x in (0.0, 0.3, 0.77, 1.0):
                self.assertAlmostEqual(tempo_faktor(i, x, w=0.0), x)

    def test_ausserhalb_und_unbekannt(self):
        self.assertEqual(tempo_faktor(0, -1.0), 0.0)
        self.assertAlmostEqual(tempo_faktor(0, 2.0), tempo_faktor(0, 1.0))
        self.assertEqual(tempo_faktor(99, 0.4), 0.4)   # Ring ohne Form: linear

    def test_urknall_ringe_im_level_linear(self):
        for i in range(GRUND_RINGE, len(FORMEN)):
            self.assertAlmostEqual(tempo_faktor(i, 0.37), 0.37)

    def test_zeit_kurve_mittel_eins_und_steigt(self):
        n = 2000
        for i in range(GRUND_RINGE, len(FORMEN)):
            werte = [zeit_faktor(i, (j + 0.5) / n * URKNALL_DAUER) for j in range(n)]
            self.assertAlmostEqual(sum(werte) / n, 1.0, places=2)
            self.assertTrue(all(b >= a - 1e-12 for a, b in zip(werte, werte[1:])))
            self.assertEqual(zeit_faktor(i, 0.0), 0.0)
            self.assertAlmostEqual(zeit_faktor(i, 5 * URKNALL_DAUER), zeit_faktor(i, URKNALL_DAUER))

    def test_zeit_kurve_grund_ringe_und_w_null(self):
        self.assertEqual(zeit_faktor(0, 100.0), 1.0)
        self.assertEqual(zeit_faktor(GRUND_RINGE, 100.0, w=0.0), 1.0)

    def test_teufelstreppe(self):
        self.assertAlmostEqual(kurven.kern(0.5), 0.5)          # mittleres Drittel ist flach
        self.assertAlmostEqual(kurven.kern(0.4), 0.5)
        self.assertAlmostEqual(kurven.kern(1 / 9 + 0.01), 0.25)

    def test_neu_einstellen(self):
        alt = (kurven.S_STEIL, kurven.FORM_STAERKE)
        try:
            kurven.neu_einstellen(k=20, w=0.5)
            self.assertAlmostEqual(tempo_faktor(0, 0.5), 0.5 * kurven.FORMEN[0].g(0.5) + 0.25)
        finally:
            kurven.neu_einstellen(*alt)


if __name__ == "__main__":
    unittest.main()
