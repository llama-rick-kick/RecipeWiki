# RecipeWiki profile 1

## Upstream rules

[OKF 0.3](okf-v0.3.md) is authoritative. The specification, [validator](validate.py)
and [Apache 2.0 license](LICENSE.md) are unchanged copies of SPEC.md,
skills/okf-generate/scripts/validate.py and LICENSE.md from
[open-knowledge-format at dfef2d1572aba0f9a1b7d305f6cf02836b62cce1](https://github.com/open-knowledge-format/open-knowledge-format/tree/dfef2d1572aba0f9a1b7d305f6cf02836b62cce1).
Update all three together after reviewing upstream changes.

OKF concepts use YAML mapping frontmatter with a type and a Markdown body.
Preserve unknown fields. Follow sections 5–7 for provenance, relationships and
actor identities. Sections 8–9 define optional indexes and logs. Only the root
index may have frontmatter. Log headings use ISO dates, newest first.

## Additional RecipeWiki conventions

Use the [template](../templates/recipe.md) as an authoring guide. The
placeholders explain the layout. Build a mapping and use agent.security.frontmatter
for YAML. Render title and description in the body using agent.security.markdown.
Keep these metadata fields plain. Validate URLs separately from text.
Omit unavailable optional fields and their display lines. Never infer quantities.

- Use type Recipe, title, a one-line description and one sources entry with
  resource set to the original HTTP(S) URL. Include source title and author
  when known, following OKF actor syntax. Credit the author and publisher in
  the visible Source link. Use tags for secondary classifications.
- Use x-recipewiki-details for yield, prep_time, cook_time, total_time, cuisine,
  difficulty, captured and last_verified. Quote dates as YYYY-MM-DD. A successful
  URL check alone does not establish OKF verification or human testing.
- Place one permitted photo just below the title. Use the recipe stem plus
  .webp beside the document or a permitted remote URL. Record image.source,
  image.credit and image.license under details. Otherwise give an
  image_unavailable reason. Never download an image without permission.
- Repeat the description and show known servings and times. Use one dash bullet
  per ingredient, optional level-three subgroup headings and consecutive numbered
  steps starting at one. Preserve units, ratios, times, temperatures and cues.
  Label one to three tips with Source or Suggestion as shown in the fixtures.
- Reserve x-recipewiki-personal for tested and favourite booleans, integer
  rating 1–5, last_prepared and modifications. Keep free text in Personal notes.
  Missing values mean unknown. Only the user can confirm testing.
- Choose a category from config/categories.yaml and at most one optional
  subcategory. Use lowercase ASCII hyphenated slugs. Require index.md at
  each populated level and root okf_version "0.3". Link to child indexes
  and recipes using inline Markdown. Require a root log.md with dated bullets.
  Reject broken local file links and duplicate source URLs, ignoring URL
  fragments, host case, explicit default ports and trailing slashes. Queries remain significant.

Some conventions require human review. See [limits](../ARCHITECTURE.md).


## Local safety restrictions

These are RecipeWiki conventions in addition to OKF. Use UTF-8 Markdown up
to 2 MiB per file and YAML up to 64 KiB with at most 16 collection levels.
Use unique keys, no explicit tags, anchors or aliases. Keep titles and
descriptions to one plain line of at most 10,000 characters. Do not use
terminal escape sequences, directional overrides, raw HTML, autolinks or
reference definitions. Use explicit inline links. Render only reviewed
documents. See [security guidance](../SECURITY.md).


## Relationship to extraction

The Phase 2B evidence model is temporary application data outside OKF.
Keep the actual retrieval URL, page canonical reference and recipe URL
distinct until provenance is reviewed. A page retrieval date does not imply
verification. Preserve group labels, quantities and steps during later
curation. An image reference conveys no permission. Do not copy parser fields
or warnings into frontmatter automatically.
