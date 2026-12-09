"""1.4.73 : « Chanter avec ma voix » (Seed-VC) et « Refaire la lumière d'un objet » (IC-Light) sur ce poste : commande du
moteur, progression, erreurs, remise de la voix sur la musique, contour gardé ; fenêtre « Chanter avec ma voix »."""
import json
import os
import sys
import tempfile
import textwrap
import unittest
from unittest import mock

import commun
commun.application()
import numpy as np
from app import labo_local as LL, moteur, packs_ia as P

FAUX = textwrap.dedent('''
    import sys, shutil
    a = sys.argv[1:]
    def v(k):
        return a[a.index(k) + 1] if k in a else ""
    open(v("--sortie") + ".args", "w", encoding="utf-8").write("\\n".join(a))
    if "--echouer" in " ".join(a) or "echec" in v("--consigne"):
        print("PHILCUT_ERREUR plus de mémoire sur la carte", flush=True)
        sys.exit(1)
    print("PHILCUT 0.500 moitié", flush=True)
    if a[0] == "voix":
        shutil.copy(v("--source"), v("--sortie"))
    else:
        import cv2, numpy as np
        im = cv2.imread(v("--image"), cv2.IMREAD_UNCHANGED)
        im[..., :3] = 200
        cv2.imwrite(v("--sortie"), im)
    print("PHILCUT 1.000 fini", flush=True)
''')


def son(chemin, freq=440, duree=2.0):
    moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", f"sine=frequency={freq}:duration={duree}", "-ac", "1", "-ar", "44100",
                   chemin])
    return chemin


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.script = os.path.join(self.d, "faux_labo.py")
        open(self.script, "w", encoding="utf-8").write(FAUX)
        self.env = mock.patch.dict(os.environ, {"PHILCUT_LABO_PYTHON": sys.executable, "PHILCUT_LABO_SCRIPT": self.script,
                                                "PHILCUT_LABO_MODELES": "dit=/x/dit.pth;rmvpe=/x/rmvpe.pt"})
        self.env.start()
        self.addCleanup(self.env.stop)


class Commande(Base):
    def test_commande_et_roles(self):
        cmd = LL._commande("voixchant", ["--source", "a.wav"])
        self.assertEqual(cmd[:3], [sys.executable, self.script, "voix"])
        self.assertIn("dit=/x/dit.pth", cmd)
        self.assertEqual(LL._commande("lumiere", [])[2], "lumiere")

    def test_roles_installes(self):
        os.environ.pop("PHILCUT_LABO_MODELES")
        with mock.patch.object(P, "etat", return_value={"voixchant_local": {"roles": {"dit": "seedvc.pth", "rmvpe": "rmvpe.pt"}}}), \
                mock.patch.object(P, "dossier_modele", return_value="/modeles/voix"):
            cmd = LL._commande("voixchant", [])
        self.assertIn("dit=" + os.path.join("/modeles/voix", "seedvc.pth"), cmd)

    def test_executable_du_labo(self):
        self.assertTrue(P.executable("labo").endswith("philcut_labo.py"))

    def test_a_telecharger_compte_le_moteur_requis(self):
        man = {"moteurs": {"labo": {"requiert": "levres", P.systeme(): {"taille": 1000}},
                           "levres": {P.systeme(): {"taille": 5000}}},
               "modeles": {}}
        m = {"genre": "voixchant", "moteur": "labo", "fichiers": [{"nom": "a", "taille": 10}]}
        with mock.patch.object(P, "manifeste", return_value=man), mock.patch.object(P, "modeles", return_value={"k": m}), \
                mock.patch.object(P, "installe", return_value=False), mock.patch.object(P, "moteur_installe", return_value=False), \
                mock.patch.object(P, "deja_ailleurs", return_value=None), mock.patch.object(P, "moteur_gpu_du_modele", return_value=None):
            self.assertEqual(P.a_telecharger("k"), 10 + 1000 + 5000)


class Voix(Base):
    def test_conversion_et_progression(self):
        src, ref = son(os.path.join(self.d, "chant.wav")), son(os.path.join(self.d, "moi.wav"), 220)
        vu = []
        out = LL.convertir_voix(src, ref, os.path.join(self.d, "out.wav"), 0.85, -12, 15, progression=lambda f, t: vu.append((f, t)),
                                debut=0.2, fin=0.6)
        self.assertTrue(os.path.exists(out))
        self.assertIn((0.4, "moitié"), [(round(f, 3), t) for f, t in vu])
        args = open(out + ".args", encoding="utf-8").read().split("\n")
        self.assertEqual(args[args.index("--ressemblance") + 1], "0.85")
        self.assertEqual(args[args.index("--demi-tons") + 1], "-12")
        self.assertEqual(args[args.index("--pas") + 1], "15")

    def test_erreur_du_moteur_dite(self):
        with self.assertRaises(RuntimeError) as e:
            LL.lancer("lumiere", ["--consigne", "echec", "--sortie", os.path.join(self.d, "x.png")])
        self.assertIn("plus de mémoire", str(e.exception))

    def test_chanter_remet_la_voix_sur_la_musique(self):
        morceau = son(os.path.join(self.d, "morceau.wav"), 330, 3.0)

        def separer(source, dossier, params=None, progression=None, arret=None):
            return {"voix": son(os.path.join(dossier, "v.wav"), 660, 3.0), "musique": son(os.path.join(dossier, "m.wav"), 110, 3.0),
                    "bruits": son(os.path.join(dossier, "b.wav"), 50, 3.0)}
        ref = son(os.path.join(self.d, "moi.wav"), 220, 30.0)
        out = LL.chanter_avec_ma_voix(morceau, ref, os.path.join(self.d, "final.wav"), garder=0.2, separer=separer)
        f = moteur.sonder(out)
        self.assertAlmostEqual(float(f.get("duree") or 0), 3.0, delta=0.2)
        args = open(os.path.join(os.path.dirname(out), "final.wav"), "rb").read()
        self.assertGreater(len(args), 1000)


class Lumiere(Base):
    def test_contour_garde(self):
        img = np.zeros((40, 60, 4), np.uint8)
        img[10:30, 20:40] = (90, 90, 90, 255)
        out = LL.refaire_lumiere(img, "droite", "warm sunset light", graine=7)
        self.assertEqual(out.shape, img.shape)
        self.assertTrue((out[..., 3] == img[..., 3]).all())
        self.assertEqual(int(out[20, 30, 0]), 200)


class Manque(unittest.TestCase):
    def test_dit_quoi_installer(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("PHILCUT_LABO_PYTHON", None)
            with mock.patch.object(LL.sys, "platform", "win32"), mock.patch.object(LL, "pret", return_value=False):
                self.assertIn("Préférences", LL.manque("lumiere"))
            with mock.patch.object(LL.sys, "platform", "linux"):
                self.assertTrue(LL.manque("voixchant"))


class Fenetre(Base):
    def test_accord_obligatoire(self):
        from app.dialogues_chant import DialogueChanter
        d = DialogueChanter(None, {}, son(os.path.join(self.d, "m.wav")), son(os.path.join(self.d, "r.wav")))
        self.assertFalse(d.b_essai.isEnabled())
        d.accord.setChecked(True)
        self.assertTrue(d.b_essai.isEnabled() and d.b_tout.isEnabled())
        with mock.patch("app.widgets.ouvrir_fichier", return_value=os.path.join(self.d, "r.wav")):
            d.choisir_reference()
        self.assertFalse(d.accord.isChecked())     # une nouvelle voix : l'accord se redonne
        d.close()


class ScriptDuMoteur(unittest.TestCase):
    def test_roles_et_commande_inconnue(self):
        sys.path.insert(0, os.path.join(commun.RACINE, "outils_dev"))
        import philcut_labo as PL
        self.assertEqual(PL.roles(["a=/x/y.pt", "b = /z"]), {"a": "/x/y.pt", "b": "/z"})
        self.assertEqual(PL.main(["autre"]), 2)
        self.assertEqual(set(PL.DIRECTIONS), {"gauche", "droite", "haut", "bas", "aucune"})


class Catalogue(unittest.TestCase):
    def test_noms_uniques_et_essai_nomme(self):
        sys.path.insert(0, os.path.join(commun.RACINE, "outils_dev"))
        import moteur_labo as ML
        for cle, m in ML.MODELES.items():
            noms = [n for *_r, n in m["fichiers"]]
            self.assertEqual(len(noms), len(set(noms)), cle)
            self.assertIn(cle, open(os.path.join(commun.RACINE, "outils_dev", "essai_labo.py"), encoding="utf-8").read())
        self.assertEqual(set(LL.MODELES.values()), set(ML.MODELES))
        self.assertEqual({m["genre"] for m in ML.MODELES.values()}, set(LL.MODELES))
        self.assertTrue(all(g in P.GENRES for g in LL.MODELES))
        json.dumps(ML.MODELES)


if __name__ == "__main__":
    unittest.main()
