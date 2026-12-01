"""1.4.18 (Philippe, 01/12 : son1.mp3 de 9 Mo coupé à 20 s et renvoyé chaque minute, tout le Drive relu à chaque fois) :
un envoi qui échoue attend (1, 2, 4… min) sans bloquer les autres ; sans changement ici, le Drive n'est pas interrogé ;
délai adapté à la taille ; gros fichiers par morceaux."""
import os, sys, tempfile, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import miroir, distant


class Faux:
    def __init__(self):
        self.distants, self.appels, self.envoyes = {}, 0, []
        self.refus = set()

    def modifies(self, dossier):
        self.appels += 1
        return {k.split("/")[-1]: v for k, v in self.distants.items() if os.path.dirname(k) == dossier}

    def envoyer(self, local, chemin):
        if os.path.basename(chemin) in self.refus:
            raise distant.ErreurDistant("The write operation timed out")
        self.envoyes.append(chemin)
        self.distants[chemin] = (os.path.getsize(local), str(time.time()), False)

    def telecharger(self, chemin, local):
        raise AssertionError("rien à recevoir")


class TestSynchro(unittest.TestCase):
    def setUp(self):
        miroir.ECHECS.clear()
        self.compte = {"id": "essai_1148_" + str(time.time()).replace(".", ""), "type": "gdrive", "dossier": "/"}
        self.ici = os.path.join(miroir.dossier_miroir(self.compte), "PhilCut")

    def _ecrire(self, nom, n=10):
        with open(os.path.join(self.ici, nom), "wb") as f:
            f.write(b"x" * n)

    def test_echec_n_empeche_pas_les_autres(self):
        e = Faux()
        e.refus = {"son1.mp3"}
        self._ecrire("son1.mp3", 1000)
        self._ecrire("fiche.json")
        r = miroir.synchroniser({}, self.compte, emplacement=e, sens=set(miroir.ENVOIS))
        self.assertEqual(r, (0, 1))
        self.assertEqual([os.path.basename(x) for x in e.envoyes], ["fiche.json"])
        self.assertEqual(miroir.ECHECS["son1.mp3"][0], 1)
        e.refus = set()
        miroir.synchroniser({}, self.compte, emplacement=e, sens=set(miroir.ENVOIS))
        self.assertEqual(len(e.envoyes), 1)                    # en attente : pas retenté tout de suite
        miroir.ECHECS["son1.mp3"] = (1, time.time() - 1)
        miroir.synchroniser({}, self.compte, emplacement=e, sens=set(miroir.ENVOIS))
        self.assertEqual(len(e.envoyes), 2)
        self.assertNotIn("son1.mp3", miroir.ECHECS)

    def test_rien_de_neuf_pas_d_appel(self):
        e = Faux()
        self._ecrire("fiche.json")
        miroir.synchroniser({}, self.compte, emplacement=e, sens=set(miroir.ENVOIS))
        n = e.appels
        miroir.synchroniser({}, self.compte, emplacement=e, sens=set(miroir.ENVOIS))
        self.assertEqual(e.appels, n)
        time.sleep(0.02)
        self._ecrire("fiche.json", 20)
        miroir.synchroniser({}, self.compte, emplacement=e, sens=set(miroir.ENVOIS))
        self.assertGreater(e.appels, n)

    def test_drive_par_morceaux(self):
        g = distant.GoogleDrive.__new__(distant.GoogleDrive)
        g.c, g._ids, g.jeton, g.expire = {"id": "x", "type": "gdrive"}, {"/": "root", "/PhilCut": "dossier"}, "j", time.time() + 999
        g.log = lambda *a: None
        vus = []

        class Rep:
            def __init__(s, h=None, corps=b"{}"):
                s.headers, s._c = h or {}, corps

            def read(s):
                return s._c

            def __enter__(s):
                return s

            def __exit__(s, *a):
                pass

        def ouvrir(req):
            vus.append((req.get_method(), req.get_header("Content-range"), len(req.data or b"")))
            if "uploadType=resumable" in req.full_url:
                return Rep({"Location": "https://session"})
            fin = int(req.get_header("Content-range").split("-")[1].split("/")[0]) + 1
            if fin < 5_500_000:
                g.dernier_code = 308
                raise distant.ErreurDistant("308")
            return Rep(corps=b'{"id": "nouveau"}')
        g._ouvrir = ouvrir
        g._appel = lambda *a, **k: {"files": []}
        f = os.path.join(tempfile.mkdtemp(), "son1.mp3")
        with open(f, "wb") as x:
            x.write(b"0" * 5_500_000)
        g.envoyer(f, "/PhilCut/son1.mp3")
        self.assertEqual(vus[0][0], "POST")
        self.assertEqual(len(vus), 1 + 3)                       # session + 3 morceaux de 2 Mo
        self.assertEqual(g._ids["/PhilCut/son1.mp3"], "nouveau")


if __name__ == "__main__":
    unittest.main()


class TestBibliothequeVoix(unittest.TestCase):
    def test_narration_dite_pas_chantee(self):
        from app import dialogues_mes_voix as DMV, voix as V
        vus = []
        anc = V.lire
        V.lire = lambda texte, sortie, params, moteur="local", voix=None, vitesse=1.0: vus.append((moteur, voix)) or sortie
        try:
            DMV.dire_essai("female voice, alto", "/tmp/x.wav", {}, "fr", "cloud", None)
            DMV.dire_essai("male voice, baritone", "/tmp/x.wav", {}, "fr", "cloud", None)
        finally:
            V.lire = anc
        self.assertEqual(vus, [("gemini", "Kore"), ("gemini", "Charon")])

    def test_boutons_et_ecoute(self):
        from PySide6.QtWidgets import QPushButton, QWidget, QCheckBox
        from app import bibliotheque_creations as B
        from app.dialogues_bibliotheque_creations import DialogueBibliothequeCreations
        import wave
        d0 = tempfile.mkdtemp()
        f = os.path.join(d0, "voix.wav")
        with wave.open(f, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(b"\0\0" * 1600)
        ed = QWidget()
        ed.params = {}
        x = B.garder(ed.params, "voix", "Essai 1148", "voix claire", {"voix_seule": f}, {"accord": True, "role": "chanteuse"})
        dl = DialogueBibliothequeCreations(ed)
        dl.courante = x
        dl._detail()
        textes = [b.text() for b in dl.findChildren(QPushButton)]
        self.assertIn("▶ Ecouter", textes)
        self.assertTrue(any("ma voix" in c.text() for c in dl.findChildren(QCheckBox)))
        self.assertEqual(dl._sons(x)[0][0], "La voix isolée (le timbre gardé)")


class TestFenetreDansEcran(unittest.TestCase):
    def test_ramenee(self):
        from PySide6.QtWidgets import QDialog
        from app import ecran
        d = QDialog()
        d.resize(400, 300)
        d.show()
        app.processEvents()
        dispo = ecran.place(d)
        d.move(dispo.left() + 10, dispo.top() - 200)
        ecran.rentrer(d)
        self.assertGreaterEqual(d.frameGeometry().top(), dispo.top())
        d.hide()


class TestArreterCalcul(unittest.TestCase):
    def test_repartir_et_precedent_pendant_un_calcul(self):
        from PySide6.QtWidgets import QDialog, QPushButton, QVBoxLayout
        from app import widgets as W

        class FausseTache:
            arret = False

            def isRunning(self):
                return not self.arret
        d = QDialog()
        QVBoxLayout(d).addWidget(QPushButton("Fermer"))
        rouverts = []
        W.fenetre_de_travail(d, rouvrir=lambda: rouverts.append(1))
        d.tache, d._test_oui = FausseTache(), True
        d.b_repartir.click()
        self.assertTrue(d.tache.arret)
        self.assertEqual(rouverts, [1])
