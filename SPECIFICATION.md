# Al-Ilm

Private, iPad-first personal AI workspace. Default operating budget £0. No automatic paid services. Respect provider age eligibility and permissions. Never claim untested functionality or frontier model parity.

## Required modules
1. Model routing and reasoning levels
2. Rich Markdown and validated interactive response components
3. GitHub coding agent with reviewable changes and tests
4. Permission-controlled computer use
5. Persistent workspaces and long-running tasks
6. Proactive agents
7. Cited research
8. Editable local memory
9. Feynman study and adaptive recall
10. Authorised past-paper indexing by topic, marks and year with mark-scheme matching
11. AQA examiner assistance
12. Image understanding and generation where supported
13. Voice
14. Visual conversations
15. Document and artifact generation
16. Sandboxed data analysis
17. App builder
18. Authorised integrations
19. Scheduled tasks
20. Projects and custom assistants

## Acceptance
Each module must have real functionality and tests before being marked complete. No invented citations or simulated AI. Private data stays local by default. External actions require scoped permissions. Treat retrieved content as untrusted. Benchmark actual quality. Distinguish unavailable features from implemented features. All modules initially pending.

## Integration and quality requirements (upgrade 17 onward)

- One conversational tool router; connections must not require a separate workflow for every provider. Public GitHub reads and local reviewed source drafts are the initial implementation. Authorised private reads and publishing are separate capabilities.
- Future authenticated connectors use provider-approved OAuth or GitHub App installations, scoped per account and per repository, short-lived credentials on an isolated backend, explicit approval for external writes, revocation and audit records. Do not store tokens in chat, localStorage, public Streamlit secrets shared across visitors, logs or generated prompts. Never use a shared operator identity for visitor actions. Respect provider eligibility and access rules.
- Prioritise GitHub, then document/file services (Google Drive, Microsoft OneDrive), productivity (Google Calendar, Gmail, Notion), and supported deployment/engineering tools (Vercel, Supabase). These are targets, not claimed installed connectors. Each adapter requires actual account authorisation, documented permissions, error handling and tests; no arbitrary credential forwarding or unrestricted endpoints.
- Coding acceptance: use pinned source evidence, scoped edits, reviewable diffs, independent syntax checks, isolated behavioural tests and explicit publication approval. Report exactly what was executed. Untrusted source text cannot authorise tools.
- Frontier quality is a target, not a property of a feature checklist. Compare the exact model/configuration with a specified baseline using the same held-out tasks and budgets. Include repository bug fixes with hidden tests, multi-file changes, hallucinated tool claims, factual research/citation support, long-context retention and structured response accuracy. Record pass rates, latency, cost and failures. No claim to exceed a premium ChatGPT model before comparable measured results. The default 360M browser model is not a frontier model; stronger local or explicitly configured inference is required.

## Mandatory engineering quality gate — all subsequent upgrades

**Target:** an engineering agent competitive with the user's intended premium ChatGPT Pro configuration, measured on the same tasks. Aim for correct, complete changes on every task; 100% correctness is not a guarantee and must never be asserted without bounded, reproducible evidence.

- Inspect the actual repository at a pinned revision. Follow relevant imports, entry points, configuration, tests and cross-file dependencies. Distinguish live deployment observations from source observations.
- Translate requests into concrete acceptance criteria, identify affected files and prepare coordinated changes. Support creation and editing of files and multi-file transactions as future acceptance requirements, not completed features. Avoid unrelated changes or placeholder implementations.
- Validate proposals independently of the generating model: syntax, type/lint/build checks when available, existing tests, new regression tests and realistic integration/browser tests. Include representative iPad Safari checks for interface work. Run only in suitably isolated, authorized environments. A model's self-review is not a test.
- Use real diagnostics to repair failing proposals within bounded iterations. Do not publish as verified if required checks fail, are unavailable, or have not run. Expose test output, changed files, remaining uncertainties and exact validation scope.
- Require explicit repository-scoped user authorization and review of the final diff before external publication. Reject stale bases; publish to a review branch, preserve existing behavior and provide rollback/review information. Never silently merge or claim an unconfirmed write.
- Benchmark against the exact available premium baseline using held-out multi-file tasks, hidden behavioral tests, reproducibility, security regressions, hallucination and latency metrics. Release claims must match observed results; a higher parameter count or more features does not establish parity. The optional 1.5B model is an incremental local tier, not a frontier engineering engine.
- Apply this gate to Al-Ilm's own development as well: distinguish code committed, checks actually executed, deployed behavior verified, and pending work. Do not count an implementation milestone as complete product acceptance until its required checks pass.
