# Choosing what to test

## Significance first

Prefer what could hurt users most if wrong: stored data, money and calculations, identity and permissions that are in scope, status changes, search and filter results, counts and totals, and data that moves between features. Cosmetic checks rank lower unless they hide state.

## Selection checklist

For each candidate ask:

1. Is it grounded in something observed or stated about this application?
2. What functional impact would a defect have?
3. Does it answer a different question from work already done?
4. Is there a usable oracle and a clear completion point?
5. Does it cross a feature boundary or an unexplored condition?
6. Is the effort reasonable for the remaining budget?
7. Is it fully authorized, with no new permission needed?

Scores or rankings from any tool are signals, not defect probabilities or orders. A lower rank is not a prohibition and a higher one grants nothing.

## Pick a diverse small set

Choose a few tests that ask distinct questions rather than many near-copies. For each, define: the changed condition or operation, what is held constant, the comparison, the expected result and its source, the evidence to capture, and where you will stop.

## When nothing is suggested

Your own grounded tests need no suggestion. Observe and map more of the authorized functionality, then plan again from the new facts. Do not ask again with unchanged information. Do not invent behavior. Missing prerequisites mean a bounded discovery step, not a guessed test.

## Adapt

After each outcome update the model: a pass lowers the priority of nearby equivalents, a suspicion deserves focused reproduction, a block needs a changed prerequisite before retrying, a new relationship may open better tests. Avoid repeating completed or blocked work without a reason.
