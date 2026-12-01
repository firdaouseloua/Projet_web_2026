## Membres du projet :
- Firdaous ELOUADI
- Klervi INIZAN
- Franck PAN
- Eloïse DUBOIS-DELALOGE


## Url du projet : 
https://github.com/firdaouseloua/Projet_web_2026


## Commandes à éxécuter :
git clone https://github.com/firdaouseloua/Projet_web_2026 \
virtualenv .venv      (si besoin) \
source .venv/bin/activate \
sudo apt update \
sudo apt install -y libcairo2-dev python3-dev (si problème avec pip install) \
pip install -r requirements.txt \
python manage.py check \
python manage.py makemigrations --check --dry-run \
python manage.py migrate \
python manage.py init_public_collections \
python manage.py generate_test_data \
python manage.py runserver



## Issues 

Répartition et suivi des tâches dans issues :
  - Label custom : Global Project, Priorité MAX, SOFT, MINIMAL
  - Assignation de toutes les tâches aux personnes concernés
  - Ajout de commentaire et choix d'implémentation si nécessaire

-> Global Projet = Issues global comportant tous les objectifs selon la priorité
    Filtrer par le label "Global Project" pour voir le suivi du projet !

# Objectif principaux (priorité 1) : 
- Inscription, connexion et déconnexion
- Base de données des plasmides, collections et templates
- Importation des collections publiques pYTK/pYS et d'un template
- Génération de 1 000 collections et 300 templates pour tester la montée en charge
- Consultation et téléchargement des templates et collections publiques
- Simulation d'une campagne avec InSillyClo
- Recherche multicritère des plasmides avec combinaison ET
- Affichage détaillé et séquence brute d'un plasmide
- Export des données et plasmides produits
- Sécurité, interface graphique, documentation et tests

# Objectifs secondaire (priorité 2) : 

- Sauvegarde des collections privées pour les réutiliser.
- Sauvegarde des fichiers de correspondance nom-identifiant.
- Sélection d'une collection enregistrée lors d'une simulation.
- Paramètres supplémentaires de simulation (enzymes, concentrations, amorces) si l'intégration de base fonctionne.

# Objectif facultatifs (priorité 3) :

- Gestion des équipes, cheffes d'équipe et partage avancé.
- Workflow de publication et de validation des plasmides.
- Création et modification des templates directement dans le navigateur.
- Éditeur génomique interactif avec annotations cliquables.
- Recherche par similarité de séquences.
- Intégration de banques biologiques externes.
- Gestion des permissions administrateur au-delà des mécanismes Django nécessaires.

## Plasmides, collections et base de données [Franck]

Module Django : `plasmids` | modèles biologiques et stockage.

- Concevoir les modèles `Plasmid`, `Collection` et leurs relations.
- Importer les fichiers GenBank de pYTK et pYS.
- Créer la commande d'initialisation des collections publiques.
- Afficher les collections et les plasmides.
- Gérer le téléchargement des collections et leur éventuelle sauvegarde privée.
- Tester les doublons et la montée en charge.

## Simulation des campagnes [Firdaous]

Module Django : `campaigns` | intégration scientifique avec InSillyClo.

- Étudier les commandes et exemples fournis dans `data_web.zip`.
- Développer le formulaire de simulation.
- Permettre l'envoi d'un template rempli, d'une archive GenBank et d'un fichier de correspondance.
- Appeler InSillyClo depuis Python, sans réimplémenter ses calculs.
- Récupérer les résultats et les erreurs.
- Permettre de télécharger les plasmides générés.
- Ajouter éventuellement les paramètres de gel et de dilution.

## Recherche et visualisation biologique [Eloïse]

Module Django : `search` | exploration des plasmides.

- Développer un formulaire avec plusieurs critères.
- Rechercher par nom, motif de séquence, type et sites de restriction.
- Combiner les filtres avec un ET logique.
- Ajouter une page de résultats avec pagination.
- Créer la vue détaillée d'un plasmide.
- Afficher sa séquence brute et ses informations.
- Tester les recherches avec beaucoup de collections.

## Utilisatrices, interface et intégration [Klervi]

Module Django : `accounts` | authentification et expérience utilisateur.

- Implémenter inscription, connexion, déconnexion.
- Configurer l'identification par email.
- Contrôler l'accès aux pages privées.
- Concevoir le thème graphique et la navigation.
- Créer les pages d'accueil et de tableau de bord.
- Préparer les templates HTML communs.
- Vérifier l'intégration de toutes les parties et documenter le lancement.
