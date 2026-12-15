# E2.4 — Addendum et frontières de capacités

## Grammaire E2.2
`program ::= instruction{1,7}` (notation EBNF); instruction ::= READ | WRITE_EFFECT | WRITE_ID | BEGIN | COMMIT | ACK | J(target). Chaque opcode apparaît au plus une fois. J à l'indice p (base zéro) cible un indice de p+2 à n inclus. J saute si la dernière lecture est vraie, sinon avance; sans lecture préalable, exécution invalide. BEGIN ouvre un buffer; COMMIT applique ensemble les écritures; READ lit l'identité durable. WRITE_EFFECT incrémente le compteur, WRITE_ID pose un booléen. ACK pose un booléen durable. Les écritures hors transaction sont durables immédiatement. Ce vocabulaire est spécialisé au consommateur; il ne représente pas Outbox ou CDC.

Un crash est possible avant chaque instruction exécutable, efface le buffer et la lecture, redémarre à zéro sauf si ACK est durable (fin). Le compteur de crashes est borné à 1, ou 2 pour le test supplémentaire. Terminal signifie pc=n; une transaction encore ouverte invalide le programme. P1: compteur <=1; P2: ACK implique compteur>=1; P3/P4: terminal implique effet/ACK. Ce ne sont pas des preuves de vivacité. Le BFS couvre tous les états accessibles selon ces transitions, pas des pannes arbitraires réelles.

Pruning: absence de WRITE_EFFECT ou ACK implique impossibilité d'obtenir respectivement effet ou ACK depuis l'état initial; aucune autre primitive ne crée ces faits sans les écritures correspondantes. Les candidats structurellement invalides sont comptés séparément, même s'ils violent aussi des propriétés.

## E2.4
64 configurations = 2 nombres de consommateurs × 2^5 paramètres booléens. Les capacités sont atomic, unique (avec rollback et reprise), idempotent; own et lost_ack sont des hypothèses d'environnement. Les ensembles minimaux sont calculés par inclusion, sans présumer la monotonie. unique est sans effet si atomic=false dans ce moteur. Les classes sont des signatures de verdicts sur les 64 configurations, pas une équivalence de traces ni une preuve de commutation. Les 11 programmes sont des variantes de consommateur idempotent avec identité durable, pas des Outbox.

## Limites
Le moteur E2.3 ne vérifie pas les cycles non terminaux; une reprise sur conflit peut boucler. ACK partagé, perte d'ACK et crash partagent un budget, une opération logique seulement. L'idempotence est supposée atomique. Les frontières sont donc relatives aux verdicts de ce moteur, pas des garanties de vivacité. La fusion des écritures, la nouvelle synthèse exhaustive par configuration, l'intégration AEP/Keel et les tests SQL restent à faire. Le script réexécute également la synthèse simplifiée E2.3. Aucune dépendance externe Python.

Reproduction: python analyze.py. Résultats: e24_results.json (matrice des violations, programmes, 64 configurations, classes et frontières).
