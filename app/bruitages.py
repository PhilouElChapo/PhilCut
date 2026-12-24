"""Bruitages (0.4.1) : petits sons fabriqués sur ce poste par le moteur vidéo (aucun téléchargement, libres de droits).

Chaque son est synthétisé une fois (bruit filtré, sinusoïdes, enveloppes) et gardé dans le dossier de PhilCut. On le pose
au curseur sur une piste de son libre ; il devient un plan comme un autre (volume, déplacer, supprimer).
"""
import os

from .langue import _

# id : (nom, description, source lavfi, durée en secondes, filtres)
SONS = {
    "whoosh": (_("Whoosh"), _("Souffle rapide : transition, filé, objet qui passe."),
               "anoisesrc=d={d}:c=pink:a=0.7", 0.8, "highpass=f=250,lowpass=f=5000,afade=t=in:d=0.4:curve=exp,afade=t=out:st=0.42:d=0.38,volume=1.4"),
    "impact": (_("Impact"), _("Coup sourd : choc, atterrissage, titre qui tombe."),
               "aevalsrc='0.9*sin(2*PI*(45+140*exp(-9*t))*t)*exp(-4.5*t)+0.25*(random(0)*2-1)*exp(-30*t)':d={d}", 1.0, "lowpass=f=2500"),
    "declic": (_("Déclic photo"), _("Obturateur d'appareil photo : image figée, polaroïd."),
               "aevalsrc='(random(0)*2-1)*0.8*(lt(t,0.018)+between(t,0.085,0.115)*exp(-(t-0.085)*40))':d={d}", 0.25, "highpass=f=900"),
    "bip": (_("Bip"), _("Bip court : compte à rebours, alerte, interface."), "sine=f=1000:d={d}", 0.15, "afade=t=out:st=0.11:d=0.04,volume=0.6"),
    "ding": (_("Ding"), _("Clochette claire : bonne nouvelle, apparition."),
             "aevalsrc='0.5*(sin(2*PI*1320*t)+0.45*sin(2*PI*2640*t)+0.2*sin(2*PI*3960*t))*exp(-3*t)':d={d}", 1.6, ""),
    "pop": (_("Pop"), _("Petite bulle : autocollant, Goodie ou texte qui apparaît."),
            "aevalsrc='0.9*sin(2*PI*(260+600*exp(-30*t))*t)*exp(-22*t)':d={d}", 0.25, ""),
    "radio": (_("Radio (pschitt)"), _("Souffle de radio à l'alternat : début ou fin d'un message radio."),
              "anoisesrc=d={d}:c=white:a=0.5", 0.3, "highpass=f=400,lowpass=f=3000,afade=t=out:st=0.2:d=0.1"),
    "moteur": (_("Moteur (ronron)"), _("Ronronnement grave d'un moteur à pistons, à mettre en boucle sous une scène."),
               "aevalsrc='0.35*sin(2*PI*42*t)*(0.7+0.3*sin(2*PI*21*t))+0.15*sin(2*PI*84*t)+0.05*(random(0)*2-1)':d={d}", 4.0,
               "lowpass=f=600,afade=t=in:d=0.3,afade=t=out:st=3.6:d=0.4"),
    # 0.9.15 : la famille s'agrandit (toujours fabriqués ici, libres de droits)
    "whoosh_inverse": (_("Whoosh inversé"), _("Souffle qui monte puis s'arrête net : avant une coupe, une révélation."),
                       "anoisesrc=d={d}:c=pink:a=0.7", 0.9, "highpass=f=300,lowpass=f=6000,afade=t=in:d=0.85:curve=exp,afade=t=out:st=0.85:d=0.05"),
    "montee": (_("Montée (riser)"), _("Tension qui monte pendant 2 secondes : avant le moment fort."),
               "aevalsrc='0.35*sin(2*PI*(200*t+300*t*t)*1)+0.2*(random(0)*2-1)*t/2':d={d}", 2.0, "highpass=f=150,afade=t=in:d=1.8:curve=exp,afade=t=out:st=1.95:d=0.05"),
    "descente": (_("Descente"), _("Son qui tombe : déception, chute, retour au calme."),
                 "aevalsrc='0.5*sin(2*PI*(900*t-350*t*t))*exp(-0.8*t)':d={d}", 1.2, "afade=t=out:st=0.9:d=0.3"),
    "boom": (_("Boum grave"), _("Basse profonde : titre qui claque, moment de cinéma."),
             "aevalsrc='0.95*sin(2*PI*(38+60*exp(-6*t))*t)*exp(-2.2*t)':d={d}", 2.0, "lowpass=f=300"),
    "tic_tac": (_("Tic-tac"), _("Horloge : attente, compte à rebours, suspense."),
                "aevalsrc='(random(0)*2-1)*0.7*(lt(mod(t,1),0.012)+0.6*between(mod(t,1),0.5,0.51))':d={d}", 4.0, "highpass=f=1500,lowpass=f=6000"),
    "buzzer": (_("Buzzer (erreur)"), _("Mauvaise réponse, raté, interdit."),
               "aevalsrc='0.35*(sgn(sin(2*PI*140*t))+0.5*sgn(sin(2*PI*147*t)))':d={d}", 0.6, "lowpass=f=2500,afade=t=out:st=0.5:d=0.1"),
    "validation": (_("Validation"), _("Deux notes qui montent : réussi, étape validée ✓."),
                   "aevalsrc='0.5*sin(2*PI*(if(lt(t,0.12),880,1320))*t)*exp(-6*mod(t,0.12))':d={d}", 0.5, "afade=t=out:st=0.4:d=0.1"),
    "notification": (_("Notification"), _("Petit son de téléphone : message, alerte douce."),
                     "aevalsrc='0.45*sin(2*PI*1568*t)*exp(-12*t)+0.35*between(t,0.13,1)*sin(2*PI*2093*(t-0.13))*exp(-12*(t-0.13))':d={d}", 0.6, ""),
    "laser": (_("Laser"), _("Tir de science-fiction, jeu vidéo."),
              "aevalsrc='0.4*sin(2*PI*(2500*t-9000*t*t))*exp(-9*t)':d={d}", 0.3, ""),
    "tambour": (_("Roulement de tambour"), _("Avant une annonce, un résultat, un « tadaa »."),
                "aevalsrc='(random(0)*2-1)*(0.3+0.4*t/2)*(0.6+0.4*sin(2*PI*28*t))':d={d}", 2.2, "highpass=f=180,lowpass=f=4500,afade=t=out:st=2.05:d=0.15"),
    "cymbale": (_("Cymbale"), _("Coup de cymbale : fin du roulement, grande annonce."),
                "anoisesrc=d={d}:c=white:a=0.8", 2.0, "highpass=f=3000,afade=t=out:st=0.05:d=1.95:curve=exp"),
    "gong": (_("Gong"), _("Grand gong : ouverture, moment solennel."),
             "aevalsrc='0.5*(sin(2*PI*110*t)+0.6*sin(2*PI*167*t)+0.4*sin(2*PI*231*t)+0.2*sin(2*PI*347*t))*exp(-0.9*t)':d={d}", 4.0, "lowpass=f=3000"),
    "sonnette": (_("Sonnette (ding-dong)"), _("Quelqu'un arrive, nouveau chapitre."),
                 "aevalsrc='0.5*(lt(t,0.6)*sin(2*PI*659*t)*exp(-3*t)+gte(t,0.6)*sin(2*PI*523*t)*exp(-2.5*(t-0.6)))':d={d}", 1.8, ""),
    "coeur": (_("Battement de cœur"), _("Stress, suspense, émotion."),
              "aevalsrc='0.9*sin(2*PI*55*t)*(exp(-25*mod(t,0.9))+0.7*exp(-25*abs(mod(t,0.9)-0.22))*gte(mod(t,0.9),0.22))':d={d}", 3.6, "lowpass=f=200"),
    "boing": (_("Boing (ressort)"), _("Rebond de dessin animé : chute comique, saut."),
              "aevalsrc='0.6*sin(2*PI*(180+120*sin(2*PI*14*t))*t)*exp(-3*t)':d={d}", 1.0, ""),
    "machine": (_("Machine à écrire"), _("Frappe de touches : texte qui s'écrit à l'image."),
                "aevalsrc='(random(0)*2-1)*0.8*lt(mod(t,0.13),0.01)':d={d}", 2.0, "highpass=f=1200,lowpass=f=7000"),
    "sifflet": (_("Sifflet"), _("Coup de sifflet : départ, fin, faute."),
                "aevalsrc='0.4*sin(2*PI*(2800+60*sin(2*PI*35*t))*t)':d={d}", 0.7, "afade=t=in:d=0.03,afade=t=out:st=0.6:d=0.1"),
    "vent": (_("Vent"), _("Vent qui souffle : extérieur, altitude, montagne (fond sonore)."),
             "anoisesrc=d={d}:c=brown:a=0.6", 6.0, "lowpass=f=700,tremolo=f=0.3:d=0.5,afade=t=in:d=1,afade=t=out:st=5:d=1"),
    "pluie": (_("Pluie"), _("Pluie régulière (fond sonore)."),
              "anoisesrc=d={d}:c=pink:a=0.5", 6.0, "highpass=f=800,lowpass=f=9000,afade=t=in:d=1,afade=t=out:st=5:d=1"),
    "glitch": (_("Glitch numérique"), _("Bug d'écran, transition « numérique »."),
               "aevalsrc='0.5*sgn(sin(2*PI*(200+1800*random(0)*lt(mod(t,0.05),0.025))*t))*lt(mod(t,0.11),0.07)':d={d}", 0.6, "lowpass=f=6000"),
    "page": (_("Page qui se tourne"), _("Froissement d'une page de livre qu'on tourne : transition « page »."),
             "aevalsrc='(random(0)*2-1)*(pow(sin(PI*min(t,0.55)/0.55),2)*(0.5+0.5*abs(sin(2*PI*21*t)))+0.9*gte(t,0.5)*exp(-55*(t-0.5)))':d={d}",
             0.7, "highpass=f=900,lowpass=f=7000,volume=1.6"),
    "vent_court": (_("Coup de vent"), _("Souffle bref qui passe : transition « coup de vent »."),
                   "anoisesrc=d={d}:c=brown:a=0.8", 0.9, "highpass=f=150,lowpass=f=2200,afade=t=in:d=0.35,afade=t=out:st=0.45:d=0.45,volume=2"),
    "caisse": (_("Caisse enregistreuse"), _("Ka-tching : argent, prix, bonne affaire."),
               "aevalsrc='(random(0)*2-1)*0.7*lt(t,0.03)+0.5*between(t,0.08,1.2)*(sin(2*PI*2093*t)+0.5*sin(2*PI*2637*t))*exp(-4*(t-0.08))':d={d}", 1.2, ""),
}


def dossier():
    from .config import dossier_donnees
    d = os.path.join(dossier_donnees(), "bruitages")
    os.makedirs(d, exist_ok=True)
    return d


def chemin(ident):
    """Fichier WAV du bruitage (fabriqué la première fois)."""
    from . import moteur
    nom, _desc, src, duree, filtres = SONS[ident]
    f = os.path.join(dossier(), f"{ident}.wav")
    if not os.path.exists(f) or os.path.getsize(f) < 1000:
        tmp = f + ".part.wav"
        args = ["-f", "lavfi", "-i", src.format(d=duree)]
        if filtres:
            args += ["-af", filtres]
        moteur.lancer(args + ["-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", tmp])
        os.replace(tmp, f)
    return f


def piste_libre(projet, debut, duree):
    """Première piste de musique / sons sans plan entre debut et debut + duree ; une piste est ajoutée s'il le faut."""
    from .projet import fin_clip
    for p in projet.pistes_audio():
        if not any(c["debut"] < debut + duree and fin_clip(c) > debut for c in projet.clips_piste(p)):
            return p
    if len(projet.pistes_audio()) < 4:
        return projet.ajouter_piste("audio")
    return projet.pistes_audio()[-1]


def poser(projet, ident, debut, volume=1.0):
    """Pose le bruitage au moment `debut` ; renvoie le plan créé."""
    from . import moteur
    f = chemin(ident)
    m = next((x for x in projet.medias if x.get("chemin") == f), None)
    if m is None:
        m = projet.ajouter_media(f, moteur.sonder(f))
        m["nom"] = SONS[ident][0]
    d = float((m.get("fiche") or {}).get("duree") or SONS[ident][3])
    piste = piste_libre(projet, debut, d)
    c = projet.ajouter_clip(m["id"], piste, float(debut))
    c["volume"] = float(volume)
    c["fondu_entree"] = c["fondu_sortie"] = 0.0       # 1.1.8 : un bruitage part net (Philippe, 21/11 23h02 : fondus « stupides »)
    c["nom"] = _("Bruitage : {n}", n=SONS[ident][0])
    projet.ranger(piste)
    return c



def film_seul(anim):
    """1.4.193 : le film de l'animation avant le mélange de ses bruitages, ou "" (ancienne animation, fichier retiré)."""
    f = (anim or {}).get("film_sans_bruitages") or ""
    return f if f and os.path.isfile(f) else ""


def _tiennent(projet, sons, t0, maxi=4):
    """Chaque bruitage trouve-t-il une piste de son libre à son instant ?"""
    from .projet import fin_clip
    pistes = [[(c["debut"], fin_clip(c)) for c in projet.clips_piste(p)] for p in projet.pistes_audio()]
    pistes += [[] for _i in range(maxi - len(pistes))]
    for t, i in sons:
        a, b = t0 + t, t0 + t + float(SONS[i][3])
        libre = next((p for p in pistes if not any(x < b and y > a for x, y in p)), None)
        if libre is None:
            return False
        libre.append((a, b))
    return True


def _poser_reunis(projet, sons, t0):
    """Les bruitages de l'animation dans un seul son, chacun à son instant."""
    import time
    from . import moteur
    debut = min(t for t, _i in sons)
    args, parts = [], []
    for k, (t, i) in enumerate(sons):
        args += ["-i", chemin(i)]
        ms = int((t - debut) * 1000)
        parts.append(f"[{k}:a]aresample=48000,adelay={ms}|{ms}[s{k}]")
    f = os.path.join(dossier(), f"reunis_{int(time.time() * 1000)}.wav")
    moteur.lancer(args + ["-filter_complex", ";".join(parts) + ";" + "".join(f"[s{k}]" for k in range(len(sons)))
                          + f"amix=inputs={len(sons)}:duration=longest:normalize=0[a]", "-map", "[a]", "-c:a", "pcm_s16le", f])
    m = projet.ajouter_media(f, moteur.sonder(f))
    d = float((m.get("fiche") or {}).get("duree") or 1)
    piste = piste_libre(projet, t0 + debut, d)
    c = projet.ajouter_clip(m["id"], piste, t0 + debut)
    c["fondu_entree"] = c["fondu_sortie"] = 0.0
    c["nom"] = m["nom"] = _("Bruitages de l'animation")
    projet.ranger(piste)
    return c


def poser_de_l_animation(projet, anim, t0):
    """Chaque bruitage de l'animation à sa place, sur des pistes de son libres ; renvoie les plans créés."""
    out = []
    sons = [(float(t), i) for t, i in ((anim or {}).get("libre") or {}).get("sons") or [] if i in SONS]
    if not sons or not anim.get("bruitages", True):
        return out
    if not _tiennent(projet, sons, float(t0)):               # quatre pistes de son au plus : un seul clip plutôt que des sons décalés
        try:
            return [_poser_reunis(projet, sons, float(t0))]
        except Exception:      # noqa: BLE001
            pass
    for t, ident in sons:
        if ident in SONS:
            try:
                out.append(poser(projet, ident, float(t0) + float(t), 1.0))
            except Exception:      # noqa: BLE001 : un son raté n'empêche pas les autres
                pass
    return out


def poser_musique(projet, fichier, t0, duree, volume=0.55):
    """La musique de l'animation sur sa piste de son, à la longueur de l'animation, même niveau et même fondu que dans le mélange."""
    from . import moteur
    m = projet.ajouter_media(fichier, moteur.sonder(fichier))
    d = min(float(duree), float((m.get("fiche") or {}).get("duree") or duree))
    piste = piste_libre(projet, t0, d)
    c = projet.ajouter_clip(m["id"], piste, float(t0), 0.0, d)
    c["volume"], c["fondu_entree"], c["fondu_sortie"] = float(volume), 0.0, min(1.5, d / 3)
    c["nom"] = _("Musique : {n}", n=os.path.splitext(os.path.basename(fichier))[0])
    projet.ranger(piste)
    return c


def melanger(video, sons, sortie, volume=1.0, musique=None, volume_musique=0.55):
    """1.4.110 (Philippe, 13/12 00h54 : « le son généré entre le brouillon et le définitif a disparu ») : les bruitages de
    l'animation [(t, ident)] mêlés dans le fichier lui-même (au son d'origine s'il y en a), pour qu'un média gardé ou repris
    dans un autre projet les emporte. L'image est copiée telle quelle. Renvoie sortie, ou video s'il n'y a rien à mêler."""
    from . import moteur
    sons = [(float(t), i) for t, i in sons or [] if i in SONS and os.path.exists(chemin(i))]
    musique = musique if musique and os.path.exists(musique) else None      # 1.4.114 : une musique de fond aussi
    if not sons and not musique:
        return video
    fiche = moteur.sonder(video)
    duree = float(fiche.get("duree") or 0) or None
    args = ["-i", video]
    for _t, i in sons:
        args += ["-i", chemin(i)]
    parts, noms = [], []
    for k, (t, _i) in enumerate(sons, 1):
        ms = int(max(0.0, t) * 1000)
        parts.append(f"[{k}:a]aresample=48000,adelay={ms}|{ms},volume={volume:.2f}[s{k}]")
        noms.append(f"[s{k}]")
    if fiche.get("audio"):
        parts.append("[0:a]aresample=48000[s0]")
        noms.insert(0, "[s0]")
    if musique:
        k = len(sons) + 1
        args += ["-i", musique]
        fondu = f",afade=t=out:st={max(0.0, (duree or 10) - 1.5):.2f}:d=1.5" if duree else ""
        parts.append(f"[{k}:a]aresample=48000,volume={volume_musique:.2f}{fondu}[m]")
        noms.append("[m]")
    parts.append("".join(noms) + f"amix=inputs={len(noms)}:duration=longest:normalize=0[a]")
    args += ["-filter_complex", ";".join(parts), "-map", "0:v:0", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k"]
    if duree:
        args += ["-t", f"{duree:.3f}"]
    moteur.lancer(args + [sortie])
    return sortie


# ------------------------------------------------------------------ 1.4.58 : le bruitage qui va avec une transition
def debut_transition(projet, clip):
    """Instant (montage) où commence la transition posée sur `clip` (le plan qui arrive)."""
    from . import effets as E
    return max(0.0, float(clip["debut"]) - E.avant_coupe(clip.get("transition")))


def retirer_son_transition(projet, clip):
    """Retire le bruitage posé avec la transition de ce plan (s'il y en a un)."""
    for c in list(projet.clips):
        if c.get("son_de_transition") == clip["id"]:
            projet.clips.remove(c)
            projet.modifie = True


def poser_son_transition(projet, clip):
    """Pose (ou repose) le bruitage qui va avec la transition de `clip` ; renvoie le plan créé ou None."""
    from . import effets as E
    retirer_son_transition(projet, clip)
    tr = E.transition_active(clip)
    st = E.son_transition(tr)
    if not st:
        return None
    ident, moment = st
    d = max(0.1, float(E._p(tr, "duree") or 0.5))
    t0 = debut_transition(projet, clip)
    lg = SONS[ident][3]
    t = {"debut": t0, "milieu": t0 + d / 2 - lg / 2, "coupe": float(clip["debut"]) - 0.05}[moment]
    c = poser(projet, ident, max(0.0, t), volume=0.8)
    c["son_de_transition"] = clip["id"]
    return c
