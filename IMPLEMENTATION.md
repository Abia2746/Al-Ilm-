# Al-ʿIlm implementation checklist

All 20 modules have executable code. A checked row means the stated baseline passed its acceptance check. An unchecked row identifies a material capability or validation gap. Physical iPad Safari and frontier-model parity have not been established. [Test runs and benchmarks](BENCHMARKS.md)

| # | Module | Executable implementation and evidence | Remaining work |
|---|---|---|---|
| 1 | [ ] Routing and reasoning | Automatic budgets, optional benchmark-based GGUF selection, two-pass GGUF review, model-size routing, exact division, percentages and local GGUF/Ollama adapters. Three real text models benchmarked. Browser-local GGUF ran without prompt uploads. | Broad reasoning evaluation, tool selection, context management and quality-aware routing. |
| 2 | [ ] Interactive responses | Streaming GGUF chat, cancellation, branchable and searchable conversation history, signed charts, sortable tables, Markdown, native MathML for basic equations, tables, code, validated recall blocks, copy and speech controls. Real browser send and follow-up tests. | Richer components, fuller equation support and accessibility evaluation on iPad. |
| 3 | [ ] GitHub coding | Real model generated single-file and two-file patches that applied cleanly. The publisher verifies the main commit and syntax and writes all selected changes in one commit. Python/JS syntax checks with one repair attempt. Optional isolated Node test runner. | Iterative test-driven self-correction, real authenticated publication through the app and execution of the Docker runner. GitHub writes made during development used the connected repository integration. |
| 4 | [ ] Permission-controlled computer use | Reading pane can inspect headings, scroll and reveal answers under individually granted permissions. Revocation tested in browsers. | General browser and desktop controls. |
| 5 | [ ] Workspaces and long-running work | Local projects and host SQLite jobs. Queued work runs when due. Expiring database leases protect active jobs across workers and recover abandoned work. A real model produced cards from a scheduled job. | General-purpose long jobs, multi-client conflict resolution and interruption stress tests. |
| 6 | [ ] Proactive agents | Opt-in study coach prioritises due and repeatedly missed cards. Due reminders and scheduled note-to-card generation. | Wider autonomous workflows and background notifications on iPad. |
| 7 | [ ] Cited research | BM25 passage ranking with duplicate suppression, live Wikipedia discovery with revision links, Crossref abstract discovery, DOI/title verification and exportable multi-provider briefs, model synthesis with checked passage IDs and exact source text. Citation rejection and real generation tested. | Wider source discovery, multi-hop synthesis, claim entailment and independent factual verification. |
| 8 | [x] Editable local memory | Create, edit, delete, reload, export and restore project notes. Existing notes migrate. Browser tests cover isolation, persistence and optional inclusion in chat. Opt-in earlier-chat retrieval shows the supplied excerpts. | Cloud or cross-device sync is outside this local baseline. |
| 9 | [ ] Study and adaptive recall | Explain from memory, compare, receive source-linked coaching, rate recall, schedule the next review and prioritise weak cards. | Longitudinal learning outcomes and coaching-quality evaluation. |
| 10 | [ ] Past-paper indexing | TXT, text-layer PDF and English scan OCR. Preserves question IDs, PDF pages, marks, year and subject; joins unique scheme IDs. Separate practice-paper and self-mark exports. Keyed multiple-choice quizzes score answers and prioritise prior misses. Matched all 87 blue multiple-choice keys across two published MIT exams. | Teacher-labelled AQA corpus, multi-column accuracy, more flexible matching and scan evaluation. |
| 11 | [ ] AQA examiner assistance | Save answers and request criterion-linked formative feedback. Real model and source-reference checks passed. | Teacher-calibrated grading, level-of-response judgement and reliable mark estimates. |
| 12 | [ ] Images | Tesseract OCR and real vision-language inference, editable process diagrams with PNG export, plus an experimental local diffusion adapter with safety screening. Image generation exceeded the CPU test budget. | Image quality, hardware envelope and a broad visual evaluation. |
| 13 | [ ] Voice | Browser recording/playback, transcript-based chat with follow-up, local-device read-aloud, optional whisper.cpp and tested faster-whisper transcription. Five human-read clips benchmarked. | Physical Safari microphone, device voice availability and low-latency duplex speech. |
| 14 | [x] Visual conversations | A real model identified an image and answered a follow-up about that image with the previous turn supplied. Browser retains context for the selected image. | The accepted baseline is one image per conversation. A simulated Chromium camera frame passed the capture test. Physical camera and live video remain unvalidated. |
| 15 | [x] Document and artifact generation | Browser tests downloaded a Markdown document, calendar event and standalone interactive HTML recall app and inspected their contents. Editable pages keep saved versions. Word documents, slide decks and workbooks are generated and reopened. | Office layout fidelity on physical devices and on-device share-sheet acceptance. |
| 16 | [ ] Sandboxed data analysis | Bounded Web Worker parses CSV, calculates medians, quartiles, missing counts and histograms, exposes exact table values and exports results. Worker path and edge cases tested. | General code execution, spreadsheets, statistical modelling and larger datasets. |
| 17 | [ ] App builder | Builds standalone study apps from cards or from a validated local-model specification. Model-generated checklists, notes and revealable recall support sandboxed preview and HTML export. | General app development, arbitrary layouts and multi-file projects. |
| 18 | [ ] Authorised integrations | Explicit public search, file import, calendar export and reviewed GitHub publication. No automatic hosted inference. | Production GitHub authorisation lifecycle and wider integration coverage. |
| 19 | [x] Scheduled tasks | Persistent host-side study jobs run when due and recover on restart. Browser tasks support daily and weekly repeats and ICS alarms. Clock, cancellation, completion, export and repeat tests passed. | Browser-only reminders require an open workspace. Host work requires the personal computer to run. |
| 20 | [x] Projects and custom assistants | Isolated project stores and conversation histories, project-specific assistant instructions, opt-in memory and backup import. Browser tests inspect the actual model request to verify context isolation. | More advanced custom tools and shared assistants. |

## Release boundaries

The repository contains the implementation, setup instructions, fixtures and tests. Model weights and private runtime credentials are supplied by the operator. No public app deployment or paid provider activation was performed. Browser engine tests ran on Linux. A physical iPad, a teacher-reviewed exam corpus, an authorised production GitHub CLI session for the app and a controlled premium-model comparison are separate acceptance environments.

## ChatGPT Pro feature comparison, 28 November 2026

The comparison uses OpenAI's public [plan details](https://chatgpt.com/pricing/) and [release notes](https://help.openai.com/en/articles/6825453-chatgpt-release-notes). Availability varies by plan, platform, region and eligibility. The rows group related features so the implementation and remaining scope can be checked together.

| Capability | Available in Al-ʿIlm | Outstanding |
|---|---|---|
| Model choice, reasoning and context | Installed GGUF and Ollama models, arithmetic tools, local GGUF draft review on Extra High, and optional routing from measured exact-answer scores and latency | Frontier intelligence, hosted capacity, large-context validation and service-level speeds |
| Chat, memory and study | Branch any reply, search archived chats, include passages from previous project chats with visible sources, attach documents, use guided study and save named instruction skills | Robust long-term personalisation and independent learning-outcome assessment |
| Work, projects and Space | Private projects, editable pages with saved versions, research briefs, Office imports and downloads, and scheduled recall jobs | Shared multi-user spaces, cross-device sync and general autonomous work |
| Search, deep research and research apps | Explicit two-provider discovery, ranked source passages, local synthesis, passage citations, report download and editable reports | General web discovery, multi-hop investigation and claim-level factual evaluation |
| Data analysis, charts and office extensions | Interactive sortable chat tables, numeric charts, CSV statistics, DOCX/PPTX/XLSX reading and writing | Embedded Office/Google Sheets extensions and general-purpose numerical notebooks |
| Codex, desktop editing and Remote | Scoped patches to a configured personal checkout, syntax repair, optional isolated tests and reviewed draft PR controller | Authenticated app-to-GitHub release test, general repositories and managed remote execution |
| Vision, images and voice with video | Image questions, one-shot camera capture, speech transcription, voice turns and editable study diagrams exported to PNG | Duplex live audiovisual conversation; verified photographic image synthesis |
| Sites, browser, plugins and developer mode | Local study app builder, permission-scoped reading pane and named instruction skills | General interactive browser, site deployment, third-party plugin execution, authoring and distribution |
| Proactive suggestions and scheduling | Opt-in recall reminders and durable local jobs | General proactive discovery and unattended iPad notifications |
| Health and finance integrations | No specialised clinical, financial-account or provider integrations | Service eligibility, authorised data providers and appropriate domain evaluation |
| Subscription benefits | Free local execution with supplied hardware and weights | OpenAI model access, hosted usage allowances, API credits, beta access and priority capacity are controlled by OpenAI |

## Streamlit delivery

The Streamlit entry point serves the workspace through a custom component. Real Chromium and Linux WebKit sessions opened it, loaded a GGUF, generated a chat answer, downloaded a Word document and restored a saved page after reload. Community Cloud publication and physical iPad acceptance are pending.

### Conversation-first interface

The Streamlit workspace opens on one composer. History, project switching, model setup and the tool picker open on demand. Work results can enter the current thread and indexed paper questions can be brought into the draft. The acceptance criteria are in [the design brief](DESIGN_BRIEF.md). Physical iPad and hosted rollout verification remain open.
