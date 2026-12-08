"""1.4.71 : lecture en continu (relais local, en-têtes du flux, plages) ; vidéos IA réécrites sans réencodage ; sauts
brusques repérés ; image de départ et action vérifiées avant de payer."""
import http.server
import os
import socketserver
import subprocess
import tempfile
import threading
import unittest
import urllib.request
from unittest import mock

import commun
commun.application()
from app import flux_local as FL, moteur


class Amont(http.server.BaseHTTPRequestHandler):
    """Un « serveur de vidéos » qui exige un en-tête et sert des plages (au plus 1 Mo à la fois, comme un serveur qui freine)."""
    donnees = b""
    vus = []

    def log_message(self, *_a):
        pass

    def do_GET(self):
        if self.headers.get("User-Agent") != "client-du-flux":
            self.send_response(403)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        a, _s, b = self.headers.get("Range", "bytes=0-").replace("bytes=", "").partition("-")
        a = int(a)
        b = min(int(b) if b else len(self.donnees) - 1, a + 1024 * 1024 - 1, len(self.donnees) - 1)
        Amont.vus.append((a, b))
        self.send_response(206)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Content-Length", str(b - a + 1))
        self.send_header("Content-Range", f"bytes {a}-{b}/{len(self.donnees)}")
        self.end_headers()
        self.wfile.write(self.donnees[a:b + 1])


class TestRelais(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = tempfile.mkdtemp()
        cls.video = commun.video_test(d, "v.mp4", duree=6)
        Amont.donnees = open(cls.video, "rb").read()
        cls.srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Amont)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.amont = f"http://127.0.0.1:{cls.srv.server_address[1]}/videoplayback"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        FL.fermer()

    def test_entetes_et_plages(self):
        loc = FL.ouvrir(self.amont, {"User-Agent": "client-du-flux"})
        self.assertTrue(loc.startswith("http://127.0.0.1:"))
        r = urllib.request.urlopen(urllib.request.Request(loc, headers={"Range": "bytes=100-"}))
        corps = r.read()
        self.assertEqual(r.status, 206)
        self.assertEqual(corps, Amont.donnees[100:], "toute la plage, demandée par morceaux au serveur")
        r = urllib.request.urlopen(urllib.request.Request(loc, headers={"Range": "bytes=10-19"}))
        self.assertEqual(r.read(), Amont.donnees[10:20])
        sans = FL.ouvrir(self.amont, {})
        with self.assertRaises(urllib.error.HTTPError):
            urllib.request.urlopen(sans).read()

    def test_lecture_par_ffmpeg(self):
        """Le moteur de lecture (FFmpeg) lit le flux et y cherche un passage."""
        loc = FL.ouvrir(self.amont, {"User-Agent": "client-du-flux"})
        r = subprocess.run([moteur.ffmpeg(), "-v", "error", "-ss", "3", "-i", loc, "-frames:v", "1", "-f", "null", "-"],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_flux_ytdlp(self):
        from app import videos_en_ligne as VL
        sortie = ['{"url": "%s", "http_headers": {"User-Agent": "client-du-flux"}}' % self.amont]
        with mock.patch.object(VL, "_lancer_ytdlp", return_value=sortie) as l:
            loc = VL.flux("https://www.youtube.com/watch?v=x", video=False)
        self.assertIn("bestaudio", l.call_args[0][0][3])
        self.assertEqual(urllib.request.urlopen(urllib.request.Request(loc, headers={"Range": "bytes=0-9"})).read(), Amont.donnees[:10])


class TestPlansIA(unittest.TestCase):
    def _saut(self):
        d = tempfile.mkdtemp()
        a, b = os.path.join(d, "a.mp4"), os.path.join(d, "b.mp4")
        subprocess.run([moteur.ffmpeg(), "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=24:d=2", "-pix_fmt", "yuv420p", a], check=True)
        subprocess.run([moteur.ffmpeg(), "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x180:r=24:d=2", "-pix_fmt", "yuv420p", b], check=True)
        s = os.path.join(d, "s.mp4")
        subprocess.run([moteur.ffmpeg(), "-v", "error", "-i", a, "-i", b, "-filter_complex", "[0:v][1:v]concat=n=2:v=1[v]", "-map", "[v]",
                        "-pix_fmt", "yuv420p", "-bf", "0", s], check=True)
        return a, s

    def test_sauts(self):
        from app import pas_a_pas as P
        a, s = self._saut()
        self.assertEqual(P.sauts(a), [], "une vidéo continue ne saute pas")
        t = P.sauts(s)
        self.assertEqual(len(t), 1)
        self.assertAlmostEqual(t[0], 2.0, delta=0.05)

    def test_normaliser(self):
        from app import pas_a_pas as P
        a, s = self._saut()
        self.assertTrue(P.normaliser(s))
        r = subprocess.run([moteur.ffmpeg(), "-v", "error", "-i", s, "-f", "null", "-"], capture_output=True)
        self.assertEqual(r.returncode, 0)
        self.assertNotIn(b"ctts", open(s, "rb").read())

    def test_depart_et_action(self):
        from app import sequence_ia as Q
        with mock.patch("app.ia.demander", return_value={"ok": False, "pourquoi": "elle est déjà au bureau",
                                                         "action_proposee": "elle ouvre son ordinateur"}) as d:
            r = Q.depart_et_action({}, "/tmp/x.png", "elle entre dans le bureau")
        self.assertFalse(r["ok"])
        self.assertIn("entre dans le bureau", d.call_args[0][1])
        self.assertEqual(r["action_proposee"], "elle ouvre son ordinateur")


class TestDepartDansAssistant(unittest.TestCase):
    def test_message_et_action_reprise(self):
        import time
        from PySide6.QtWidgets import QApplication, QMessageBox
        from app.config import Parametres
        pa = Parametres()
        pa.update(bienvenue_vue=True, maj_auto=False, synchro=False)
        pa.enregistrer()
        from app.fenetre import Fenetre
        f = Fenetre()
        ed = f.nouveau_projet("16:9")
        d = ed.assistant_creation()
        img = os.path.join(tempfile.mkdtemp(), "depart.png")
        import numpy as np, cv2
        cv2.imwrite(img, np.zeros((90, 160, 3), np.uint8))
        d.seq["plans"] = [{"action": "elle entre dans le bureau", "image": img, "personnages": []}]
        d._test_depart_ia = True
        appels = []
        with mock.patch.object(d, "_cloud", return_value=True), \
                mock.patch("app.sequence_ia.depart_et_action", return_value={"ok": False, "pourquoi": "déjà au bureau",
                                                                             "action_proposee": "elle ouvre son ordinateur"}), \
                mock.patch.object(QMessageBox, "exec", lambda m: appels.append(m.text()) or m.buttons()[0].click() or 0), \
                mock.patch.object(QMessageBox, "clickedButton", lambda m: m.buttons()[0]), \
                mock.patch.object(d, "fabriquer", side_effect=AssertionError("ne doit pas fabriquer")):
            self.assertFalse(d._depart_coherent())
            fin = time.time() + 20
            while not appels and time.time() < fin:
                QApplication.processEvents()
                time.sleep(0.02)
            for _k in range(20):
                QApplication.processEvents()
        self.assertTrue(appels and "déjà au bureau" in appels[0])
        self.assertEqual(d.seq["plans"][0]["action"], "elle ouvre son ordinateur", "l'action proposée est reprise")
        d.close()
        ed.projet.modifie = False


if __name__ == "__main__":
    unittest.main()
