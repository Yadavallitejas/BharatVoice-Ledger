# BharatVoice Ledger

A 100% free, local-first shopkeeper voice ledger MVP (FastAPI + vanilla HTML/CSS/JS).

> **Current Status (Milestone 2):** Browser audio capture and editable local speech-to-text are available. The SQLite ledger is not part of this milestone.

## Prerequisites (Windows)

- **Python 3.11+** (via `py` launcher or `python` on PATH)
- **Docker Desktop for Windows** (for Docker Compose judging)
- No `.env` file, API keys, or paid services are required.
- On the first transcription, faster-whisper downloads its model from the internet. After download, inference runs locally on the server using CPU.
- The default model is `small` (multilingual). Set `WHISPER_MODEL` to another faster-whisper model name to change it. English-only names ending in `.en` are automatically mapped to their multilingual counterpart.

## Run with Docker Compose (Recommended for Judging)

Make sure Docker Desktop is running, then from the project root in PowerShell:

```powershell
docker compose up --build
```

Verify the app:
- Home screen: http://localhost:8000/
- Health endpoint: http://localhost:8000/health

Stop the container:

```powershell
docker compose down
```

The default Compose image stays lightweight and does not include PyTorch/NeMo. To run the developer comparison screen with Model B in Docker, build the optional CPU ASR image instead:

```powershell
docker compose -f docker-compose.yml -f docker-compose.asr.yml up --build
```

This image installs CPU-only PyTorch and AI4Bharat NeMo from its `nemo-v2` branch. It pins PyTorch Lightning to 2.6.1 because release 2.6.4 removed `NeptuneLogger`, which the NeMo fork imports. It also pins PyArrow to 20.0.0 because NeMo currently installs an older Hugging Face `datasets` release that still uses `PyExtensionType`, removed in PyArrow 21. The build needs internet and several gigabytes of image space. Your already-downloaded local checkpoint is mounted from `./models`; inference itself stays inside the container and does not need a Hugging Face token. Then open http://localhost:8000/dev/asr-compare. Stop it with the same Compose files plus `down`:

```powershell
docker compose -f docker-compose.yml -f docker-compose.asr.yml down
```

## Run Locally on Windows (PowerShell)

1. Create and activate a virtual environment:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

2. Install dependencies:

```powershell
pip install -r requirements.txt
```

3. Start the FastAPI server:

```powershell
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

4. Verify in your browser or PowerShell:
- Home screen: http://127.0.0.1:8000/
- Health check:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

Open the home screen, allow microphone access, record a short note, and stop the recording to transcribe it. The transcript can be edited or entered manually. Microphone access requires a secure browser context (localhost is allowed).

To select a different model locally, set the environment variable before starting Uvicorn, for example:

```powershell
$env:WHISPER_MODEL = "small"
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

## Speech Recognition Test Plan

Use the home page at `http://127.0.0.1:8000/`. The first transcription needs internet to download the model; later inference runs locally. In the Speech language selector, choose automatic detection or Telugu. The detected language appears below the selector after transcription.

1. **English speech:** choose **Detect automatically**, record a short English phrase, and check that the transcript is readable and detected language is English (`en`).
2. **Telugu speech:** choose **Telugu**, record a short Telugu phrase, and check the Telugu transcript and detected language (`te`).
3. **Telugu-English mixed speech:** choose **Detect automatically**, record a sentence that naturally mixes Telugu and English, and review the transcript and detected language. Whisper reports one language label for the clip even when the utterance is mixed.
4. **Manual fallback:** type a sentence directly into the Transcript box; it remains editable without recording or transcription.

These are manual checks. The comparison page runs each uploaded byte stream through both backends in one request, retains the browser audio for playback, and has an optional reference transcript field. Keep a local copy of each sample and replay the same file for repeatable comparisons. No output is auto-corrected or translated by this app.

## Developer ASR Comparison

The optional page is `/dev/asr-compare`; it is available on localhost by default, and non-local access requires `ASR_COMPARE_ENABLED=true`. Model A is the configured multilingual faster-whisper checkpoint (`WHISPER_MODEL`, default `small`), with `task=transcribe`, `beam_size=1`, and automatic language detection unless you select Telugu or English. Model B is AI4Bharat's Telugu-only `ai4bharat/indicconformer_stt_te_hybrid_ctc_rnnt_large`; it runs CTC with `language_id=te`. Both models run locally and receive the same selected recording. Model B receives a decoded, full-duration, mono 16 kHz PCM WAV conversion; the comparison page reports source/output sample rate, channel count, duration, peak and RMS levels. It does not apply gain normalization.

The [official model card](https://huggingface.co/ai4bharat/indicconformer_stt_te_hybrid_ctc_rnnt_large) lists an MIT license and 120M-parameter encoder. Its Hugging Face repository is gated: a Hugging Face user must sign in and accept the repository's access conditions before downloading the checkpoint. To avoid an API key in the app, download the `.nemo` file in the browser after access is granted and put it at `models/indicconformer_stt_te_hybrid_rnnt_large.nemo` (or configure `INDICCONFORMER_CHECKPOINT`). The app reads this local file and does not use Hugging Face authentication during inference.

AI4Bharat's model card recommends its NeMo fork (`nemo-v2`) and shows `ASRModel.from_pretrained()` loading. The project uses the NeMo local-checkpoint `ASRModel.restore_from()` equivalent so the gated weights are loaded from disk. AI4Bharat's NeMo instructions recommend WSL for Windows; keep this optional environment separate from the regular app environment. In WSL, install the ASR runtime with the model authors' fork:

```bash
sudo apt-get update
sudo apt-get install -y ffmpeg libsndfile1
conda create -n bharatvoice-asr python=3.10 -y
conda activate bharatvoice-asr
pip install torch torchvision torchaudio
git clone https://github.com/AI4Bharat/NeMo.git
cd NeMo
git checkout nemo-v2
bash reinstall.sh
pip install "pytorch-lightning==2.6.1" "pyarrow==20.0.0"
cd "/path/to/voice ledge"
pip install -r requirements.txt
```

Download the gated `.nemo` checkpoint using a browser, then from that same WSL environment start the comparison-enabled app:

```bash
export ASR_COMPARE_ENABLED=true
export INDICCONFORMER_CHECKPOINT="/path/to/voice ledge/models/indicconformer_stt_te_hybrid_rnnt_large.nemo"
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Open `http://localhost:8000/dev/asr-compare`. For each case below, record or choose one audio file, listen to it, enter what you actually said in the reference field, and click **Compare both models**. Save those audio files locally and reuse the same file to compare again after any model/configuration change.

1. Pure Telugu speech.
2. Telugu-English mixed speech.
3. English speech.
4. Telugu speech with customer names and amounts.
5. Longer natural sentences.

IndicConformer is Telugu-specific, so English-only audio is a coverage check rather than a like-for-like target task. The comparison UI displays that model's fixed Telugu target and does not report a detected language for it. No accuracy ranking is claimed until these real audio samples have been listened to and reviewed.

## Run Tests

With the virtual environment activated:

```powershell
pytest
```
