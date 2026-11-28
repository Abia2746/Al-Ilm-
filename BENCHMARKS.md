# Al-ʿIlm test and benchmark record

Measured on 28 November 2026 in a Linux CPU environment. The private app has no hosted inference fallback. These results apply to the indicated workloads and models. No frontier-model comparison, physical iPad test or independent examiner study was performed.

## Functional checks

| Suite | Observed result |
|---|---|
| JavaScript unit and regression suite | 33 passed. Includes PDF layout identifiers, scheme joins, source validation, DOI/title comparison, study intervals, histogram totals, recurring tasks, backup import and permission scopes. |
| Python core integration suite | 31 passed. Includes Word, slide and spreadsheet round trips, measured-model selection, syntax repair, real PDF extraction and scanned-page OCR, HTTPS authentication, host/origin checks, queue recovery, Git patch validation and exact arithmetic. |
| Browser workflows | 25 scenarios passed in Chromium and 24 in Linux WebKit (one camera test skipped), including separate filtered question and answer downloads, native math elements and quartile export. Includes chat follow-up, project isolation, opt-in memory, restored backups, artifact downloads, CSV worker, reading permissions, persistent notes after the host is shut down and responsive widths from 390 to 1024 CSS pixels. |
| Host text-model integrations | Eight passed using Qwen2.5-1.5B-Instruct Q4_K_M. Exercised chat through the browser, research citation attachment, examiner feedback, app specification generation, scheduled recall-card generation, an ordered study-diagram draft and model-generated Git patches against one file and two coordinated files. |
| On-device inference | Chromium and WebKit loaded SmolLM2-360M-Instruct Q4_K_M from a selected file and generated the answer locally. Request inspection checked zero POST requests and no external HTTP origins. WebKit uses a separately bundled, same-origin compatibility runtime. |
| Vision and conversation | SmolVLM-256M identified the colour of a red circle and correctly answered the follow-up asking for its shape. Two turns from one simple generated image provide a functional check only. |
| Speech | The English tiny model transcribed a synthetic sentence exactly with two of three tested Flite voices. The third voice was poorly recognised. A separate human-read benchmark is below. |
| Research providers | A live Wikipedia search returned four extracts with permanent revision links. A live bibliographic search returned four DOI-linked abstracts for “testing effect retrieval practice”. A live Crossref lookup resolved the registered title and year of DOI 10.1037/h0043158. These checks establish retrieval/provenance. A citation’s support for a particular interpretation needs separate evaluation. |

## Research and media workflows

A live research brief on retrieval practice queried English Wikipedia and Crossref. It found eight sources; seven supplied a matching passage. Qwen2.5-1.5B produced two findings that resolved to the selected passages. The exported report contained 8,465 characters. This measures retrieval, linkage and export, not independent factual accuracy.

Headless Chromium captured a simulated camera frame, stopped its track and delivered a JPEG to the vision endpoint fixture. The Linux WebKit canvas-stream fixture produced no preview frames; its happy-path camera test is skipped. Permission denial and continued availability of file uploads passed in both engines. Both engines downloaded and decoded a rendered 920-pixel-wide process diagram. The diagram generator and photographic diffusion adapter are separate.

## Image-generation result

Stable Diffusion 1.5 was exercised with real local safetensors weights and its safety checker. Earlier 512-pixel and full-pipeline CPU runs were killed. After separating loading stages and using FP16 weights, a 256-pixel, eight-step preview still exceeded a 300-second test limit. No successful generated image was verified. The app labels generation experimental and isolates it in a time-limited child process. OCR and visual conversations have separate passing tests.

## Text-model benchmark

Six short prompts cover addition, factual recall, decimal comparison, a word problem, extraction from a provided note and alphabetical ordering. Exact match ignores case, trailing full stops and redundant whitespace. An answer with correct reasoning but additional words can fail. Runs include model startup and warm filesystem caches.

| Runtime | Exact matches | Median wall time |
|---|---:|---:|
| SmolLM2-360M-Instruct Q4_K_M, model only | 2/6 | 1.85 s |
| Qwen2.5-1.5B-Instruct Q4_K_M, model only | 5/6 | 3.83 s |
| Qwen2.5-1.5B-Instruct Q4_K_M plus the app's deterministic arithmetic route | 6/6 | 3.82 s |

The smaller model gave the wrong decimal comparison and counter total. Qwen selected the correct larger decimal but added explanatory text. These prompts were available during development. They do not establish broad academic reasoning quality.

Model file SHA-256 digests from the measured run:

- SmolLM2: `2fa3f013dcdd7b99f9b237717fa0b12d75bbb89984cc1274be1471a465bac9c2`
- Qwen2.5: `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e`

## Additional reasoning and routing benchmark

Six authored prompts in `benchmark_review.py` test logical entailment, ordering, a word problem, decimal sorting and identification of an experimental variable. Exact scoring requires the requested short answer. Both models used 1,024-token host contexts. Each time includes starting the local runtime. These are development probes, not an independent or blinded model evaluation.

| Local GGUF model | High, exact | High median | Extra High, exact | Extra High median |
|---|---:|---:|---:|---:|
| Qwen2.5-1.5B-Instruct Q4_K_M | 2/6 | 4.12 s | 2/6 | 5.50 s |
| Qwen3-4B-Instruct-2507 Q4_K_M | 5/6 | 8.29 s | 6/6 | 9.79 s |

The 4B model's first pass on the library seating problem contained the correct calculation but included extra prose. Two-pass review returned the requested number alone. The smaller model repeatedly named the wrong person on the pen question. Results therefore reflect both reasoning and format adherence.

The 4B results came from completed per-mode runs. Several other attempts were killed by the execution environment, including during overlapping workloads. The 4B file is 2,497,281,120 bytes; its SHA-256 is `3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597`. It was tested on the host CPU, not on an iPad. No weights are bundled or downloaded by the app. [Tested quantisation and revision](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/tree/a06e946bb6b655725eafa393f4a9745d460374c9)

A local routing profile constructed from these measurements selected the 4B model for both higher budgets. Through the normal host generator, a High-budget question about the capital of Italy returned “Rome” and identified the selected 4B model. When more than one weight file is configured, ordinary host chat can retry with the smallest installed model after an inference failure. A streamed answer only retries before any output has reached the user. Explicit model requests and constrained generation retain their selected model.

## Past-paper benchmark

The 16-question regression paper produced 16 correct question extractions, mark values and shuffled scheme joins. Topic classification improved from 13/16 to 16/16 after expanding the taxonomy using these examples. One measured 100-run loop on the final taxonomy gave a median of 0.48 ms and a 95th percentile of 0.72 ms for indexing the prepared text. PDF extraction, OCR and rendering are excluded.

The interactive quiz recognised and keyed all 87 published multiple-choice entries across the two MIT papers described below.

An additional set of 18 authored prompts across Psychology, Sociology and Law produced **14 correct topics, four abstentions and zero wrong assignments**. Both sets are synthetic. An independent authorised corpus with human-labelled topics, scheme links and ambiguous items is still needed. Generated text-layer and image-only PDF files exercise the extraction code separately.

### Published psychology exam PDFs

Al-ʿIlm imported the two question PDFs and matching solution PDFs from MIT OpenCourseWare's *9.00SC Introduction to Psychology*, Fall 2011. The earlier parser produced 118 candidate questions across the two papers. Number-led continuation lines and running headers inflated that count.

| Paper | Indexed questions | Correct MC question ID and option | Additional automatic matches |
|---|---:|---:|---:|
| Exam 1 | 53 | 46/46 | 0 |
| Exam 2 | 52 | 41/41 | 0 |

The production importer reads positioned coloured labels through Poppler. The benchmark reads blue glyph spans through a separate PyMuPDF implementation and compares the expected letter and sequential question ID. It tests a specific solution format. The 18 short-answer prompts have no automatic match in this mode. These papers supply no AQA topic labels or examiner judgements. The two papers informed development, so their scores measure regression performance.

Download each exam and its solutions from the course and run `python3 benchmark_exam_pdf.py question.pdf solution.pdf` with Poppler and PyMuPDF installed. The repository contains the benchmark code. The exam materials are available from [MIT OCW Exam 1](https://ocw.mit.edu/courses/9-00sc-introduction-to-psychology-fall-2011/pages/exam-1/) and [MIT OCW Exam 2](https://ocw.mit.edu/courses/9-00sc-introduction-to-psychology-fall-2011/pages/exam-2/) under the [OCW terms](https://ocw.mit.edu/pages/privacy-and-terms-of-use/).

## Speech benchmark

The first five validation rows in the public LibriSpeech dummy clean subset were converted to WebM/Opus, passed through the same host transcription function as browser recordings and compared with the supplied transcripts. With faster-whisper tiny.en, there were **14 word edits across 151 reference words**, a **9.27% word-error rate**, in 6.72 seconds for the five clips. Eleven edits came from the fifth clip. This tiny, single-reader sample does not measure classroom noise, iPad microphones or other accents.

## Reproduce optional integrations

Use local weights and prepare the optional runtimes as described in README.md. The speech corpus and model files are separate from the repository.

```sh
ALILM_GGUF=/path/to/model.gguf python3 benchmark_model.py
ALILM_GGUF=/path/to/model.gguf python3 benchmark_model.py --routed
ALILM_GGUF=/path/to/model.gguf python3 -m unittest test_live_model -v
ALILM_DEVICE_GGUF=/path/to/model.gguf python3 -m unittest test_device -v
ALILM_BROWSER=webkit ALILM_DEVICE_GGUF=/path/to/model.gguf python3 -m unittest test_device -v
ALILM_WHISPER_MODEL=/path/to/whisper python3 -m unittest test_live_speech -v
ALILM_WHISPER_MODEL=/path/to/whisper python3 benchmark_speech.py /path/to/validation.parquet
ALILM_VISION_DIR=/path/to/vision-model python3 -m unittest test_live_vision -v
ALILM_DIFFUSION_DIR=/path/to/stable-diffusion python3 -m unittest test_live_image -v
```

The speech benchmark additionally requires pyarrow. For the measured vision test, the CPU stack used Transformers 4.57.6 with compatible torchvision, processor/tokenizer files and safetensors weights. Browser automation used Chromium and Linux WebKit 26.5. Host chip, browser version, available RAM and context length affect latency.

## Remaining release evidence

The local GitHub publishing adapter was exercised against a test Git repository and a fixture remote client. Actual commits to Al-ʿIlm during development used the GitHub connector. An authenticated run from the product and the optional no-network Docker test runner remain unverified. AQA feedback has no teacher-calibrated grading accuracy. Physical iPad microphone, Safari memory pressure, share sheets, and unattended device notifications remain unverified.
