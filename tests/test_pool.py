import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from unittest import mock

from kreislauf.pool import (
    ACTIVE_SECONDS,
    MAX_PROGRESS,
    Entry,
    GitError,
    Pool,
    active_partners,
    clean_name,
    entry_path,
    new_id,
    parse_entry,
    read_entries,
    write_entry,
)


class EntryTests(unittest.TestCase):
    def test_roundtrip(self):
        e = Entry(id=new_id(), name="Laptop", fortschritt=123.5, urknalls=2, spielzeit=60.0, zeit=1000.0)
        self.assertEqual(parse_entry(json.loads(json.dumps(e.to_dict()))), e)

    def test_kaputte_eintraege(self):
        for data in (None, {}, {"id": "zz", "fortschritt": 1, "zeit": 1}, {"id": "a1b2c3d4", "fortschritt": "x", "zeit": 1},
                     {"id": "a1b2c3d4", "fortschritt": float("nan"), "zeit": 1}, [1, 2]):
            self.assertIsNone(parse_entry(data), data)

    def test_werte_werden_begrenzt(self):
        e = parse_entry({"id": "a1b2c3d4", "name": "x" * 50 + "\x1b", "fortschritt": 1e300, "urknalls": -3, "zeit": 5})
        self.assertEqual(e.fortschritt, MAX_PROGRESS)
        self.assertEqual(e.urknalls, 0)
        self.assertLessEqual(len(e.name), 16)
        self.assertTrue(e.name.isprintable())
        self.assertEqual(clean_name("", "a1b2c3d4"), "Rechner-a1b2")

    def test_aktive_partner(self):
        now = 1_000_000.0
        own = Entry("00000001", "ich", 1.0, zeit=now)
        fresh = Entry("00000002", "neu", 1.0, zeit=now - 60)
        old = Entry("00000003", "alt", 1.0, zeit=now - ACTIVE_SECONDS - 1)
        self.assertEqual(active_partners([own, fresh, old], own.id, now), [fresh])

    def test_lesen_und_schreiben(self):
        with tempfile.TemporaryDirectory() as root:
            self.assertEqual(read_entries(root), [])
            e = Entry("a1b2c3d4", "A", 5.0, zeit=1.0)
            write_entry(root, e)
            # Datei unter falschem Namen und kaputte Datei werden übergangen
            with open(os.path.join(root, "pool", "ffffffff.json"), "w") as f:
                json.dump(Entry("a1b2c3d5", "B", 1.0, zeit=1.0).to_dict(), f)
            with open(os.path.join(root, "pool", "00000000.json"), "w") as f:
                f.write("{kaputt")
            self.assertEqual(read_entries(root), [e])

    def test_pool_ohne_git(self):
        with tempfile.TemporaryDirectory() as root:
            write_entry(root, Entry("00000002", "B", 9.0, zeit=time.time()))
            pool = Pool(root, "00000001", "A", use_git=False)
            pool.publish(Entry("00000001", "A", 3.0, zeit=time.time()))
            pool.sync()
            self.assertEqual([p.id for p in pool.partners()], ["00000002"])
            self.assertTrue(os.path.exists(entry_path(root, "00000001")))
            self.assertEqual(pool.last_error, "")

    def test_https_remote_gibt_hinweis(self):
        res = subprocess.CompletedProcess([], 128, "", "fatal: could not read Username for 'https://github.com': terminal prompts disabled\n")
        with tempfile.TemporaryDirectory() as root, mock.patch("subprocess.run", return_value=res):
            with self.assertRaisesRegex(GitError, "auf SSH umstellen"):
                Pool(root, "00000001", "A")._git("push")


@unittest.skipUnless(shutil.which("git"), "git fehlt")
class GitPoolTests(unittest.TestCase):
    """Zwei Klone eines leeren Repositorys gleichen sich ab (dauert etwas länger)."""

    def git(self, cwd, *args):
        subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)

    def test_zwei_rechner(self):
        with tempfile.TemporaryDirectory() as tmp:
            remote = os.path.join(tmp, "remote.git")
            self.git(tmp, "init", "-q", "--bare", remote)
            clones = []
            for name in ("a", "b"):
                path = os.path.join(tmp, name)
                self.git(tmp, "clone", "-q", remote, path)
                clones.append(path)
            pa = Pool(clones[0], "0000000a", "A")
            pb = Pool(clones[1], "0000000b", "B")
            now = time.time()
            pa.publish(Entry("0000000a", "A", 10.0, zeit=now))
            pb.publish(Entry("0000000b", "B", 20.0, zeit=now))
            pa.sync()   # leeres Repository: erster Push legt den Zweig an
            pb.sync()   # muss A's Commit holen, bevor der Push gelingt
            pa.sync()
            self.assertEqual(pa.last_error, "")
            self.assertEqual(pb.last_error, "")
            self.assertEqual([(p.id, p.fortschritt) for p in pa.partners()], [("0000000b", 20.0)])
            self.assertEqual([(p.id, p.fortschritt) for p in pb.partners()], [("0000000a", 10.0)])

    def test_kein_repository(self):
        with tempfile.TemporaryDirectory() as root:
            pool = Pool(root, "0000000a", "A")
            pool.publish(Entry("0000000a", "A", 1.0, zeit=time.time()))
            pool.sync()
            self.assertTrue(pool.last_error.startswith("git "))
            self.assertIsNone(pool.last_ok)


if __name__ == "__main__":
    unittest.main()
