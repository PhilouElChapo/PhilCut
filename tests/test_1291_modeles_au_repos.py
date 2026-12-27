"""1.4.220 (Philippe, 27/12 : « Pop Suzanne toujours pas appris », « oui mais si case cochée, et quand PhilCut ne fait rien, par morceaux »,
« n'oublie pas le problème de durée »)."""
import io, os, sys, tempfile, unittest, zipfile
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import bibliotheque_creations as B, brouillon3d as B3, distant, film_motion as F, miroir, synchro_modeles as SM, voix_entrainement as VE

REL = "creations_partagees/voix/v1/modele_entraine.pth"


def archive(graine=b"a", n=2_700_000):
    f = io.BytesIO()
    with zipfile.ZipFile(f, "w") as z:
        z.writestr("poids", graine * n)
    return f.getvalue()


class Drive:
    """Un Google Drive à morceaux : ce qu'il a reçu survit à la fermeture de PhilCut."""
    dernier_code = None

    def __init__(self):
        self.f, self.sessions, self.bouts, self.n = {}, {}, [], 0

    def modifies(self, dossier):
        out = {}
        for k, (c, d) in self.f.items():
            if k.startswith(dossier.rstrip("/") + "/"):
                r = k[len(dossier.rstrip("/")) + 1:].split("/")
                import hashlib
                out[r[0]] = (len(c), d, False, hashlib.md5(c).hexdigest()) if len(r) == 1 else (0, "", True, "")
        return out

    def session_morceaux(self, chemin, total):
        s = f"s{len(self.sessions)}"
        self.sessions[s] = [chemin, bytearray()]
        return s

    def morceau(self, session, bout, debut, total):
        if session not in self.sessions:
            self.dernier_code = 404
            raise distant.ErreurDistant("404")
        chemin, recu = self.sessions[session]
        if bout:
            assert debut == len(recu)
            recu += bout
            self.bouts.append(len(bout))
        if len(recu) == total:
            self.n += 1
            self.f[chemin] = (bytes(recu), f"2027-01-01T00:00:{self.n:02d}Z")
        return len(recu)

    def lire_morceau(self, chemin, debut, longueur):
        return self.f[chemin][0][debut:debut + longueur]


class Modeles(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.compte = {"id": "c1", "type": "gdrive", "dossier": "/"}
        for cible, v in (("app.miroir.dossier_miroir", lambda c: os.path.join(self.d, "m")), ("app.config.dossier_donnees", lambda: self.d)):
            p = mock.patch(cible, v)
            p.start()
            self.addCleanup(p.stop)
        self.ici = os.path.join(self.d, "m", "PhilCut", *REL.split("/"))
        os.makedirs(os.path.dirname(self.ici))
        self.p, self.e = {"synchro_modeles": True}, Drive()

    def poser(self, c):
        with open(self.ici, "wb") as f:
            f.write(c)

    def test_par_morceaux_et_repris(self):
        c = archive()
        self.poser(c)
        self.assertEqual(SM.avancer({}, self.compte, emplacement=self.e), (0, 0, False))          # case décochée : rien
        self.assertEqual(self.e.sessions, {})
        libres = iter([True, True, False])
        self.assertEqual(SM.avancer(self.p, self.compte, lambda: next(libres), emplacement=self.e), (0, 0, True))
        self.assertEqual(len(self.e.bouts), 1)                                                     # un morceau, puis on reprend la main
        self.assertEqual(SM.avancer(self.p, self.compte, emplacement=self.e), (1, 0, False))
        self.assertEqual((len(self.e.sessions), sum(self.e.bouts)), (1, len(c)))                   # aucun octet envoyé deux fois
        self.assertEqual(self.e.f["/PhilCut/" + REL][0], c)
        self.assertEqual(SM.avancer(self.p, self.compte, emplacement=self.e), (0, 0, False))
        self.assertEqual(sum(self.e.bouts), len(c))

    def test_session_perimee(self):
        self.poser(archive())
        libres = iter([True, True, False])
        SM.avancer(self.p, self.compte, lambda: next(libres), emplacement=self.e)
        self.e.sessions.clear()
        self.assertEqual(SM.avancer(self.p, self.compte, emplacement=self.e)[0], 1)

    def test_recu_sur_un_autre_poste_puis_retire(self):
        c = archive(b"z")
        self.e.f["/PhilCut/" + REL] = (c, "2027-01-01T00:00:00Z")
        self.assertEqual(SM.avancer(self.p, self.compte, emplacement=self.e), (0, 1, False))
        self.assertEqual(open(self.ici, "rb").read(), c)
        os.remove(self.ici)                                                                        # retiré ici : il ne revient pas de force
        self.assertEqual(SM.avancer(self.p, self.compte, emplacement=self.e), (0, 0, False))
        self.assertIn("/PhilCut/" + REL, self.e.f)

    def test_synchro_ordinaire_ne_le_touche_pas(self):
        self.poser(archive())
        en_route = self.ici + ".part0"
        open(en_route, "wb").close()
        envois = []
        self.e.envoyer = lambda l, d: envois.append(d)
        with mock.patch.object(miroir, "_empreinte", side_effect=AssertionError("relu")):
            miroir.synchroniser({}, self.compte, emplacement=self.e)
        self.assertEqual(envois, [])
        self.assertTrue(os.path.exists(self.ici))


class VoixRangee(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        for cible, v in (("app.bibliotheque_creations.dossier", lambda p: os.path.join(self.d, "b")), ("app.config.dossier_donnees", lambda: self.d)):
            p = mock.patch(cible, v)
            p.start()
            self.addCleanup(p.stop)
        self.a = {"nom": "abc", "pas": 300, "chant_s": 90.0, "parole_s": 0.0, "sons": ["x"], "timbre": ""}
        self.e = B.garder({}, "voix", "Pop Suzanne", donnees={"attend_modal": self.a})

    def recevoir(self, params, nom, sortie, prog, arret):
        self.assertFalse(os.path.abspath(sortie).startswith(os.path.abspath(os.path.join(self.d, "b"))))       # hors du dossier synchronisé
        with open(sortie, "wb") as f:
            f.write(archive())

    def test_ancien_fichier_ouvert(self):
        vrai = os.replace

        def refuse(a, b):
            if str(b).endswith("modele_entraine.pth"):
                raise PermissionError("utilisé par un autre processus")
            return vrai(a, b)
        with mock.patch("os.replace", refuse):
            e = VE.recuperer(self.e, {}, executer=self.recevoir)
        self.assertTrue(VE.modele(e))
        self.assertEqual((e["donnees"]["entrainee"]["sons"], VE.attend_modal(e)), (["x"], {}))

    def test_arrive_mais_pas_range(self):
        with open(os.path.join(self.e["dossier"], "modele_entraine.pth"), "wb") as f:
            f.write(archive()[:-40])                                                               # coupé : jamais inscrit
        self.assertFalse(VE.modele(VE.adopter(B.lire({}, "voix", self.e["id"]), {})))
        with open(os.path.join(self.e["dossier"], "modele_entraine.pth"), "wb") as f:
            f.write(archive())
        e = VE.adopter(B.lire({}, "voix", self.e["id"]), {})
        self.assertTrue(VE.modele(e))
        self.assertEqual((e["donnees"]["entrainee"]["chant_s"], VE.attend_modal(e)), (90.0, {}))

    def test_timbre_rate_ne_perd_pas_le_modele(self):
        t = os.path.join(self.d, "t.wav")
        open(t, "wb").close()
        self.e = B.garder({}, "voix", "Pop Suzanne", donnees={"attend_modal": dict(self.a, timbre=t)}, ident=self.e["id"])
        with mock.patch.object(VE, "garder_reference", side_effect=OSError("disque")):
            self.assertTrue(VE.modele(VE.recuperer(self.e, {}, executer=self.recevoir)))


class Duree(unittest.TestCase):
    def film(self, **p):
        return {"plans": [dict({"titre": "Hangar", "texte": "x", "duree": 10, "genre": "filme"}, **p)], "dossier": tempfile.mkdtemp(), "taille": [1280, 720]}

    def test_la_mienne_commande(self):
        from app import blender, motion_pro as MP
        vues = []
        with mock.patch.object(blender, "trouver", lambda p: "b"), mock.patch.object(F, "preparer_guide", lambda *a: ({"id": "plan01", "en": "walk", "duree": 10}, {})), \
                mock.patch.object(MP, "scene_plan3d", lambda *a, **k: dict(B3.scene_exemple() if hasattr(B3, "scene_exemple") else {"objets": [], "camera": {"cles": []}}, duree=6.0)), \
                mock.patch.object(MP, "brouillon_plan3d", lambda p, plan, scene, *a: vues.append(scene) or {"scene": scene}):
            F.brouillon({}, self.film(), 0)
        self.assertEqual(vues[0]["duree"], 10)

    def test_plus_courte_que_demande(self):
        from app import moteur
        for recue, attendu in ((5.0, (5.0, 10.0)), (9.9, None), (10.4, None)):
            with mock.patch.object(moteur, "sonder", lambda c, r=recue: {"duree": r}):
                self.assertEqual(F.duree_recue(self.film(), 0, "x.mp4"), attendu)


class Repos(unittest.TestCase):
    def test_calcul_ou_souris(self):
        from app import taches
        r = SM.Repos(type("F", (), {"editeurs": lambda s: []})())
        with mock.patch.object(taches, "_EN_COURS", set()):
            self.assertTrue(r.regarder())                                                          # autre fenêtre devant : au repos
            t = taches.Tache(lambda t: None)
            with mock.patch.object(taches.Tache, "isRunning", lambda s: True):
                taches._EN_COURS.add(t)
                self.assertFalse(r.regarder())
                t.de_fond = True
                self.assertTrue(r.regarder())
            taches._EN_COURS.clear()


if __name__ == "__main__":
    unittest.main(exit=False)
    sys.stdout.flush()
    os._exit(0)
