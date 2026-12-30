"""1.4.233 (Philippe, 30/12) : « Laisser faire l'IA » : une phrase, une vidéo, ses fiches jointes, rien d'imposé."""
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun

APP = commun.application()
from PySide6.QtWidgets import QWidget
from app import bibliotheque_creations as B, choix_moteur as CM, generateurs_video as GV, ia, sequence_ia as Q, video_libre as VL
from app.widgets import debordements
from test_1292_images_refusees import png


class Libre(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-test1302-")
        self.params = {"clef_fal": "f", "clef_xai": "x", "clef_gemini": "g"}
        self.envois = []

        def generer(_p, ident, consigne, sortie, duree=5, format_="16:9", image=None, *a, **k):
            self.envois.append({"m": ident, "c": consigne, "d": duree, "f": format_, "image": image, "refs": k.get("references"), "son": k.get("son")})
            with open(sortie, "wb") as f:
                f.write(b"v")
            return sortie
        self.n = 0

        def seq_dossier(seq):
            d = os.path.join(self.d, "seq")
            os.makedirs(d, exist_ok=True)
            return d
        for cible, nom, par in ((B, "dossier", lambda p: os.path.join(self.d, "b")), (GV, "generer", generer), (Q, "dossier", seq_dossier),
                                (Q, "_anglais", lambda t, *a, **k: t), (ia, "generer_image_refs", lambda *a, **k: png(3))):
            m = mock.patch.object(cible, nom, par)
            m.start()
            self.addCleanup(m.stop)
        self.sec = self.fiche("personnage", "Secrétaire", {"mode": "invente"})

    def fiche(self, genre, nom, donnees=None, desc="blonde, tailleur gris"):
        f = {}
        for r, c in (("planche", 40), ("gros_plan1", 60), ("image1", 80)):
            p = os.path.join(self.d, f"{nom}_{r}.png")
            with open(p, "wb") as x:
                x.write(png(c))
            f[r] = p
        return B.garder({}, genre, nom, desc, f, donnees or {})

    def test_sa_fiche_part_et_l_ia_est_libre(self):
        cites = VL.citees(self.params, "la secrétaire traverse le bureau et sourit")
        self.assertEqual([e["nom"] for e, _n in cites], ["Secrétaire"])
        m = GV.modele(VL.conseille(self.params, cites), self.params)
        self.assertEqual(CM.famille(m["id"]), "muse", "quelqu'un à reconnaître : celui qui tient les visages, le moins cher à note égale")
        seq = VL.creation("la secrétaire traverse le bureau et sourit", m, 8, "9:16", cites)
        with mock.patch.object(Q, "image_depart", side_effect=AssertionError("rien à composer : les fiches partent")):
            f = VL.fabriquer(seq, self.params)
        e = self.envois[0]
        self.assertEqual((e["m"], e["d"], e["f"], e["image"], e["son"]), ("muse-2-ref", 8, "9:16", None, False))
        self.assertEqual([os.path.basename(x) for x in e["refs"][0][1]], ["gros_plan1.png", "planche.png"], "inventée : jamais sa photo")
        self.assertTrue(e["c"].startswith("Character A traverse le bureau et sourit."), e["c"])
        self.assertIn("You direct", e["c"])
        self.assertNotIn("Camera: steady", e["c"])
        self.assertEqual(seq["plans"][0]["prises"], [f])
        s = VL.vers_assistant(seq)
        self.assertEqual((s["plans"][0]["consigne"], s["plans"][0]["fichier"], "libre" in s), ("", f, False))

    def test_un_moteur_sans_fiches_part_d_une_image_composee(self):
        cites = VL.citees(self.params, "la secrétaire sourit")
        m = GV.modele("grok-15-lite", self.params)
        self.assertTrue(VL.compose(self.params, m, cites))
        self.assertAlmostEqual(VL.prix(self.params, m, 5, cites=cites) - VL.prix({"clef_xai": "x"}, m, 5, cites=cites), 0.04)
        VL.fabriquer(VL.creation("la secrétaire sourit", m, 5, "16:9", cites), self.params)
        self.assertTrue(self.envois[0]["image"])
        self.assertIn("blonde", self.envois[0]["c"])

    def test_sans_personne_le_moins_cher(self):
        ms = VL.moteurs(self.params)
        self.assertEqual(VL.conseille(self.params, []), ms[0]["id"])
        self.assertEqual([m["prix_s"] for m in ms], sorted(m["prix_s"] for m in ms))
        self.assertEqual(VL.conseille({}, []), "")

    def test_l_accord(self):
        cites = VL.citees(self.params, "la secrétaire")
        self.assertFalse(VL.accord_a_dire(cites))
        self.assertTrue(VL.accord_a_dire(cites, "/ma/photo.png"))
        self.fiche("personnage", "Paul", {"mode": "reel"})
        self.assertTrue(VL.accord_a_dire(VL.citees(self.params, "Paul marche")))

    def fenetre(self, texte="", params=None):
        from app.dialogues_video_libre import DialogueVideoLibre
        ed = QWidget()
        ed.params = self.params if params is None else params
        ed.projet = type("P", (), {"format": "16:9"})()
        d = DialogueVideoLibre(ed, texte)
        d._test_oui = d._test_sans_lecteur = True
        self.garde = ed, d
        return ed, d

    def attendre(self, d):
        fin = time.time() + 15
        while d.tache is not None and time.time() < fin:
            APP.processEvents()
            time.sleep(0.01)
        self.assertIsNone(d.tache)

    def test_la_fenetre(self):
        self.fiche("personnage", "Directrice Paris", {"mode": "invente"})
        phimax = self.fiche("personnage", "Directrice Phimax", {"mode": "invente"})
        ed, d = self.fenetre("la directrice salue")
        self.assertFalse(d.w_choix.isHidden())
        d.choix["directrice"] = phimax["id"]
        d.suivi.maj()
        self.assertEqual([e["nom"] for e, _n in d._cites], ["Directrice Phimax"])
        self.assertIn("0,64", d.b_faire.text())
        d.show()
        APP.processEvents()
        self.assertEqual(debordements(d), [])
        d.fabriquer()
        self.attendre(d)
        self.assertEqual(d.prises.count(), 1)
        self.assertIn("autre prise", d.b_faire.text())
        time.sleep(1.1)
        d.fabriquer()
        self.attendre(d)
        self.assertEqual(d.prises.count(), 2, "la première prise reste")
        recu = []
        ass = mock.Mock(seq={"plans": []})
        ass.reprendre_sequence = recu.append
        ed.assistant_creation = lambda: ass
        d.travailler()
        self.assertEqual(len(recu[0]["plans"][0]["prises"]), 2)

    def test_sans_clef_et_accord(self):
        _ed, d = self.fenetre("un phare", {})
        self.assertFalse(d.b_faire.isEnabled())
        self.assertIn("clef", d.etat.text())
        self.fiche("personnage", "Paul", {"mode": "reel"})
        _ed, d = self.fenetre("Paul marche")
        self.assertFalse(d.b_faire.isEnabled())
        d.accord.setChecked(True)
        self.assertTrue(d.b_faire.isEnabled())


if __name__ == "__main__":
    unittest.main()
