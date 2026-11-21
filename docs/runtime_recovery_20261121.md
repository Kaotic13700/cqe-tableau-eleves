# Reprise du contrôle et réduction des allocations mémoire — 21 novembre 2026

## Incident confirmé

Le mail « Hosted data freshness: All jobs have failed » concerne GitHub Actions.
Le job 136847266424, run 44904564691, échouait avant de visiter Streamlit :
Playwright 1.55.0 ne sait pas installer Chromium sur Ubuntu 26.04, nouvel OS
fourni par ubuntu-latest. Cela ne démontre pas une panne du moteur prédictif.

Correction publiée dans a42bb7e : runner ubuntu-24.04 et déclenchement d'un
contrôle sur les changements des fichiers de l'application. Le contrôle n'est
pas désactivé, et les erreurs réelles de fraîcheur continuent de faire échouer
le job.

Preuve du rétablissement : run 44931963490, job 136930332432, réussi le
21 novembre à 17:48 UTC. L'interface publique a été chargée et son dernier
relevé observé avait 2,7 minutes. Le script refuse les bannières de sources
partielles. Aucun redémarrage manuel n'a été nécessaire pour ce constat.

## Mémoire : changements sans modification des règles de scénario

- NormalizedStore utilise une connexion SQLite qui commit/rollback puis ferme
  immédiatement la connexion en sortie de contexte. Le contexte standard de
  sqlite3 ne ferme pas la connexion : les pages natives restaient dépendantes
  du ramasse-miettes. Le lecteur macro en lecture seule est également fermé
  explicitement.
- Le moteur construit les entrées d'une famille à la fois et enlève les colonnes
  entièrement vides propres aux autres familles.
- Le calcul des liquidations traite toujours tous les événements et tous les
  changements de connexion, mais ne matérialise que les préfixes effectivement
  lus par les jointures causales des snapshots de marché. L'API complète reste
  inchangée lorsqu'aucune liste de cibles n'est fournie. Il n'y a ni diminution
  des montants, ni utilisation d'événements futurs, ni fausse connexion calme.

L'archive ne remplace que storage/normalized.py, features/engine.py et
features/flows.py. Tous les autres membres sont vérifiés octet pour octet,
notamment modèles, historique, paramètres, graphiques et fonctions des scénarios.
Les quatre valeurs par défaut stablecoin présentes dans la copie locale mais
absentes de l'ancien moteur hébergé ne sont pas introduites par cette livraison.

## Validation et limites

Suite complète : 262 tests réussis. Contrôles ciblés finaux, dont l'égalité
exacte du paquet livré : 5 tests réussis supplémentaires lors de la vérification.
Les tests couvrent
commit/rollback et fermeture réelle, égalité des montants et des états des
liquidations à chaque instant consulté, exclusion des événements futurs,
égalité des résultats avec le moteur précédemment publié. Sur le cas de test,
4 préfixes utiles remplacent 480 sorties d'événement ; il s'agit d'une mesure
du test, pas d'un pourcentage de RAM de production.

La quantité de mémoire physique du plan Streamlit gratuit n'a pas été augmentée.
Les historiques supprimés selon la politique de rétention d'octobre ne sont pas
recréés. Pas d'entraînement, de promotion de modèle, de changement de seuil ni
de publication de probabilités nouvelles.

La copie locale présente un journal arrêté au 22 octobre et aucune tâche CQE
dans le Planificateur lors du diagnostic. Elle n'est pas la source du cache
hébergé dont la fraîcheur a été vérifiée ci-dessus. Aucune tâche de recherche
historique lourde n'a été réactivée sur le PC.
