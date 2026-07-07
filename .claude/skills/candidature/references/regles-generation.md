# Règles de génération — détail

Référence chargée depuis `SKILL.md` à l'étape 2. Ces règles reflètent celles validées sur la page Hub Notion.

## Compétences IA obligatoires (sur chaque CV)

À inclure **systématiquement**, quelle que soit l'annonce :

1. **Claude Code**
2. **API Claude / Anthropic SDK**
3. **Workflows multi-agents / Agentic AI**
4. **Ollama / LLM local**

Optionnelles selon l'annonce : **LiteLLM**, **Prompt engineering**.

S'ajoutent à ces compétences celles **explicitement demandées dans l'annonce** qui correspondent au profil réel (ne pas inventer de compétences non maîtrisées).

## Format des compétences sur le CV

- Noms de compétences **uniquement**, en puces.
- **Pas** de niveau (expert/débutant), **pas** de durée d'expérience.
- Regroupées par catégorie côté template.

→ Géré par `cv_template.py`. Côté Notion, il suffit de **lier les bonnes pages Compétences** ; ne pas s'occuper du rendu.

## Lettre de motivation

- **≤ 3 paragraphes.**
- **Ton direct**, pas de formules ampoulées.
- **Mots-clés ATS** intégrés naturellement (technos + intitulé du poste).
- **Personnalisation entreprise obligatoire** : mentionner un élément concret de l'annonce ou de l'entreprise (produit, mission, contexte technique, valeur). Une lettre générique = à refaire.
- **Langue = langue de l'annonce** (FR ou EN). Une annonce en anglais → lettre en anglais.
- Pas de mention de prétentions salariales sauf si l'annonce les exige.

Structure type :
1. **Accroche + adéquation** : qui je suis, pourquoi ce poste / cette boîte précisément.
2. **Preuve** : 2-3 réalisations chiffrées alignées sur les missions de l'annonce (stack data + IA/LLM).
3. **Clôture** : disponibilité / mobilité (Suisse romande, Lille), call to action sobre.

## Localisation CV

- **Suisse romande** → ville de l'annonce : `Genève` ou `Lausanne`.
- **France** → ville de l'annonce (souvent `Lille`).
- **Remote / non précisé** → ville de l'employeur ; à défaut, laisser la valeur par défaut du profil.

## Langue CV

- = **langue de l'annonce**.
- Le script `cv_from_notion.py` génère de toute façon **les deux versions** (FR + EN) en bouclant sur la propriété `Langue` des Expériences/Formations ; `Langue CV` indique la version principale / pilote la langue de la lettre.

## Priorité (évaluation d'adéquation)

Profil de référence : Data Engineer (3+ ans), spécialisé **infra data + IA/LLM** — Python (pandas, DuckDB), Kubernetes/K3s, Terraform, agentic AI, Claude Code/API, LLM local. Marché ciblé : **Suisse romande** (Genève/Lausanne, ~105–115k CHF) et **Lille**.

- **Haute** : DevOps/Data + IA/LLM infra, ou poste data engineering avec composante IA forte. (ex. Infomaniak = top match.)
- **Moyenne** : data engineering classique sans dimension IA, ou stack partiellement alignée.
- **Basse** : éloigné du cœur de profil, CDD court, ou hors zone — **on crée quand même** la candidature pour la traçabilité.