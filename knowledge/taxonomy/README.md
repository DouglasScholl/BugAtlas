# Controlled taxonomy

The [vocabulary](vocabulary.yaml) is versioned independently of entries. Each dimension is a separate map. A pattern has one primary category, optional secondary categories, and independent components, operations, conditions and optional domains. Heuristics describe their own compatible categories, components and operations.

| Dimension | Meaning |
| --- | --- |
| Categories | Family of the failure mechanism. The primary category determines the directory and ID prefix. |
| Components | Product surfaces or participants involved in the investigation. |
| Operations | User or application actions pertinent to the mechanism. |
| Conditions | Fixture properties or environmental circumstances that expose the behavior. |
| Domains | Optional contexts for applying an otherwise portable idea. |
| References | Citation IDs resolved to a title, HTTP(S) URL and description of the source's role. |

Use lowercase ASCII `snake_case` keys beginning with a letter. Separate words with a single underscore. Use concise English labels and preserve existing keys and case. Category prefixes use 2–8 uppercase ASCII letters and must be unique. `HEUR` is reserved. Pattern IDs append a hyphen and at least three digits to the primary prefix, such as `DATA-001`. Heuristics use `HEUR-001` and onward. IDs remain stable, including numeric padding.

Before adding a term, search for an equivalent and check whether the concept is a component, operation, condition or domain. Prefer a specific semantic distinction with at least one concrete use. Add the term and its references in the same change, bump the vocabulary knowledge version and validate the full catalog. Renaming or removing terms requires coordinated entry migration and review. Prefer compatible additions over renames. Tags follow the same slug convention and are free-form, so contributors can use an existing tag without changing the taxonomy.
