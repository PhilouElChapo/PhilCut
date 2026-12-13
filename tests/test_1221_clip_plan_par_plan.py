"""1.4.124 (Philippe, 01/12 et 13/12 21h34) : le clip d'après une musique, plan par plan comme la Directrice : on prépare
l'image de départ (dernière image du plan d'avant s'il continue l'action, gratuit ; sinon composée, payante, demandée), on la
regarde, on paie la vidéo, on la garde ou on refait une prise, puis le plan suivant."""
import os, shutil, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import clip_groupe as CG
from test_0966 import _chanson, attendre


def clip_fictif(d, video):
    def pl(i, groupe, qui, chant=False, reprend=None):
        return {"debut": i * 2.0, "fin": i * 2.0 + 2.0, "partie": "couplet", "groupe": groupe, "energie": 0.5, "action": f"a{i}",
                "action_en": "", "qui": qui, "camera": "", "chant": chant, "reprend": reprend, "consigne": "", "image": "",
                "fichier": "", "levres": ""}
    return {"dossier": d, "moteur": "", "chemin": video, "analyse": {}, "groupe": [], "lieu": "concert",
            "plans": [pl(0, "A", ["guitare"]), pl(1, "A", ["guitare"]), pl(2, "A", ["batterie"]), pl(3, "A", ["guitare"], reprend=0),
                      pl(4, "A", ["batterie"], chant=True), pl(5, "B", ["batterie"])]}


class Logique(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.video = commun.video_test(self.d, "p.mp4", duree=2)
        self.c = clip_fictif(self.d, self.video)

    def test_ordre_et_raccords(self):
        c = self.c
        self.assertEqual(CG.prochain(c), 0)
        self.assertIsNone(CG.continue_de(c, 0))
        c["plans"][0]["fichier"] = self.video
        self.assertIsNone(CG.continue_de(c, 1))               # pas encore gardé
        CG.garder(c, 0)
        self.assertEqual(CG.prochain(c), 1)
        self.assertEqual(CG.continue_de(c, 1), 0)             # même partie, mêmes musiciens : raccord
        c["plans"][1].update(fichier=self.video, garde=True)
        self.assertIsNone(CG.continue_de(c, 2))               # autres musiciens : image composée
        c["plans"][2].update(fichier=self.video, garde=True)
        self.assertEqual(CG.prochain(c), 4)                   # le plan 4 reprend le plan 1 : sauté
        self.assertIsNone(CG.continue_de(c, 4))               # un plan chanté a sa propre image (visage face caméra)

    def test_depart_raccord_gratuit(self):
        c = self.c
        c["plans"][0].update(fichier=self.video, garde=True)
        with mock.patch.object(CG, "image_depart", side_effect=AssertionError("ne doit pas payer")):
            ch, genre = CG.preparer_depart(c, 1, {})
        self.assertEqual(genre, "raccord")
        self.assertTrue(os.path.exists(ch))

    def test_autre_prise(self):
        c = self.c
        c["plans"][0].update(fichier=self.video, image="x.png")
        CG.autre_prise(c, 0)
        self.assertEqual(c["plans"][0]["fichier"], "")
        self.assertEqual(c["plans"][0]["image"], "x.png")      # même image de départ
        self.assertEqual(c["plans"][0]["prises"], [self.video])


class Fenetre(unittest.TestCase):
    def test_un_plan_de_bout_en_bout(self):
        from app.fenetre import Fenetre as F
        from app import generateurs_video as GV, moteur
        f = F([])
        ed = f._editeur_ou_nouveau()
        self.addCleanup(lambda: setattr(ed.projet, "modifie", False))
        p = ed.projet
        m = p.ajouter_media(_chanson(), moteur.sonder(_chanson()))
        cs = p.ajouter_clip(m["id"], "audio", 0.0)
        ed.params["clef_fal"] = "essai"
        self.addCleanup(lambda: ed.params.pop("clef_fal", None))
        d = ed.clip_groupe(cs, {"lieu": "concert"})
        d.separer.setChecked(False)
        d.ecouter()
        attendre(lambda: d.clip is not None and not d._en_calcul())
        d.accord.setChecked(True)
        d.images.setChecked(False)
        d._test_oui = True
        self.assertTrue(d.pas.isChecked())
        self.assertTrue(d.b_fabriquer.isHidden())
        self.assertFalse(d.b_depart.isHidden())
        rendu = commun.video_test(tempfile.mkdtemp(), "r.mp4", duree=8)
        img = os.path.join(tempfile.mkdtemp(), "dep.png")
        moteur.lancer(["-y", "-v", "error", "-ss", "1", "-i", rendu, "-frames:v", "1", img])

        def faux_depart(clip, i, params):
            clip["plans"][i]["image"] = img
            return img

        def faux_gen(params, ident, consigne, sortie, duree=5, format_="16:9", image=None, progression=None, arret=lambda: False):
            shutil.copy(rendu, sortie)
            return sortie
        with mock.patch.object(CG, "image_depart", faux_depart), mock.patch.object(GV, "generer", faux_gen):
            i = CG.prochain(d.clip)
            d.pas_depart()
            attendre(lambda: not d._en_calcul() and "Image de départ prête" in d.etat.text(), 30)
            self.assertFalse(d.b_video.isHidden())               # l'image est là : on la regarde avant de payer
            self.assertIn("$", d.b_video.text())
            d.pas_video()
            attendre(lambda: not d._en_calcul() and "Plan fabriqué" in d.etat.text(), 60)
            self.assertFalse(d.b_garder.isHidden())
            d.pas_garder()
        self.assertTrue(d.clip["plans"][i].get("garde"))
        self.assertNotEqual(CG.prochain(d.clip), i)
        self.assertTrue(d.b_poser.isEnabled())
        d.close()


if __name__ == "__main__":
    unittest.main()
