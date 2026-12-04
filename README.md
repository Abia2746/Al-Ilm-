# Al-ʿIlm

Al-ʿIlm is a private, iPad-first study and AI workspace. The default setup has no paid API, subscription, account requirement or automatic model download. Project data lives in the browser. The personal host is optional for a prepared static workspace and required for PDF/OCR, heavy models, GitHub operations and scheduled background work.

[Implementation checklist](IMPLEMENTATION.md) · [Measured performance](BENCHMARKS.md) · [Product specification](SPECIFICATION.md)

## Streamlit edition

The real app entry point is `streamlit_app.py`. Install the packages in `requirements.txt` and the system tools in `packages.txt`, then run `streamlit run streamlit_app.py`. This opens the same project workspace in Streamlit, including Chat, Past papers, Notebook, Artifacts and Settings.

Work assembles a source packet from your project, optional notebook memory, matching practice questions and optional public search. The finished page and stage checkpoints persist on this device. A closed tab resumes when reopened and explicitly continued. Chat uses a browser model. **Load free chat model** downloads a 271 MB GGUF from Hugging Face on request. Alternatively, select a local GGUF in Settings. The Streamlit process prepares the pinned browser runtime from integrity-checked npm archives on first use. PDF extraction, OCR and Office conversion send selected material to the server only after confirmation. Project data uses browser storage. Heavy vision, diffusion, GitHub automation, host-side scheduling and speech recognition require the separate personal-host edition.

For an eligible Community Cloud operator, the repository is `Abia2746/Al-Ilm-`, branch `main`, entry point `streamlit_app.py`. Use the private app setting for this personal workspace. Community Cloud's hosting terms and the open-source software have different conditions. No hosted deployment is implied by this entry point. [Streamlit Community Cloud terms](https://streamlit.io/terms-of-use) · [Deployment documentation](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)

To build a downloadable single-file study workspace, run `python3 portable_workspace.py Al-Ilm.html --esbuild /path/to/esbuild` (tested with esbuild 0.25.12). It opens on Work and includes the browser-based study, writing and data tools. Chat inference, PDF conversion and Office downloads use the full editions.

## Run on a computer

From this repository, run `python3 server.py` and open `http://127.0.0.1:8765`. Python 3.10+ is sufficient for the base workspace. Notes, active recall, text indexing, source retrieval, CSV analysis, artifact creation, backup and restore work without model weights.

For iPad access over your own network, use a certificate for the host's private LAN IP that Safari already trusts. Run the following with your address and certificate paths. Open the printed HTTPS address in Safari and enter the temporary session login displayed on the host. The password changes on restart.

```sh
python3 server.py --ipad-host 192.168.1.10 --certificate cert.pem --private-key key.pem
```

## Run chat directly on iPad

Prepare the browser runtime once on the host or before serving the static files. The tested runtime is wllama 4.0.0. It serves JavaScript and WebAssembly from the same origin as the app.

```sh
npm install --no-save @wllama/wllama@4.0.0 @wllama/wllama-compat@4.0.0
npm run prepare:device
```

In **Settings → On-device chat**, choose a compatible GGUF model from Files and press **Load device model**. Model weights and messages remain in the browser. Re-select the model when opening a fresh tab. Available RAM limits model size. **Enable offline workspace** caches the app files. Load the device model while connected once to cache the optional runtime. Host features require the computer connection.

## Run larger models on the personal host

Run Ollama with already installed local models on localhost port 11434, or install the optional native GGUF runtime and supply your own files. To prepare both browser and host runtimes together:

```sh
npm install --no-save @wllama/wllama@4.0.0 @wllama/wllama-compat@4.0.0 node-llama-cpp@3.22.4
npm run prepare:device
ALILM_GGUF=/path/to/text-model.gguf python3 server.py
```

On Unix, separate multiple GGUF paths with a colon. Auto mode selects a budget from the request and conversation. The host picks an installed model by file size and budget. Supported arithmetic includes exact division, percentages of quantities and percentage changes from positive starting values. Repeating decimals are displayed as reduced fractions. The model name or calculator label appears with the answer. GGUF chat streams tokens with a stop control. Coverage and speed depend on the model and hardware.

## Study and research

- **Past papers** accepts authorised text, TXT, and PDFs. Select the subject, identify the paper and year, and supply its corresponding mark scheme. Poppler provides pdfinfo, pdftotext and pdftoppm. English OCR additionally needs Pillow and Tesseract English data. Choose the first page for text extraction (up to 100 pages) or OCR (up to five). Inspect the imported text before indexing. For solutions where the correct multiple-choice option label is printed in blue, select **Blue multiple-choice answer labels** in the scheme importer (also requires pdftohtml). Combine topic, exact marks, year and attempt filters, then download a practice paper and its separate self-mark sheet. Both preserve original question references. Correct uncertain topics, save answers and add matched questions to recall.
- **Source research** ranks lines from your own documents using BM25 and collapses duplicate text while preserving original line references. Choose Wikipedia or Crossref to send an explicit public search. Crossref returns scholarly abstracts with DOI links. Save individual abstracts to search and cite their text in the project. Saved extracts retain their revision links. Verify a DOI against its Crossref registration and compare the title before exporting a citation. A local model can generate interpretations with source IDs. The app attaches the original passage and checks the quote against the selected text. Factual entailment and examiner grading still require independent judgement.
- **Active recall** schedules the next review from your self-assessment. The opt-in study coach prioritises due cards with repeated misses. Project notes enter chat when you select **Include notes with this message**.
- **Tasks** supports one-time, daily and weekly reminders, ICS export and host-side scheduled card generation. The host keeps queued note snapshots in `~/.al-ilm/jobs.sqlite`, clears the active input after processing, and retains results until removal. Remove host jobs before deleting their browser tickets. The host must run at the due time or afterwards. Browser reminders appear while the workspace is open.
- **Settings** exports workspace JSON and restores a backup as additional projects. An export can include private notes, conversations and host job tickets. Browser storage is scoped to the app address.

The subject labels follow AQA's specification overviews. Al-ʿIlm's keyword lists and benchmark questions are independently authored. [Psychology](https://www.aqa.org.uk/subjects/psychology/a-level/psychology-7182/specification/specification-at-a-glance) · [Sociology](https://www.aqa.org.uk/subjects/sociology/a-level/sociology-7192/specification/specification-at-a-glance) · [Law](https://www.aqa.org.uk/subjects/law/a-level/law-7162/specification/specification-at-a-glance)

## Media, coding and analysis

| Feature | Local prerequisites and scope |
|---|---|
| Voice | Record and replay in a secure browser context. Read-aloud uses a local English device voice. Transcription uses ffmpeg and ALILM_WHISPER_MODEL pointing either to a whisper.cpp file with whisper-cli installed, or to a faster-whisper model directory with its Python package installed. |
| Image conversations | Pillow and an installed Ollama vision model, or ALILM_VISION_DIR pointing to a compatible local Transformers vision-language model. CPU inference was exercised with SmolVLM-256M and Transformers 4.57.6. |
| Image generation | ALILM_DIFFUSION_DIR pointing to a compatible Stable Diffusion 1.x directory with safetensors, a PNDM-compatible scheduler and its safety checker. Requires PyTorch, diffusers, transformers, Pillow and sufficient host RAM. Generation runs in a separate process. See the measured status before relying on this feature. |
| Coding | Set ALILM_CHECKOUT to the root of a checkout of Abia2746/Al-Ilm-. Select one to six tracked source files. Local inference prepares a coordinated patch for review and download. The publishing adapter stages the changed files in one Git tree and commit. Publishing requires separate approval in the UI and an authorised GitHub CLI. A draft PR can trigger workflows configured in that repository. |
| Patch testing | Optional Docker runner requires an existing local Node image with sh, tar and timeout. Set ALILM_TEST_IMAGE to its local sha256 image ID. The runner checks the patch, tests a committed-source snapshot under resource limits and disables container networking. It never pulls an image. |
| Reading pane | Open a document and grant individual in-app reading actions. A sandboxed frame can expose headings, disclose answers and scroll. Revoking the session removes the frame. |
| Analysis and artifacts | A Web Worker parses bounded CSV files, summarises numeric columns, counts missing values and computes medians, interpolated quartiles and histograms. Save JSON results, Markdown documents, standalone interactive recall apps and model-designed checklist/reference apps. |

The coding tools can also be invoked from the checkout:

```sh
python3 coding.py . README.md 'Clarify the startup instructions' > proposed.patch
git apply --stat proposed.patch
python3 publish_patch.py . README.md proposed.patch --approve-draft-pr
```

Use models and external integrations under their applicable licences and account eligibility. Optional runtimes and model weights are supplied separately. The app has no hosted inference fallback.

## New workspace workflows

- In Chat, attach a TXT, PDF, Word, PowerPoint or Excel file and inspect the excerpt before sending. Select **Find relevant past messages** to include material from earlier conversations in this project. Expand the source disclosure on your sent message to see the excerpts used.
- Choose **Branch from this reply** to keep the original conversation and continue from that point. **Save as editable page** opens a copy in Artifacts. Project pages autosave locally. Save snapshots under **Saved versions**; the latest 20 snapshots are retained per page.
- In Artifacts, export Word documents, PowerPoint slides or Excel workbooks. Markdown headings begin slide sections and CSV input supplies spreadsheet cells. To enable Office reading and writing, install `python-docx==1.2.0 python-pptx==1.0.2 openpyxl==3.1.5` on the personal host with pip. Spreadsheets preserve formula-like input as literal text when exporting.
- In Source research, **Research brief** sends only the entered question to Wikipedia and Crossref. Review the source passages, optionally request a local interpretation, then download the report or open it as a project page.
- In Past papers, filter the index and use **Quiz matching multiple-choice questions** for a scored session. An explicit single-letter key and a complete ordered option list are required. Questions missed in previous sessions come first. Written answers are preserved.
- In Voice, transcribe a clip or enter a transcript, then choose **Ask using transcript**. Replies join the project conversation. Device speech is optional. In Images, **Use camera frame** stops the camera after capturing one still. Select **Study flow diagram** to draw and export a PNG from your own stages or a local model's draft.
- In Settings, add a named project skill. Select it in Chat to include your instructions on each turn. Guided study and essay feedback also ship with the workspace.
- For host GGUF models, Extra High reviews a first draft before returning the answer. Set `ALILM_CONTEXT_TOKENS` to an integer from 1024 to 32768 to request a different context window; model training limits, available RAM and runtime support apply. The default is 2048.
- With one or more distinctly named local models in `ALILM_GGUF`, run `python3 benchmark_review.py --profile routing.json`. Set `ALILM_ROUTING_PROFILE` to that file when starting the host. High and Extra High prefer the highest exact score for that mode and use median latency to break ties. Stale or incomplete measurements revert to size-based routing. If an ordinary host chat fails before output, it can retry with a smaller installed model.

## Verify

```sh
node --test academic.test.mjs
python3 -m unittest test_server test_media_coding test_jobs test_routing test_office -v
node benchmark.mjs
python3 -m unittest test_ui -v
ALILM_BROWSER=webkit python3 -m unittest test_ui -v
```

Python integration tests use Pillow, ReportLab, OpenSSL, Git, Node, Tesseract English data, DejaVu Sans and Poppler. Browser tests require Playwright Python and its installed browsers. ALILM_CHROMIUM can point to an existing Chromium executable. The optional live tests and benchmark commands are listed in [BENCHMARKS.md](BENCHMARKS.md).

## Optional GitHub account connection (Streamlit)

Register a GitHub App with Metadata read, Contents read/write, and Pull requests read/write. Install only on authorized repositories. For the ordinary browser-based Connect flow, configure the callback URL exactly as https://a7vcyqu5e8jcyt9hzvpwtm.streamlit.app/ and set ALILM_GITHUB_APP_CLIENT_ID and ALILM_GITHUB_APP_CLIENT_SECRET in the deployment environment. Enable expiring user tokens. The secret is server-only; never place it in chat or commit it to source. Device Flow (if enabled) remains a fallback when only the client ID is configured. The operator must complete registration; code alone cannot register an app.

Users open GitHub in the toolbar, choose Connect, approve on GitHub, then return to the originating tab. The original tab automatically polls and loads public writable repositories granted through actual GitHub App installations. Users choose one repository, then approve each reviewed source diff separately. Use the official GitHub installation settings to change repository access.

The browser callback uses a short-lived random state, PKCE, one-time in-process handoff, and session-bound token exchange. Keep the original tab open; a process restart or callback on a different worker requires restarting the authorization. This is a single-process Streamlit prototype, not durable multi-instance OAuth infrastructure.

Publishing is limited to one existing public text file under 100 kB per reviewed change. The server verifies the pinned default branch and creates a separate review branch and draft PR. It never merges to main. Private repos, multi-file changes and autonomous behavioral testing are not enabled by this connector. Tokens remain in session state for at most eight hours. Disconnect locally and revoke access on GitHub if needed. A real app registration and end-to-end authorization test are required before production use.

## Engineering Principles

Al-Ilm prioritises accurate reasoning, reviewed changes, independent testing and secure, user-authorised integrations.
