---
name: profil
description: Ajoute ou met à jour des entrées dans les bases Notion du profil (expériences, compétences, formations, hobbies). Déclencher quand Pierre-Louis dit "ajoute mon expérience chez X", "ajoute la compétence Y", "mets à jour mes hobbies", "ajoute ma formation à Z".
---

# Skill : Gestion du profil Notion

Permet d'ajouter ou mettre à jour les entrées dans les bases Notion du pipeline de candidature :
- **Expériences** professionnelles (FR + EN en deux pages liées)
- **Compétences** techniques
- **Formations**
- **Hobbies** (page Mon Profil)

## Pré-requis

- `NOTION_TOKEN` exporté dans l'environnement.
- Les IDs de bases sont lus depuis l'env (avec fallback sur les valeurs hardcodées).

## IDs Notion

```bash
DB_EXPERIENCES=${NOTION_DB_EXPERIENCES:-c2e4f454f7d64578bf5b8a90ed5089e9}
DB_COMPETENCES=${NOTION_DB_COMPETENCES:-1bd22b2fd79047089f1db0f86f9c1f98}
DB_FORMATIONS=${NOTION_DB_FORMATIONS:-8d83cdd6c5a946618e0a5c5711092681}
PAGE_PROFIL=${NOTION_PAGE_PROFIL:-2cae3c6f2d7c8144a882e034e5bbf2b3}
```

---

## 1 — Ajouter une expérience professionnelle

Une expérience = **deux pages** dans Expériences (une FR, une EN), avec les mêmes dates et le même `Ordre`.

### Informations à collecter

Demander à Pierre-Louis :
1. **Entreprise** (nom exact)
2. **Poste** (intitulé FR, puis EN)
3. **Lieu** (ville, pays)
4. **Date début** (YYYY-MM-DD ou YYYY-MM)
5. **Date fin** (idem, ou vide si poste actuel)
6. **Description courte FR** (sous-titre affiché sous l'intitulé)
7. **Missions et réalisations FR** (bullets séparés par `\n`, préfixe `•` facultatif)
8. **Description courte EN** + **Missions EN** (traduction)
9. **Ordre** (nombre : plus grand = plus haut dans le CV ; par défaut 10)

### Créer la page FR

```bash
curl -s -X POST "https://api.notion.com/v1/pages" \
  -H "Authorization: Bearer $NOTION_TOKEN" \
  -H "Notion-Version: 2022-06-28" \
  -H "Content-Type: application/json" \
  -d '{
    "parent": {"database_id": "'$DB_EXPERIENCES'"},
    "properties": {
      "Poste":                    {"title":     [{"text": {"content": "<POSTE_FR>"}}]},
      "Entreprise":               {"rich_text": [{"text": {"content": "<ENTREPRISE>"}}]},
      "Lieu":                     {"rich_text": [{"text": {"content": "<LIEU>"}}]},
      "Début":                    {"date":      {"start": "<YYYY-MM-DD>"}},
      "Fin":                      {"date":      {"start": "<YYYY-MM-DD>"}},
      "Description courte":       {"rich_text": [{"text": {"content": "<DESC_COURTE_FR>"}}]},
      "Missions et réalisations": {"rich_text": [{"text": {"content": "<BULLETS_FR>"}}]},
      "Langue":                   {"select":    {"name": "FR"}},
      "Ordre":                    {"number":    <ORDRE>}
    }
  }'
```

> Si le poste est actuel, omettre la propriété `"Fin"` (pas de date de fin).

### Créer la page EN

Même appel, en remplaçant `<POSTE_FR>` par `<POSTE_EN>`, les bullets par leur traduction, et `"Langue": {"select": {"name": "EN"}}`.

### Résultat

Signaler les deux IDs de pages créées (FR + EN) et proposer de les ajouter dans la cache `references/relations-cache.md` du skill `candidature`.

---

## 2 — Ajouter une compétence

### Informations à collecter

1. **Nom** de la compétence (ex : `DuckDB`, `Terraform`, `LiteLLM`)
2. **Catégorie** : `Langages` | `Cloud & Infra` | `Data Engineering` | `IA & LLM` | `DevOps` | `Autres`
3. **Niveau** (optionnel) : `Expert` | `Avancé` | `Intermédiaire` | `Débutant`
4. **Années d'expérience** (optionnel, number)

### Créer la page

```bash
curl -s -X POST "https://api.notion.com/v1/pages" \
  -H "Authorization: Bearer $NOTION_TOKEN" \
  -H "Notion-Version: 2022-06-28" \
  -H "Content-Type: application/json" \
  -d '{
    "parent": {"database_id": "'$DB_COMPETENCES'"},
    "properties": {
      "Compétence":           {"title":  [{"text": {"content": "<NOM>"}}]},
      "Catégorie":            {"select": {"name": "<CATEGORIE>"}},
      "Niveau":               {"select": {"name": "<NIVEAU>"}},
      "Années d'\''expérience": {"number": <ANNEES>}
    }
  }'
```

> Omettre `Niveau` et/ou `Années d'expérience` si non renseignés.

### Résultat

Signaler l'ID de la page créée et proposer de l'ajouter dans la cache `references/relations-cache.md`.

---

## 3 — Ajouter une formation

### Informations à collecter

1. **Diplôme / Intitulé** (title)
2. **École / Organisme**
3. **Lieu**
4. **Année début** (YYYY-MM-DD) et **Année fin** (idem, ou vide)
5. **Description** (mention, spécialisation, note…)
6. **Langue** : `FR` ou `EN`

### Créer la page

```bash
curl -s -X POST "https://api.notion.com/v1/pages" \
  -H "Authorization: Bearer $NOTION_TOKEN" \
  -H "Notion-Version: 2022-06-28" \
  -H "Content-Type: application/json" \
  -d '{
    "parent": {"database_id": "'$DB_FORMATIONS'"},
    "properties": {
      "Formation":       {"title":     [{"text": {"content": "<DIPLOME>"}}]},
      "École/Organisme": {"rich_text": [{"text": {"content": "<ECOLE>"}}]},
      "Lieu":            {"rich_text": [{"text": {"content": "<LIEU>"}}]},
      "Année":           {"date":      {"start": "<YYYY-MM-DD>", "end": "<YYYY-MM-DD>"}},
      "Description":     {"rich_text": [{"text": {"content": "<DESCRIPTION>"}}]},
      "Langue":          {"select":    {"name": "<FR|EN>"}}
    }
  }'
```

> Omettre `"end"` dans `Année` si l'année de fin est la même que le début, ou si non renseignée.

---

## 4 — Mettre à jour les Hobbies (page Mon Profil)

Les hobbies sont des **blocs** dans la page Mon Profil, pas des propriétés. La stratégie la plus sûre est de récupérer les blocs existants, identifier les bullets sous chaque heading, puis les remplacer.

### Récupérer les blocs actuels

```bash
curl -s "https://api.notion.com/v1/blocks/$PAGE_PROFIL/children" \
  -H "Authorization: Bearer $NOTION_TOKEN" \
  -H "Notion-Version: 2022-06-28"
```

Identifier les IDs des `bulleted_list_item` sous "Hobbies FR" et "Hobbies EN".

### Mettre à jour un bloc existant

```bash
curl -s -X PATCH "https://api.notion.com/v1/blocks/<BLOCK_ID>" \
  -H "Authorization: Bearer $NOTION_TOKEN" \
  -H "Notion-Version: 2022-06-28" \
  -H "Content-Type: application/json" \
  -d '{
    "bulleted_list_item": {
      "rich_text": [{"type": "text", "text": {"content": "<NOUVEAU_TEXTE>"}}]
    }
  }'
```

### Ajouter un nouveau bullet

```bash
curl -s -X PATCH "https://api.notion.com/v1/blocks/$PAGE_PROFIL/children" \
  -H "Authorization: Bearer $NOTION_TOKEN" \
  -H "Notion-Version: 2022-06-28" \
  -H "Content-Type: application/json" \
  -d '{
    "children": [{
      "object": "block",
      "type": "bulleted_list_item",
      "bulleted_list_item": {
        "rich_text": [{"type": "text", "text": {"content": "<TEXTE>"}}]
      }
    }]
  }'
```

### Supprimer un bloc

```bash
curl -s -X DELETE "https://api.notion.com/v1/blocks/<BLOCK_ID>" \
  -H "Authorization: Bearer $NOTION_TOKEN" \
  -H "Notion-Version: 2022-06-28"
```

---

## Après chaque ajout

1. **Afficher le lien Notion** vers la page créée (format `https://notion.so/<id-sans-tirets>`).
2. **Proposer de mettre à jour `references/relations-cache.md`** du skill `candidature` avec le nouvel ID, pour éviter un refetch lors des prochaines candidatures.
3. Pour les expériences : rappeler que les deux pages (FR + EN) doivent être liées dans la candidature via `Expériences sélectionnées`.
