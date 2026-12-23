# Repository notes

Use these defaults until maintainers replace them with repository specifics.

| Question | Default |
| --- | --- |
| What can change? | Only the requested component and directly related tests or docs |
| Where are the rules? | Read the nearest package README, contributing guide and CI job |
| How do we verify? | Start with the smallest relevant test, then run relevant CI equivalents locally |
| What data is allowed? | Synthetic fixtures and local test services |
| Who signs off? | Identify the component owner from repository metadata or ask the maintainer |
| What performance budget applies? | Use the documented service objective or agree on a target before optimizing |

Record exact setup, lint, test, build and benchmark commands here after confirming them. Include the working directory and required runtime. Link design records and identify any restricted directories. Never include credential values.
