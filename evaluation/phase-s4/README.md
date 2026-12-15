# S4 · Progressive discovery

Run `python evaluation/phase-s4/measure_s4.py` from the repository root.
The [results](routine-3.json) use [S3 fixtures and accounting](../phase-s3/README.md).
The S3 inputs, negative controls and both historical JSON files are unchanged.
The S4 recorder checks v2 against the entire frozen JSON. It asserts that
expanding the compact fixture restores the exact 80 rows in order.
The SDK uses isolated fictional databases. Counts below use compact request
plus delivered UTF-8 text unless specifically labeled. No provider token,
live-agent quality or formal pilot result is inferred.

| Measure | v2 | v3 S3 | v3 S4 |
| --- | ---: | ---: | ---: |
| Tools / minimal keys / required depth | 5 / 10 / 4 | 5 / 6 / 2 | 5 / 6 / 2 |
| Start schema with description | 2,794 | 1,724 | 1,784 |
| Inputs with descriptions / outputs | 8,956 / 5,933 | 7,886 / 5,933 | 7,873 / 5,474 |
| Server instructions | 581 | 530 | 530 |
| Simple median create request | 339.5 | 207.5 | 207.5 |
| Median through first offer, 3 calls | 2,309 | 2,141.5 | 1,555.5 |
| Median through first evidenced record, 4 calls | 2,707 | 2,539.5 | 1,953.5 |
| P95 through first record | 2,813 | 2,686 | 2,100 |
| Representative start request | 502 | 367 | 367 |
| Representative through offer / batch of two, 3 / 5 calls | 2,870 / 5,664 | 2,669 / 5,413 | 2,083 / 4,827 |
| Representative complete, 7 calls, 3 investigations | 6,824 | 6,547 | 5,961 |
| Same, requests plus content arrays | 7,662 | 7,377 | 6,729 |
| Fixed, 3 calls | 2,722 | 2,495 | 1,909 |
| Variable per investigation, 1.33 calls | 1,367.33 | 1,350.67 | 1,350.67 |
| Wide request | 10,159 | 44,081 | 6,354 |
| Wide variable, 7 pages + observe + record | 18,665 | 18,657 | 18,657 |

The median journey shrank 27.8% vs v2 and 23.1% vs S3 on the editable
checkout. The smaller catalog omits search administration fields. Only the
next-step hint changed on ordinary starts. All 30 pairs reached associated
evidence. First offers had a check, oracle and readiness. All 32 observed
shortlists (30 ordinary, representative, wide) matched v2 in order and
content except candidate IDs. This checks ranking parity and the useful
fields carried into the test. It cannot measure bugs found by a real agent.

## Wide scope and selective reads

The wide fixture has eight 97-character labels and ten component groups per
target. Each target repeats sixteen conditions on every row. S4 sends one
complete target and seven additional labels only when every group and flag
matches. The request is 37.5% below v2. The flat form remains available,
including its S3 cost for clients that keep spelling all 80 rows. Heterogeneous
targets must stay explicit. The compact and expanded creates replay the same
session with identical digest. Global exclusions survive both forms.

Reading all seven pages still verifies the whole digest. The separate focused
read of the final target with its global limits costs 2,693 B in one call.
It includes the full manifest identifier and cannot verify the full digest
alone. With observation and record this costs 3,877 B in three variable
calls. The two ordinary operations alone cost 1,184 B. These single-result
stress journeys all exceed the 1.5 call average. Both page-reading journeys
exceed 3,500 B. The original R5 custom vocabulary stress remains separate
at 19,287 B for nine variable calls on v2. No ceilings were changed.

## Provenance

The build probe ran the private distribution builder at `499dc02`, installed
the wheel with `uv pip install --no-deps --target` into a temporary directory
and imported it outside the checkout. It reported packaged and the exact
commit. Editing a Python file in a temporary copy returned modified without
a revision. The clean source checkout reported editable without a revision.
Checks cover Python files and packaged build metadata against wheel RECORD,
or Python blobs against the loaded checkout. This is a consistency check
against local metadata, not a signature, environment attestation or a hash
of already executing bytecode. The catalog fingerprint covers knowledge.

## Adapter and installation checks

| UTF-8 bytes | v2 and v3 at S3 | Shared S4 adapter |
| --- | ---: | ---: |
| QA methodology | 3,813 | 2,869 |
| Routine adapter | 2,956 | 2,550 |
| Both instructions | 6,769 | 5,419 |
| On-demand routine reference | 6,420 | 6,512 |

The S3 Skills supported v2 only. The S4 reference now covers both contracts.
These are file sizes. The SDK figures above exclude Skill loading.
Run `python evaluation/phase-r5/budgets.py /tmp/r5.json` and
`python -m pytest -q`. The installation profile tests use the real Skills CLI
and profile probe with a fictional slot, identity and launcher. They switch
legacy → routine → routine-3 → routine → legacy, preserve local methodology
edits and refuse a mismatched handshake, an edited adapter or store overrides.
The routine integration tests use the shipped v3 example, restart the server,
restore v2, reopen v3 and verify the evidence handle, blocked outcome and gaps.
A scripted refusal tests recording semantics. No live operator translation
or external host authorization was exercised.
