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
