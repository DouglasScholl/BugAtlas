# Exploration dimensions

| Dimension | Test design question |
| --- | --- |
| Boundary | What is the documented transition around a minimum, maximum, date cutoff or empty state? Which two adjacent values discriminate? |
| Lifecycle | What happens to an existing record when its category, configuration or workflow state changes? |
| Dependency | Does a controlling field change the eligibility, requiredness or display of dependent data? |
| Equivalent operation | Which contract applies to editing through a detail view and another supported editing path? |
| Persistence and representation | When completion is observable, do reopened details and the corresponding list or export agree where equivalent? |
| Interruption | What should happen to a permitted draft after ordinary navigation away and return? Is a recovery path documented? |
| Stale information | Can a permitted refresh clarify whether a difference reflects expected delay or a durable mismatch? |
| Supported configuration | Does the same contract apply across supported locale, time zone, role or display settings? |

Pick a small controlled comparison that isolates a meaningful condition. Add an interaction only when both factors could change the result and the oracle accounts for both.
