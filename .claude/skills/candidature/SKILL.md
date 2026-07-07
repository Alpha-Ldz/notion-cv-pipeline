---
name: candidature
description: Pipeline complète de candidature depuis un lien d'annonce. À partir d'une URL d'offre d'emploi (ou du texte d'une annonce collé), analyse le poste, crée la page Candidature dans Notion avec toutes les propriétés et la lettre de motivation, sélectionne les expériences/compétences, puis génère et upload le CV (FR+EN) et la lettre en PDF via les scripts cv_from_notion.py et lettre_from_notion.py. Déclenche ce skill dès que Pierre-Louis donne un lien d'offre d'emploi, dit "fais-moi cette candidature", "ajoute cette annonce", "génère le CV et la lettre pour ce poste", ou colle le contenu d'une annonce — même sans dire explicitement "skill" ou "Notion".
---

# Skill : Candidature de bout en bout

À partir d'un **lien d'annonce** (ou du texte collé), ce skill exécute toute la chaîne :

1. Récupère et analyse l'annonce
2. Crée la page dans la base **📋 Suivi des Candidatures** (Notion) via l'API REST
3. Sélectionne expériences + compétences, rédige la lettre de motivation
4. Lance `generate_all.py <page_id>` → CV FR + EN + lettre générés et uploadés en une commande
5. Fait un récap (lien Notion + fichiers + points d'attention)

## Pré-requis (vérifier au démarrage)

- **`NOTION_TOKEN`** doit être exporté dans l'environnement. L'API Notion est appelée **directement via curl** (REST) — aucun connecteur MCP Notion n'est nécessaire.
- Les scripts `cv_from_notion.py` et `lettre_from_notion.py` sont dans le répertoire courant (`.`).
- **Environnement Python** : les scripts dépendent de `requests`, `notion-client`, `python-docx`, `reportlab` — installés uniquement dans le venv local `.venv/`. **Toujours préfixer les commandes Python par `source .venv/bin/activate &&`** sinon `ModuleNotFoundError: No module named 'requests'`.

## IDs Notion

### Databases (à utiliser dans les appels curl)

| Base | Database ID |
|---|---|
| Candidatures | `e6324116-eac3-42a5-aa66-d022affc63bd` |
| Expériences | `c2e4f454-f7d6-4578-bf5b-8a90ed5089e9` |
| Compétences | `1bd22b2f-d790-4708-9f1d-b0f86f9c1f98` |
| Formations | `8d83cdd6-c5a9-4661-8e0a-5c5711092681` |

> **Attention** : ces IDs sont les *Database IDs* de l'API REST, pas les *Data Source IDs*. Ne pas les confondre.

### Propriétés de Candidatures (noms exacts)

- `Entreprise` (titre) · `Poste` (rich_text) · `URL de l'offre` (url)
- `Statut` (select : `À postuler`, `Candidature envoyée`, `Relance`, `Entretien prévu`, `Refusé`, `Accepté`)
- `Priorité` (select : `Haute`, `Moyenne`, `Basse`)
- `Localisation CV` (rich_text) · `Langue CV` (select : `FR`, `EN`)
- `Lettre de motivation` (rich_text) · `Lettre générée` (checkbox) · `CV généré` (checkbox) · `CV` (files)
- `Expériences sélectionnées` (relation → Expériences) · `Compétences sélectionnées` (relation → Compétences)
- `Notes` (rich_text) · `Contact RH` (rich_text) · `Date de candidature` (date)

> Les cases `CV généré` / `Lettre générée` et la propriété `CV` sont gérées **par les scripts** — ne pas les remplir à la main.

---

## Étape 1 — Récupérer l'annonce

`WebFetch` sur l'URL. **Cas jobup.ch** : l'URL listing (`?jobid=xxx`) ne charge pas les détails ; utiliser l'URL directe :
```
https://www.jobup.ch/en/jobs/detail/<jobid>/
```

Si le site bloque (LinkedIn, anti-bot, page vide), demander à l'utilisateur de **coller le texte** de l'annonce.

Extraire : entreprise, intitulé, ville + pays, **langue de l'annonce**, missions clés, stack technique, mots-clés ATS.

## Étape 2 — Décider (appliquer les règles)

Lire `references/regles-generation.md` pour le détail. En résumé :

- **Priorité** : évaluer l'adéquation avec le profil de Pierre-Louis (Data Engineer, 3+ ans, AI/LLM infra, K8s, Python/pandas/DuckDB, agentic AI). `Haute` = fort match (infra data + IA/LLM), `Moyenne` = match partiel, `Basse` = éloigné mais à tracer. **Toujours créer la candidature**, même en `Basse`.
- **Localisation CV** : ville de l'annonce. Suisse romande → `Genève` ou `Lausanne`. France → ville (souvent `Lille`). Remote → ville de l'employeur.
- **Langue CV** : = **langue de l'annonce** (`FR` ou `EN`).
- **Lettre de motivation** : ≤ 3 paragraphes, ton direct, mots-clés ATS intégrés, **personnalisation entreprise obligatoire**, langue = langue de l'annonce.
- **Message à l'employeur** : court (≤ 80 mots), conversationnel, à coller dans un InMail LinkedIn ou un email d'intro. Adressé nommément au recruteur quand son prénom est connu (`Hi Louisa,` / `Bonjour Sophie,`), à défaut générique (`Bonjour,`). Doit contenir : (1) hook spécifique sur l'annonce ou l'entreprise, (2) phrase de positionnement (stack + zone géographique), (3) call to action sobre. Langue = langue de l'annonce. Distinct de la lettre de motivation : ton plus direct, plus court.
- **Compétences** : **toujours** les 4 IA obligatoires (voir cache) + compétences de l'annonce qui correspondent au profil.

## Étape 3 — Anti-doublon

Chercher dans la base Candidatures par nom d'entreprise :

```bash
curl -s -X POST "https://api.notion.com/v1/databases/e6324116-eac3-42a5-aa66-d022affc63bd/query" \
  -H "Authorization: Bearer $NOTION_TOKEN" \
  -H "Notion-Version: 2022-06-28" \
  -H "Content-Type: application/json" \
  -d '{"filter":{"property":"Entreprise","title":{"contains":"<NOM_ENTREPRISE>"}}}'
```

Si un résultat est trouvé avec le même poste, signaler et demander si on met à jour l'existant ou on en crée un nouveau.

## Étape 4 — Résoudre les relations

**Utiliser `references/relations-cache.md` directement** — les IDs sont stables. Pas besoin de refetch à chaque fois.

- **Expériences** : copier-coller le JSON array complet depuis la cache (toutes les 8 pages FR + EN).
- **Compétences** : prendre les 4 IA obligatoires + les IDs correspondant aux compétences identifiées à l'étape 2.

Si une compétence de l'annonce n'est **pas dans la cache**, la signaler dans le récap (ne pas créer de compétence sans confirmation). Ne pas faire de curl pour retrouver un ID déjà en cache.

## Étape 5 — Créer la page Candidature

Écrire le payload JSON dans `/tmp/candidature_<slug>.json` puis envoyer :

```bash
curl -s -X POST "https://api.notion.com/v1/pages" \
  -H "Authorization: Bearer $NOTION_TOKEN" \
  -H "Notion-Version: 2022-06-28" \
  -H "Content-Type: application/json" \
  -d @/tmp/candidature_<slug>.json
```

**Structure du payload** :

```json
{
  "parent": {"database_id": "e6324116-eac3-42a5-aa66-d022affc63bd"},
  "properties": {
    "Entreprise": {"title": [{"text": {"content": "<NOM>"}}]},
    "Poste": {"rich_text": [{"text": {"content": "<INTITULÉ>"}}]},
    "URL de l'offre": {"url": "<URL_ANNONCE>"},
    "Statut": {"select": {"name": "À postuler"}},
    "Priorité": {"select": {"name": "<Haute|Moyenne|Basse>"}},
    "Localisation CV": {"rich_text": [{"text": {"content": "<VILLE>"}}]},
    "Langue CV": {"select": {"name": "<FR|EN>"}},
    "Lettre de motivation": {"rich_text": [{"text": {"content": "<TEXTE_LETTRE>"}}]},
    "Expériences sélectionnées": {"relation": [/* array depuis la cache */]},
    "Compétences sélectionnées": {"relation": [/* array construit */]},
    "Date de candidature": {"date": {"start": "<AAAA-MM-JJ>"}}
  },
  "children": [
    {"object":"block","type":"heading_2","heading_2":{"rich_text":[{"type":"text","text":{"content":"🎯 Analyse du poste"}}]}},
    {"object":"block","type":"bulleted_list_item","bulleted_list_item":{"rich_text":[{"type":"text","text":{"content":"Adéquation : <Haute/Moyenne/Basse> — <pourquoi>"}}]}},
    {"object":"block","type":"bulleted_list_item","bulleted_list_item":{"rich_text":[{"type":"text","text":{"content":"Points forts : <…>"}}]}},
    {"object":"block","type":"bulleted_list_item","bulleted_list_item":{"rich_text":[{"type":"text","text":{"content":"Points d'attention : <…>"}}]}},
    {"object":"block","type":"heading_2","heading_2":{"rich_text":[{"type":"text","text":{"content":"🔑 Mots-clés ATS"}}]}},
    {"object":"block","type":"paragraph","paragraph":{"rich_text":[{"type":"text","text":{"content":"<liste>"}}]}},
    {"object":"block","type":"heading_2","heading_2":{"rich_text":[{"type":"text","text":{"content":"🧭 Stack / contexte"}}]}},
    {"object":"block","type":"paragraph","paragraph":{"rich_text":[{"type":"text","text":{"content":"<technos et contexte>"}}]}},
    {"object":"block","type":"heading_2","heading_2":{"rich_text":[{"type":"text","text":{"content":"💬 Message à l'employeur"}}]}},
    {"object":"block","type":"paragraph","paragraph":{"rich_text":[{"type":"text","text":{"content":"<message court à coller dans un InMail / email — langue = langue de l'annonce>"}}]}}
  ]
}
```

Récupérer l'**ID de la page créée** dans la réponse (`d['id']`).

## Étape 6 — Générer CV (FR + EN) + lettre en une commande

```bash
source .venv/bin/activate && python -m candidature "<page_id>"
```

Le package `candidature` est le **point d'entrée unique** : il enchaîne la génération CV (boucle FR + EN) puis la lettre, et termine par un récap. Les fichiers de même nom sur Notion sont **remplacés** automatiquement (les autres sont conservés → FR et EN cohabitent).

### Structure du CV généré

Le CV comporte 4 sections dans cet ordre : **Formation → Expérience professionnelle → Compétences techniques → Hobbies/Loisirs**.

La section Hobbies est lue automatiquement depuis la page **Mon Profil** (page ID `2cae3c6f2d7c8144a882e034e5bbf2b3`) : blocs `heading_3` "Hobbies FR" / "Hobbies EN" suivis de `bulleted_list_item`. Si la lecture Notion échoue, le fallback `PROFIL_FALLBACK["hobbies"]` dans `candidature/cv.py` prend le relais. Pour modifier les hobbies, éditer la section correspondante dans la page Mon Profil — les CVs générés suivants en tiennent compte automatiquement.

Variantes utiles :
- `python -m candidature` (sans arg) → traite **toutes** les candidatures de la base. Filtrable avec `--status "À postuler"`.
- `python -m candidature <page_id> --no-upload` → local seulement, pas d'upload Notion.

## Étape 7 — Récap

Donner à l'utilisateur :
- le **lien** de la page Notion créée,
- la **priorité** retenue + une phrase de justification,
- les **fichiers générés** (CV FR, CV EN, lettre PDF),
- le **message à l'employeur** (recopier le texte tel quel — c'est ce qu'il colle dans LinkedIn/email),
- les **points d'attention** (compétence absente de la cache, langue skippée, doublon, annonce illisible…).

Ne pas changer `Statut` (reste `À postuler` jusqu'à envoi réel) sauf demande explicite.

---

## Gestion des erreurs courantes

- **`WebFetch` bloqué** → demander le texte collé.
- **jobup.ch listing vide** → utiliser l'URL directe `/en/jobs/detail/<jobid>/`.
- **`NOTION_TOKEN` absent** → s'arrêter avant les scripts, demander de l'exporter.
- **`ModuleNotFoundError: No module named 'requests'`** → tu as lancé `python -m candidature …` sans activer le venv. Préfixer par `source .venv/bin/activate &&`.
- **Compétence absente de la cache** → la signaler dans le récap (ne pas créer sans confirmation).
- **Échec d'upload** → relancer `python -m candidature <page_id>` (idempotent).
- **`object_not_found` 404 sur curl** → vérifier que le token (`ntn_…`) est bien celui de l'intégration liée aux bases de données, pas un token OAuth d'un autre workspace.
- **CV qui déborde sur 2 pages** → le template `candidature/template.py` est calibré pour tenir sur une page. Avec la section Hobbies (4 bullets), le budget est ~4 expériences × 5 bullets. Si débordement : raccourcir les bullets dans Notion (propriété `Missions et réalisations`), pas modifier le template à la volée.
- **`400 Bad Request` sur PATCH /v1/pages avec `name.length should be ≤ 100`** → Notion limite les noms de fichiers à 100 chars. Le bout `<entreprise>_<poste>` est tronqué à 77 chars dans `candidature/cv.py` et `candidature/lettre.py`. Si un poste/entreprise particulièrement long fait encore exploser : raccourcir la valeur `Poste` dans Notion.
