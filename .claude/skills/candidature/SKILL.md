---
name: candidature
description: Pipeline complète de candidature depuis un lien d'annonce. À partir d'une URL d'offre d'emploi (ou du texte d'une annonce collé), analyse le poste, crée la page Candidature dans Notion avec toutes les propriétés et la lettre de motivation, sélectionne les expériences/compétences, puis génère et upload le CV (FR+EN) et la lettre en PDF via les scripts cv_from_notion.py et lettre_from_notion.py. Déclenche ce skill dès que Pierre-Louis donne un lien d'offre d'emploi, dit "fais-moi cette candidature", "ajoute cette annonce", "génère le CV et la lettre pour ce poste", ou colle le contenu d'une annonce — même sans dire explicitement "skill" ou "Notion".
---

# Skill : Candidature de bout en bout

Pipeline entièrement piloté par le CLI `candidature`. **Aucun `curl`, aucun JSON écrit à la main dans `/tmp/candidature_*.json`.** L'ancien workflow (payload REST, PATCH, résolution manuelle des relations) est mort.

## Prérequis

- `NOTION_TOKEN` exporté : `set -a && source .env && set +a`.
- Environnement **Poetry** (`poetry run …`). **Ne jamais créer de `.venv/`** ni activer un venv manuel.
- Les 8 IDs Expériences (FR+EN) et les 4 compétences IA obligatoires sont codés dans `candidature/relations.py`. Le CLI s'en occupe seul.

## Contexte Notion (pour référence)

| Base | Database ID |
|---|---|
| Candidatures | `e6324116-eac3-42a5-aa66-d022affc63bd` |
| Expériences | `c2e4f454-f7d6-4578-bf5b-8a90ed5089e9` |
| Compétences | `1bd22b2f-d790-4708-9f1d-b0f86f9c1f98` |
| Formations | `8d83cdd6-c5a9-4661-8e0a-5c5711092681` |

Propriétés Candidatures (noms exacts, gérés par le CLI) : `Entreprise` (title) · `Poste` (rich_text) · `URL de l'offre` (url) · `Statut` (select) · `Priorité` (select : Haute/Moyenne/Basse) · `Localisation CV` (rich_text) · `Langue CV` (select : FR/EN) · `Lettre de motivation` (rich_text) · `Expériences sélectionnées` (relation) · `Compétences sélectionnées` (relation) · `Date de candidature` (date) · `CV` (files, géré par les scripts) · `CV généré` / `Lettre générée` (checkbox, gérés par les scripts).

> Ne pas remplir `CV`, `CV généré`, `Lettre générée` à la main — c'est le boulot du CLI.

## Étape 1 — Récupérer l'annonce

Essayer dans l'ordre :

### Ashby (`jobs.ashbyhq.com/<org>/<uuid>`)
L'URL publique est rendue en JS — WebFetch retourne uniquement le titre. Utiliser l'API GraphQL :
```bash
curl -s -X POST "https://jobs.ashbyhq.com/api/non-user-graphql" \
  -H "Content-Type: application/json" \
  -d '{"operationName":"ApiJobPosting","variables":{"organizationHostedJobsPageName":"<org>","jobPostingId":"<uuid>"},"query":"query ApiJobPosting($organizationHostedJobsPageName: String!, $jobPostingId: String!) { jobPosting(organizationHostedJobsPageName: $organizationHostedJobsPageName, jobPostingId: $jobPostingId) { id title locationName employmentType descriptionHtml } }"}' \
  | python3 -c "import sys,json,re; d=json.load(sys.stdin); p=d['data']['jobPosting']; print('TITLE:', p['title']); print('LOCATION:', p['locationName']); print('TYPE:', p['employmentType']); print(re.sub('<[^>]+>','',p['descriptionHtml']))"
```
Où `<org>` = segment après `jobs.ashbyhq.com/` et `<uuid>` = l'UUID du poste.

### Autres sites
`WebFetch` sur l'URL directe.
- **jobup.ch** : l'URL listing (`?jobid=…`) ne charge pas les détails. Utiliser `https://www.jobup.ch/en/jobs/detail/<jobid>/`.
- Si blocage (LinkedIn, anti-bot, page vide) → demander à l'utilisateur de coller le texte.

Extraire : entreprise, intitulé, ville + pays, langue de l'annonce, missions clés, stack technique, mots-clés ATS.

## Étape 2 — Décider

Charger `references/regles-generation.md` pour le détail. En résumé :

- **Priorité** : `Haute` = data + IA/LLM, `Moyenne` = data classique, `Basse` = éloigné. **Toujours créer**, même en `Basse`.
- **Localisation CV** : ville de l'annonce (Suisse romande → `Genève` ou `Lausanne` ; France → ville, souvent `Lille` ; Remote → ville employeur).
- **Langue CV** : langue de l'annonce (`FR` ou `EN`).
- **Compétences** : nommer par nom (le CLI résout via `candidature/relations.py`). Les 4 IA obligatoires sont auto-injectées (Claude Code, API Claude, Agentic AI, Ollama).
- **Lettre** : ≤ 3 paragraphes, ton direct, mots-clés ATS, personnalisation entreprise obligatoire.
- **Message à l'employeur** : ≤ 80 mots, conversationnel, pour InMail/email. Langue = annonce.

## Étape 3 — Préparer les fichiers texte

Écrire la lettre dans `/tmp/lettre_<slug>.txt` (langue = langue de l'annonce).

Écrire l'analyse dans `/tmp/analysis_<slug>.json` :

```json
{
  "adequation": "…",
  "points_forts": ["…", "…"],
  "points_attention": ["…"],
  "keywords_ats": "…",
  "stack_context": "…",
  "message_employeur": "…"
}
```

Les champs manquants sont silencieusement ignorés côté CLI.

## Étape 4 — Créer / mettre à jour la candidature

```bash
set -a && source .env && set +a && poetry run python -m candidature create \
  --entreprise   "Nom Entreprise" \
  --poste        "Intitulé du poste" \
  --lang         EN \
  --location     Lausanne \
  --priority     Basse \
  --url          "https://…" \
  --lettre-file  /tmp/lettre_<slug>.txt \
  --analysis-file /tmp/analysis_<slug>.json \
  --skills       "Python,Docker,Kubernetes,Terraform,Architecture de systèmes,Anglais"
```

Ce que fait le CLI :

- déduplique par `(Entreprise, Poste)` — met à jour au lieu de créer si match ;
- attache les 8 expériences (le script CV filtre par langue) ;
- injecte les 4 compétences IA obligatoires ;
- résout les autres compétences par nom et signale les inconnues via `skills_unknown` (ne bloque pas) ;
- écrit les blocs d'analyse dans la page (heading + bullets) à la création ;
- lance la génération CV FR + EN + lettre et upload dans Notion (les fichiers de langue opposée sont pruned automatiquement) ;
- imprime un unique objet JSON structuré sur stdout à la fin. Les logs vont sur stderr.

Flags utiles :

- `--force-new` : créer un doublon exprès (rare — signale les IDs ignorés dans `duplicates_ignored`).
- `--no-run` : créer/mettre à jour la page sans générer les fichiers.
- `--replace-analysis` : lors d'une mise à jour, ajoute de nouveaux blocs d'analyse (par défaut on n'y touche pas pour préserver les édits manuels).

## Étape 5 — Récap

Parser le JSON stdout du CLI et présenter à l'utilisateur :

- URL Notion (`.url`).
- Priorité retenue + justification (issue de l'analyse).
- Fichiers générés (`.generation.cv_files`, `.generation.lettre_files`).
- Message à l'employeur (recopier tel quel — c'est ce qui sera collé dans LinkedIn/email).
- Compétences inconnues (`.skills_unknown`) éventuelles.
- Points d'attention (issus de l'analyse).

Ne pas changer `Statut` (reste `À postuler` jusqu'à envoi réel) sauf demande explicite.

## Utilitaires

- `poetry run python -m candidature list` — toutes les candidatures en JSON.
- `poetry run python -m candidature list --status "À postuler"` — filtre par statut.
- `poetry run python -m candidature list --dupes` — repérer les candidatures redondantes `(Entreprise, Poste)`.
- `poetry run python -m candidature clean <page_id>` — nettoyer les fichiers `Lettre_*_<lang>.docx` incohérents avec `Langue CV`. Ajouter `--purge-cv-mismatch` pour aussi élaguer les CV de la mauvaise langue. `--dry-run` pour prévisualiser.
- `poetry run python -m candidature delete <page_id>` — archiver la page (Notion API n'a pas de suppression définitive).
- `poetry run python -m candidature migrate-lettre` — one-shot pour l'ancien champ `Lettre EN`. Déjà exécuté ; à laisser pour l'histoire.

## Erreurs courantes

- **`NOTION_TOKEN` absent** → `set -a && source .env && set +a`.
- **Poste dupliqué** → la sortie JSON contient `"action": "updated"` avec le `page_id` existant. Comportement normal. Pour forcer un doublon : `--force-new`.
- **Compétence inconnue** → apparaît dans `skills_unknown` (ne bloque pas). Vérifier l'orthographe, sinon ajouter l'ID dans `candidature/relations.py`.
- **`ModuleNotFoundError`** → tu as lancé `python -m candidature` sans `poetry run`.
- **`WebFetch` bloqué** → demander le texte collé.
- **jobup.ch listing vide** → utiliser l'URL directe `/en/jobs/detail/<jobid>/`.
- **`object_not_found` / 404 sur `pages`** → `NOTION_DB_CANDIDATURES` dans `.env` est le **view ID** (`?v=…`) au lieu du **database ID** (`/p/…`). Dans une URL Notion `https://app.notion.com/p/<DB_ID>?v=<VIEW_ID>`, seul `<DB_ID>` va dans `.env`.
- **`object_not_found` 404** → vérifier que `NOTION_TOKEN` est celui de l'intégration liée aux bases.
- **CV qui déborde 2 pages** → raccourcir les bullets côté Notion (propriété `Missions et réalisations`), pas le template.
- **`name.length should be ≤ 100`** → nom de fichier trop long. Raccourcir la valeur `Poste` dans Notion.
