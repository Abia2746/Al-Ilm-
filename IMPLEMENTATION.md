# Al-ʿIlm implementation checklist

Acceptance is tracked against SPECIFICATION.md. An unchecked row can contain working code. Closure requires evidence for the whole module. Browser and model-dependent behavior still need end-to-end acceptance on the target device.

| # | Module | Implemented scope | Outstanding acceptance |
|---|---|---|---|
| 1 | [ ] Model routing and reasoning | Four token budgets and size-based routing across installed local Ollama models. Cloud aliases rejected. | Live reasoning, latency, quality-aware routing and model comparison. |
| 2 | [ ] Interactive responses | Validated headings, paragraphs, emphasis, tables, revealable recall, Markdown lists and fenced code. | Streaming, broader Markdown and Safari accessibility. |
| 3 | [ ] GitHub coding | Local single-file proposal, patch check, syntax checks for JS/Python, opt-in draft PR publication scoped to Al-Ilm. | Live model-to-PR run, multi-file edits and isolated execution of repository tests. |
| 4 | [ ] Permission-controlled computer use | Revocable reading-frame actions for heading extraction, scrolling and answer reveal. | Broader controlled browser workflows and device testing. |
| 5 | [ ] Workspaces and long-running work | Persistent projects and SQLite queue for scheduled study jobs. Restart recovery and cancellation tested. | Longer workloads, multi-client contention and browser delivery. |
| 6 | [ ] Proactive agents | Open-workspace due reminders and explicitly scheduled local study-card generation. | Adaptive initiation and real generated-card evaluation. |
| 7 | [ ] Cited research | Local source search, optional Wikipedia discovery, revision links, exact quote checks on generated findings. | Multi-source research depth, entailment checks and independent factual validation. |
| 8 | [ ] Editable memory | Local project notes can be created, edited, deleted, exported and explicitly included in chat. Legacy note migration tested. | iPad persistence and recovery acceptance. |
| 9 | [ ] Feynman study and recall | Explain before revealing the reference. Recalled cards get increasing intervals, missed cards return after ten minutes. | Model coaching and educational outcome evaluation. |
| 10 | [ ] Past-paper indexing | Authorised text or selectable-text PDF import, question IDs, marks, year, topic filters, manual correction, unique scheme matches. | Gold-standard real AQA corpus, scanned/multi-column papers and full subject taxonomy. |
| 11 | [ ] AQA examiner assistance | Save practice answers, compare with matched criteria and request local feedback with exact scheme quotations. | Teacher calibration, level descriptors and grading reliability. |
| 12 | [ ] Images | Real English OCR, local vision-model adapter and optional local diffusion with a required safety checker. | Real vision/generation weights and output evaluation. |
| 13 | [ ] Voice | Feature-detected microphone recording, playback, local-device speech synthesis, optional whisper.cpp transcription. | Physical Safari microphone, transcription quality and duplex conversation. |
| 14 | [ ] Visual conversations | Follow-up questions use the selected image and current conversation. Switching images resets context. | Live vision model and multi-turn accuracy benchmark. |
| 15 | [ ] Artifacts | Markdown document, calendar, workspace JSON and standalone HTML recall app downloads. | Safari file handling and more document formats. |
| 16 | [ ] Sandboxed data analysis | Bounded CSV parsing and numerical summaries inside a terminating Web Worker. | Broader analyses, data visualisation and iPad worker measurement. |
| 17 | [ ] App builder | Generates a portable interactive HTML recall app from project cards. | General-purpose specification-to-app generation and sandbox testing. |
| 18 | [ ] Integrations | Calendar export, file imports, explicit public Wikipedia search and scoped GitHub CLI publication. | Live client interoperability and permission lifecycle tests. |
| 19 | [ ] Schedules | Persistent due times, calendar alarms and host-side scheduled work with restart recovery. | Recurrence, system notifications and device acceptance. |
| 20 | [ ] Projects and assistants | Separate project notes, cards, papers, sources, tasks, chats and editable assistant instructions. | End-to-end multi-project model personalisation. |

## Reproducible benchmark

Run `node benchmark.mjs`. The 16 authored questions contain unrecognised terms intentionally. The run extracted 16/16, read marks for 16/16, matched 16/16 shuffled scheme entries, and classified topics for 13/16. Three were sent for review. The benchmark covers a single synthetic paper. It measures neither PDF layout accuracy across AQA papers nor model reasoning.

## Tests

Run the commands in README.md. Node tests cover academic indexing, abstention, evidence checks, study intervals, persisted data, Markdown, permission scopes, calendar escaping and CSV. Python tests exercise HTTP, private TLS authentication, PDF extraction, English OCR, Git patch application, draft PR request construction and durable job transitions. Fixture model and GitHub responses exercise adapters only. Browser tests are maintained separately in test_ui.py.
