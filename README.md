# Al-ʿIlm

A private personal learning workspace for iPad and desktop. The default configuration has no paid API, account requirement or automatic model download. The acceptance record is in [IMPLEMENTATION.md](IMPLEMENTATION.md).

## Open the workspace

Run `python3 server.py` in the repository and open `http://127.0.0.1:8765` on that computer. Python 3.10+ suffices for the base workspace. Notes, recall cards, tasks, papers and conversations stay in that browser's storage. Use Settings to export a copy before clearing browser storage. Export contains the project's private content. Markdown and TXT workflows work without any model.

To connect an iPad to a computer on your own network, use a TLS certificate for the computer's private LAN IP that Safari already trusts. Run the command below with that address and your certificate paths. Open the printed HTTPS address in Safari and use the temporary login printed on the host. Keep the server running while using host features. The password changes on restart.

```sh
python3 server.py --ipad-host 192.168.1.10 --certificate cert.pem --private-key key.pem
```

## Optional local capabilities

| Capability | Prerequisite and use |
|---|---|
| Chat, research synthesis, rubric feedback, coding and scheduled cards | Run Ollama locally on port 11434 with a suitable already installed model. Routing selects among installed models by size and changes the output-token limit. Model ability and speed depend on hardware and weights. |
| Source research | Import your own text or explicitly search English Wikipedia. Only the entered search terms go to Wikipedia. Generated findings must attach an exact quote from the selected passages. The reader evaluates whether the quote supports the interpretation. |
| Past papers | Use papers you may process. Enter a paper code and year and pair it with its corresponding scheme. Paste text, import TXT or install Poppler's pdftotext for PDF import. Extraction covers up to 100 pages and 2 MB of extracted text. Check identifiers and topic suggestions. |
| Study worker | In Tasks, schedule cards from a snapshot of the project's notes. The personal host stores queued jobs in ~/.al-ilm/jobs.sqlite, clears input from the active record after processing and retains results until removal. Remove host jobs separately before deleting their browser tickets. The server must be running at execution time or afterwards. |
| Images | Pillow and Tesseract with English language data enable OCR. Vision conversations require an installed Ollama vision model. Optional image generation needs diffusers, PyTorch, transformers and an existing compatible Stable Diffusion directory supplied via ALILM_DIFFUSION_DIR, with safetensors and safety checker. |
| Voice | Microphone recording uses a secure browser context. Read-aloud requires a local English device voice. Host transcription needs ffmpeg, whisper-cli and an existing model path in ALILM_WHISPER_MODEL. |
| Analysis and app builder | Paste CSV for fixed column summaries in a worker. Create study cards, then use Artifacts to download a standalone HTML recall app. |
| Coding | Run the commands below in a checkout of this repository. Source and task go to the installed local model. The first command writes a reviewable patch. The second explicitly publishes the reviewed file change as a draft PR using the host's existing gh authorisation. GitHub workflows configured by repository owners may run on remote changes. |

```sh
python3 coding.py . README.md 'Clarify the startup instructions' > proposed.patch
git apply --stat proposed.patch
python3 publish_patch.py . README.md proposed.patch --approve-draft-pr
```

Use the selected local models and external integrations only where their licences and service eligibility permit. The app has no hosted inference fallback. A missing optional runtime leaves its feature unavailable.

## Test and benchmark

```sh
node --test academic.test.mjs
python3 -m unittest test_server test_media_coding test_jobs -v
node benchmark.mjs
python3 -m unittest test_ui -v
```

Python integration tests use Pillow, ReportLab, OpenSSL, Git, Node, Tesseract (English), DejaVu Sans and pdftotext. Browser tests use Python Playwright with Chromium installed. Set ALILM_CHROMIUM to use an existing Chromium executable. The browser suite includes persistence, retrieval, indexing, recall app export and viewport checks. Physical iPad Safari testing is outstanding.
