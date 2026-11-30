# Knowledge review

Automated validation checks the YAML representation, schemas, taxonomy values, identity conventions and cross-references. Human semantic review evaluates whether the guidance is correct, distinct and useful in practice. Use the production catalog test to confirm the initial category coverage and the CLI to report file and field diagnostics.

| Criterion | Review question |
| --- | --- |
| Distinctness | Does the failure mechanism or reasoning strategy justify a separate ID? Could an existing record cover it with a condition or counterexample? |
| Technical correctness | Are the mechanism, lifecycle and observable outcomes plausible, and can a controlled fixture demonstrate them? |
| Practical applicability | Can a tester tell which products and scenarios benefit from the entry? |
| Clarity | Are actor, action, state and observation specific and understandable? |
| Context awareness | Are prerequisites, disqualifiers and actual contextual severity accounted for? |
| Actionable exploration | Is there a small experiment that can discriminate between plausible explanations? |
| Test oracle | Is the basis independent where practical, and does it address uncertainty and application-specific policy? |
| Evidence | Could another tester reproduce and compare the result using the proposed sanitized evidence? |
| False positives | Does the entry name a concrete legitimate explanation and a way to check it? |
| Safety | Are permissions, synthetic fixtures, action scope, side effects and resource use bounded? |
| Reference accuracy | Does the source support the cited method, and is any licensed reuse properly attributed? |
| Token efficiency | Does each field add information that helps select, perform or interpret an investigation? |

Review entries in the PR by ID. Record source verification, fixture observations or rationale, reviewer identity and unresolved questions. For a shared mechanism, inspect linked records together. Check the exact source and its terms before reusing material. Write original scenarios and wording. Keep company-specific behavior, customer data, proprietary catalogs, training content, credentials and uncontrolled execution instructions out of contributions.

## Initial catalog review status

All 100 defect patterns and all 25 heuristics are AI-authored original formulations and carry `needs_human_review`. Automated checks validate structure and consistency. A person's independent QA review and fixture exercise are still needed to verify technical applicability, oracle assumptions and source attribution. Prioritize high-risk defaults and scenarios involving concurrent effects, temporal rules, delegated workflows or accessibility criteria.

Examples can make an unverified product assumption sound definitive. Treat an entry as a starting hypothesis and seek independently observable evidence. Reassess default risk against the application's impact and contract. Use the exact applicable WCAG criterion and a supported interaction mode when reviewing accessibility entries.
