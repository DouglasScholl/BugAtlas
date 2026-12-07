# Selecting investigations

Use BugAtlas recommendations as a compact decision aid. `explore_next` combines the session's recorded observations, scope, relationships, prior outcomes, variation state and reported budget. Do not call every catalog or detail tool, and do not treat a ranked score as a defect likelihood.

## Review each candidate

Check, in this order:

- **Scope and prerequisites:** Does the target and operation fit the explicit charter? Are stated prerequisites present?
- **Grounding and oracle:** Which observations or requirements support it? Is the expected result normative, comparative, or only exploratory?
- **Functional impact and diversity:** Could it affect meaningful data or a user workflow? Does it investigate a different relationship or failure mechanism from recent checks?
- **Unexplored conditions:** Which boundary, equivalence class, state, representation, sequence, or controlling input is new?
- **Effort and evidence:** Can it be completed and checked within the remaining browser budget and effort estimate, leaving room for reproduction?

Prefer candidates that are both consequential and answerable. Do not select solely because one is cheap or highly ranked.

## No ready candidate

Use a returned context-discovery suggestion to learn one missing fact, then report that observation in the next `explore_next` call. If a known relationship is grounded but absent from the generated list, formulate a bounded agent-defined comparison through the supported investigation/outcome contract. Preserve its source as agent-defined. If no grounded question exists, record the uncertainty or move to another authorized area. Never repeat unchanged hypothesis inputs expecting a different answer.

## Example

Fictional scheduling app: two views show the same event, but only the calendar view has been observed after saving. A recommendation to “check synchronization” is a useful lead only if identity and refresh timing can be compared. The experiment is to keep the event ID and saved state fixed, wait the documented refresh interval, and compare the title in both views. A generic “calendar systems can have sync bugs” match without an applicable comparison is not enough.
