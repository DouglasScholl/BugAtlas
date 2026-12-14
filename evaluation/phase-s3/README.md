# S3 · Routine contract measurements

## Protocol

Base `60a453edfd5fdc8f0a6373af32f10386a2842971`. The paired fixtures and
[routine-2 results](routine-2.json) were frozen at `6f25ec0`, followed by
30 [negative controls](negative_s3.py) at `747d3af`, before runtime changes.
Use the repository Python environment from the root.

```sh
python evaluation/phase-s3/measure.py 2
python evaluation/phase-s3/measure.py 3
python evaluation/phase-r5/budgets.py /tmp/r5.json
```

The first two commands run the in-memory MCP SDK against fresh temporary
stores. The recorded catalog fingerprint and fixture hash must agree. The
recorder uses [R5 accounting](../../docs/CONTEXT_BUDGETS.md). Inputs include
raw descriptions. Requests use compact UTF-8 JSON. For the totals add only
request and delivered text. The domain, escaped content arrays and envelope
are separate projections. No model, Skills, browser or tokens were measured.
The scripted fixtures are fictional assertions of work. They do not establish
that an autonomous agent can infer the correct limits or operate an application.

- The paired series crosses five labels (English and Portuguese) with six
  boundary configurations. Each cold journey includes catalog, start,
  observation with offer, and one outcome with associated evidence. No retries
  or optional detail calls. P95 uses nearest rank. The fixture helper flattens
  only this fixed set with at most one explicit veto. It cannot translate
  general v2 prose or recover inferred prohibitions.
- The R5 representative journey includes an optional detail, a two-outcome
  batch, a follow-up and finish. The first batch records two investigations.
  Variable averages exclude catalog, start and finish, dividing by three.
- Run the original R5 seven-page stress case separately. Its artificial
  component and condition names are outside the v3 vocabulary. The paired
  companion uses eight targets, ten component groups, sixteen conditions,
  seven scope pages, one observation and one outcome. It exposes the cost
  of repeating target-level conditions on flat rows. Include the pages
  in variable averages. Report the start separately.

## Build provenance

On the baseline editable checkout, `paths.installed_source_revision()` returned
`None` and the catalog returned `unavailable`. The reader only examines
`bugatlas/_build.json`. The checkout lacks this release metadata.
`python scripts/build-private-distribution.py --revision 60a453e --output /tmp/s3-wheel`
built from the committed archive. Importing the same reader from that wheel
returned the exact 40-character base SHA. S4 should decide how to distinguish
editable, dirty and packaged sources in the adapter and verify installed
builds separately. Never substitute the current working directory's HEAD for
the loaded package revision.

## Observations on the same catalog

See [v2](routine-2.json) and [v3](routine-3.json). Ruff formatting changed
only whitespace in the fixture source after the freeze. Replaying v2 produced
the same figures with the updated source hash. Units are bytes unless stated.

| Measure | routine-2 | routine-3 |
| --- | ---: | ---: |
| Tools / required minimal keys / required depth | 5 / 10 / 4 | 5 / 6 / 2 |
| Start input + description | 2,794 | 1,724 |
| All inputs + descriptions | 8,956 | 7,886 |
| Output schemas / instructions | 5,933 / 581 | 5,933 / 530 |
| First starts / first evidenced records | 30 / 30 | 30 / 30 |
| Median create request | 339.5 | 207.5 |
| Median through first offer (3 calls) | 2,309 | 2,141.5 |
| Median through first record (4 calls) | 2,707 | 2,539.5 |
| P95 through first record | 2,813 | 2,686 |

The median request shrank 38.9%. The median journey shrank **6.2%**.
The S4 target of 25% remains open. Neither arm measures agent interpretation,
host denials, ranked quality, real execution or pilot acceptance.

### Representative R5 flow

| Measure | routine-2 | routine-3 |
| --- | ---: | ---: |
| Start request / delivered | 502 / 617 | 367 / 549 |
| Through first offer (3 calls) | 2,870 | 2,669 |
| Through two-result batch (5 calls) | 5,664 | 5,413 |
| Fixed (3 calls), text / content array including requests | 2,722 / 3,106 | 2,521 / 2,897 |
| Variable calls per investigation | 1.33 | 1.33 |
| Variable per investigation, text / content array including requests | 1,367.33 / 1,518.67 | 1,350.67 / 1,502 |

### Stress is outside the average budget

The original R5 v2 case still takes 9 variable calls and 19,287 B
(21,533 B by content array). In the paired companion, reconstructing all seven
pages verifies the digest including the v3 profile marker. Largest page in
either arm is 2,832 B delivered or 3,290 B by content array.

| Paired wide scope | routine-2 | routine-3 |
| --- | ---: | ---: |
| Start request alone | 10,159 | 44,081 |
| Variable calls for one investigation | 9 | 9 |
| Variable requests plus text / content array | 18,665 / 21,731 | 18,657 / 21,727 |

Both arms exceed 8,000 B fixed and the 1.5 call / 3,500 B variable ceilings.
Flat rows repeat labels and conditions. S4 must evaluate wide-plan cost and
on-demand reads without merging inconsistent limits or dropping prohibitions.

## Regression evidence

The clean #70 baseline passed 735 tests at 86% coverage. Run the full suite
with `python -m pytest -q`. Targeted checks are in
[test_planning_scope](../../tests/unit/test_planning_scope.py) and
[test_routine_three](../../tests/integration/test_routine_three.py).
All 30 pairs match on persisted structural limits, comparing narrative-only
fields separately from eligibility. Digests are checked per contract.
All 30 malformed v3 requests were rejected without changing session or offer
rows. These are server controls. No ambiguous operator prompts were evaluated.
Additional regressions cover malformed terms, vetoes, STDIO restart, replay,
atomic rejection, profile stripping, import isolation and index collisions.
