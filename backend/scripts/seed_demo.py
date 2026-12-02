"""Jeu de données de démonstration (fictif, reproductible) : rejoue une session complète sur n'importe quel environnement.

    python -m scripts.seed_demo --password "<mot de passe des comptes de démo>"
    (ou variable DEMO_PASSWORD)

Crée les rôles, des comptes par rôle, une promotion L3 de 30 étudiants, 6 modules, des salles,
la session S1 (épreuves planifiées, notes saisies et validées, délibération validée et publiée),
le rattrapage S1 (ouvert) et la session S2 (ouverte, à saisir). Idempotent : ne fait rien si les
données existent déjà. Aucune vraie donnée d'étudiant.
"""
import argparse
import os
import random
import sys
from datetime import date, time
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.config import AppSettings
from app.models import Enseignant, Epreuve, Etudiant, Module, Note, Promotion, Salle, SessionExamen, ValidationModule
from app.roles import PERMISSIONS, ROLES
from app.services import deliberation
from app.services.calcul import Regles
from auth_kit.db import create_engine_from_url
from auth_kit.models import Role, User
from auth_kit.security import get_password_hash
from auth_kit.services.roles import seed_roles

NOMS = ["Amrani", "Bouzid", "Cherif", "Djebbar", "Hamidi", "Kaci", "Larbi", "Mansouri", "Nait", "Ouali",
        "Rahmani", "Saidi", "Taleb", "Yahiaoui", "Zerrouki"]
PRENOMS = ["Lina", "Yanis", "Sara", "Amine", "Ines", "Rayan", "Meriem", "Walid", "Nour", "Idir",
           "Kenza", "Massinissa", "Thiziri", "Anis", "Lydia"]
MODULES = [  # code, intitulé, coefficient, crédits, poids CC, semestre
    ("ALGO3", "Algorithmique avancée", "3", 6, "0.40", 1),
    ("BDD", "Bases de données", "3", 6, "0.40", 1),
    ("SE", "Systèmes d'exploitation", "2", 5, "0.40", 1),
    ("RES", "Réseaux", "2", 5, "0.40", 1),
    ("GL", "Génie logiciel", "2", 4, "0.50", 1),
    ("ANG", "Anglais scientifique", "1", 2, "0.00", 1),
    ("COMP", "Compilation", "3", 6, "0.40", 2),
    ("IA", "Intelligence artificielle", "3", 6, "0.40", 2),
    ("WEB", "Développement web", "2", 5, "0.50", 2),
]
ENSEIGNANTS = [("Benali", "Karim", "MCA"), ("Haddad", "Sonia", "MCB"), ("Ferhat", "Omar", "Pr"),
               ("Saadi", "Nadia", "MAA"), ("Meziane", "Rachid", "MCA"), ("Ait Ali", "Samia", "MAB")]


def _user(db: Session, username: str, email: str, role: str, hash_: str, nom: str | None = None) -> User:
    user = User(username=username, email=email, full_name=nom, hashed_password=hash_, is_verified=True, disabled=False,
                role_id=db.scalar(select(Role.id).where(Role.name == role)))
    db.add(user)
    db.flush()
    return user


def _note(rng: random.Random, niveau: float) -> Decimal:
    """Note sur 20 au quart de point, autour du niveau de l'étudiant."""
    brute = min(20.0, max(0.0, rng.gauss(niveau, 3.0)))
    return Decimal(str(round(brute * 4) / 4))


def seed(db: Session, password: str) -> None:
    seed_roles(db, ROLES, PERMISSIONS)
    if db.scalar(select(Promotion.id).where(Promotion.code == "L3-INFO")) is not None:
        print("Données de démonstration déjà présentes : rien à faire.")
        return
    rng = random.Random(2026)  # noqa: S311  (données fictives reproductibles, pas de la cryptographie)
    h = get_password_hash(password)

    admin = _user(db, "admin", "admin@dari.example", "admin", h, "Administrateur")
    _user(db, "scolarite", "scolarite@dari.example", "scolarite", h, "Service de scolarité")
    _user(db, "jury", "jury@dari.example", "jury", h, "Président du jury")

    promo = Promotion(code="L3-INFO", libelle="L3 Informatique", annee_universitaire="2026-2027")
    db.add(promo)
    db.flush()

    enseignants = []
    for i, (nom, prenom, grade) in enumerate(ENSEIGNANTS):
        email = f"{prenom.lower()}.{nom.lower().replace(' ', '')}@dari.example"
        user = _user(db, f"prof{i + 1}", email, "enseignant", h, f"{prenom} {nom}")
        enseignants.append(Enseignant(nom=nom, prenom=prenom, email=email, grade=grade, user_id=user.id))
    db.add_all(enseignants)
    db.flush()

    modules = [
        Module(code=code, intitule=intitule, promotion_id=promo.id, semestre=sem, coefficient=Decimal(coef),
               credits=credits, poids_cc=Decimal(poids), responsable_id=enseignants[i % len(enseignants)].id)
        for i, (code, intitule, coef, credits, poids, sem) in enumerate(MODULES)
    ]
    db.add_all(modules)

    etudiants, niveaux = [], {}
    for i in range(30):
        # décalage du prénom à chaque tour de la liste des noms : 30 combinaisons distinctes
        nom, prenom = NOMS[i % len(NOMS)], PRENOMS[(i * 7 + i // len(NOMS)) % len(PRENOMS)]
        email = f"etudiant{i + 1}@dari.example"
        # Les trois premiers ont un compte (etudiant1, etudiant2, etudiant3)
        user_id = _user(db, f"etudiant{i + 1}", email, "etudiant", h, f"{prenom} {nom}").id if i < 3 else None
        etudiant = Etudiant(matricule=f"2024{i + 1:05d}", nom=nom, prenom=prenom, email=email,
                            promotion_id=promo.id, user_id=user_id)
        etudiants.append(etudiant)
        niveaux[i] = rng.uniform(6.5, 15.5)
    db.add_all(etudiants)

    salles = [Salle(nom="Amphi A", capacite=150), Salle(nom="Amphi B", capacite=120)]
    salles += [Salle(nom=f"Salle TD {n}", capacite=40) for n in range(1, 5)]
    db.add_all(salles)
    db.flush()

    s1 = SessionExamen(libelle="S1 - session normale", type="normale", semestre=1, promotion_id=promo.id,
                       date_debut=date(2027, 1, 10), date_fin=date(2027, 1, 21), statut="ouverte")
    s2 = SessionExamen(libelle="S2 - session normale", type="normale", semestre=2, promotion_id=promo.id,
                       date_debut=date(2027, 5, 30), date_fin=date(2027, 6, 10), statut="ouverte")
    db.add_all([s1, s2])
    db.flush()

    modules_s1 = [m for m in modules if m.semestre == 1]
    for j, module in enumerate(modules_s1):
        db.add(Epreuve(session_id=s1.id, module_id=module.id, date=date(2027, 1, 10 + j * 2), heure_debut=time(9),
                       duree_minutes=90, salle_id=salles[0].id,
                       surveillants=[enseignants[j % 6], enseignants[(j + 1) % 6]]))
        for i, etudiant in enumerate(etudiants):
            absent = rng.random() < 0.02
            db.add(Note(session_id=s1.id, module_id=module.id, etudiant_id=etudiant.id,
                        note_cc=_note(rng, niveaux[i]) if module.poids_cc > 0 else None,
                        note_examen=None if absent else _note(rng, niveaux[i] - 0.5), absent=absent,
                        saisie_par_id=admin.id))
        db.add(ValidationModule(session_id=s1.id, module_id=module.id, valide_par_id=admin.id))
    db.commit()

    delib = deliberation.calculer(db, s1, admin.id, Regles())
    deliberation.valider(db, delib, admin.id)
    s1.statut = "publiee"
    db.add(SessionExamen(libelle="S1 - rattrapage", type="rattrapage", semestre=1, promotion_id=promo.id,
                         session_normale_id=s1.id, date_debut=date(2027, 2, 7), date_fin=date(2027, 2, 12),
                         statut="ouverte"))
    db.commit()

    decisions = [r.decision for r in delib.resultats]
    print(f"Démo créée : {len(etudiants)} étudiants, {len(modules)} modules, S1 publiée "
          f"({decisions.count('admis')} admis, {decisions.count('rattrapage')} en rattrapage).")
    print("Comptes : admin, scolarite, jury, prof1..prof6, etudiant1..etudiant3 (même mot de passe).")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--password", default=os.environ.get("DEMO_PASSWORD"), help="mot de passe des comptes de démo")
    args = parser.parse_args(argv)
    if not args.password or len(args.password) < 8:
        parser.error("mot de passe de démo requis (--password ou DEMO_PASSWORD, 8 caractères minimum)")
    settings = AppSettings()
    engine = create_engine_from_url(settings.DATABASE_URL, sslmode=settings.DATABASE_SSLMODE)
    with sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)() as db:
        seed(db, args.password)
    return 0


if __name__ == "__main__":
    sys.exit(main())
