"""1.4.183 (Philippe, 22/12 : la fenêtre de synchronisation revenait sans cesse pour une fiche personnage) : une fiche de la
bibliothèque changée des deux côtés est réunie sans fenêtre ; un envoi raté n'arrête plus tout et ne la repropose pas."""
import json, os, sys, time, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import distant, miroir, synchro_plan

REL = "creations_partagees/personnage/p1/fiche.json"


class Drive:
    def __init__(self):
        self.f, self.refus, self.n = {}, False, 0

    def poser(self, rel, contenu):
        self.n += 1
        self.f["/PhilCut/" + rel] = (contenu, f"2026-12-20T20:0{self.n}:00Z")

    def modifies(self, dossier):
        out = {}
        for k, (c, d) in self.f.items():
            if k.startswith(dossier.rstrip("/") + "/"):
                reste = k[len(dossier.rstrip("/")) + 1:].split("/")
                out[reste[0]] = (len(c), d, False, "") if len(reste) == 1 else (0, "", True, "")
        return out

    def envoyer(self, local, chemin):
        if self.refus:
            raise distant.ErreurDistant("403")
        self.poser(chemin[len("/PhilCut/"):], open(local, "rb").read())

    def telecharger(self, chemin, local):
        with open(local, "wb") as g:
            g.write(self.f[chemin][0])


class Fiche(unittest.TestCase):
    def setUp(self):
        miroir.ECHECS.clear()
        self.compte = {"id": "essai_1262_" + str(time.time()).replace(".", ""), "type": "gdrive", "dossier": "/"}
        self.lp = os.path.join(miroir.dossier_miroir(self.compte), "PhilCut", *REL.split("/"))
        os.makedirs(os.path.dirname(self.lp), exist_ok=True)
        self.e = Drive()
        self.ici({"nom": "Laura", "modifie": "2026-12-19 10:00"})
        self.synchro()
        self.ici({"nom": "Laura", "description": "ici", "a": 1, "modifie": "2026-12-20 10:00"})
        self.e.poser(REL, json.dumps({"nom": "Laura", "description": "la-bas", "b": 2, "modifie": "2026-12-20 21:03"}).encode())

    def ici(self, d):
        with open(self.lp, "w", encoding="utf-8") as f:
            json.dump(d, f)
        self.t = getattr(self, "t", time.time()) + 5             # écrit plus tard (l'horloge des fichiers est grossière)
        os.utime(self.lp, (self.t, self.t))

    def synchro(self, **k):
        return miroir.synchroniser({}, self.compte, emplacement=self.e, **k)

    def plan(self):
        return miroir.planifier({}, self.compte, emplacement=self.e)

    def test_sans_fenetre_et_une_seule_fois(self):
        p = self.plan()
        self.assertEqual([x["action"] for x in p], ["fusionner"])
        self.assertFalse(synchro_plan.merite_fenetre(synchro_plan.decrire(p, {}, self.compte, self.e)))
        self.synchro(sens=set(miroir.ENVOIS))                        # même la synchronisation de chaque minute la réunit
        d = json.load(open(self.lp, encoding="utf-8"))
        self.assertEqual((d["a"], d["b"], d["description"]), (1, 2, "la-bas"))     # rien de perdu, la plus récente gagne
        self.assertEqual(json.loads(self.e.f["/PhilCut/" + REL][0]), d)
        self.assertEqual(self.plan(), [])

    def test_envoi_rate(self):
        self.e.refus = True
        self.synchro()
        self.assertEqual([x["action"] for x in self.plan()], ["envoyer"])          # plus un conflit : un simple envoi en attente
        self.e.refus = False
        miroir.ECHECS[REL] = (1, 0)
        self.synchro()
        self.assertEqual(self.plan(), [])

    def test_les_reglages_restent_demandes(self):
        self.assertFalse(miroir.sans_demander("preferences.json"))
        self.assertFalse(miroir.sans_demander("creations_partagees/personnage/p1/photo.png"))

    def test_double_dans_le_drive(self):
        g = distant.GoogleDrive.__new__(distant.GoogleDrive)
        g._ids = {"/PhilCut": "D"}
        fs = [{"id": "neuf", "name": "fiche.json", "modifiedTime": "2026-12-22"}, {"id": "vieux", "name": "fiche.json", "modifiedTime": "2026-12-20"}]
        for ordre in (fs, fs[::-1]):
            with mock.patch.object(g, "_appel", return_value={"files": ordre}):
                self.assertEqual(g.modifies("/PhilCut")["fiche.json"][1], "2026-12-22")
            self.assertEqual(g._ids["/PhilCut/fiche.json"], "neuf")


if __name__ == "__main__":
    unittest.main()
