const fileInput = document.getElementById("audio-file");
const recordButton = document.getElementById("record-button");
const compareButton = document.getElementById("compare-button");
const captureStatus = document.getElementById("capture-status");
const comparisonStatus = document.getElementById("comparison-status");
const audioDetails = document.getElementById("audio-details");
const audioPlayer = document.getElementById("audio-player");
const pipelineDetails = document.getElementById("pipeline-details");
const whisperLanguage = document.getElementById("whisper-language");

let selectedAudio = null;
let selectedMimeType = "";
let currentObjectUrl = null;
let stream = null;
let recorder = null;
let chunks = [];

function setCapture(label, kind = "pending") {
  captureStatus.textContent = label;
  captureStatus.className = `pill pill-${kind}`;
}

function inferAudioMimeType(name) {
  const extension = name.toLowerCase().split(".").pop();
  return ({ webm: "audio/webm", ogg: "audio/ogg", wav: "audio/wav", mp3: "audio/mpeg", m4a: "audio/mp4", mp4: "audio/mp4", aac: "audio/aac", flac: "audio/flac" })[extension] || "";
}

function setSelectedAudio(blob, sourceName, fallbackType = "") {
  selectedAudio = blob;
  selectedMimeType = blob.type.split(";", 1)[0] || fallbackType;
  compareButton.disabled = !blob?.size;
  if (currentObjectUrl) URL.revokeObjectURL(currentObjectUrl);
  currentObjectUrl = URL.createObjectURL(blob);
  audioPlayer.src = currentObjectUrl;
  audioPlayer.hidden = false;
  audioDetails.textContent = `${sourceName} · ${blob.type || "unknown audio type"} · ${blob.size.toLocaleString()} bytes`;
  setCapture("Audio ready", "ok");
  comparisonStatus.textContent = "Listen to the sample, enter an optional reference transcript, then compare.";
}

fileInput.addEventListener("change", () => {
  const file = fileInput.files?.[0];
  if (file) setSelectedAudio(file, file.name, inferAudioMimeType(file.name));
});

function supportedRecordingType() {
  if (!window.MediaRecorder) return "";
  return ["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus", "audio/mp4"]
    .find((type) => MediaRecorder.isTypeSupported(type)) || "";
}

function stopTracks() {
  stream?.getTracks().forEach((track) => track.stop());
  stream = null;
}

async function startRecording() {
  if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
    setCapture("Recording unsupported", "err");
    comparisonStatus.textContent = "This browser cannot record audio here. Choose an existing audio file instead.";
    return;
  }
  const mimeType = supportedRecordingType();
  if (!mimeType) {
    setCapture("Format unsupported", "err");
    comparisonStatus.textContent = "This browser has no supported MediaRecorder format. Choose an audio file instead.";
    return;
  }
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    chunks = [];
    recorder = new MediaRecorder(stream, { mimeType });
    recorder.addEventListener("dataavailable", (event) => {
      if (event.data?.size) chunks.push(event.data);
    });
    recorder.addEventListener("stop", () => {
      stopTracks();
      const blob = new Blob(chunks, { type: recorder.mimeType || mimeType });
      if (!blob.size) {
        setCapture("No audio", "err");
        comparisonStatus.textContent = "No audio was captured. Try again or choose an audio file.";
      } else {
        setSelectedAudio(blob, "Microphone recording");
      }
      recordButton.textContent = "🎙 Record";
    }, { once: true });
    recorder.start();
    recordButton.textContent = "■ Stop recording";
    setCapture("Recording", "listening");
    comparisonStatus.textContent = "Recording… Select Stop recording when you are done.";
  } catch (error) {
    stopTracks();
    setCapture("Microphone error", "err");
    comparisonStatus.textContent = `${error.name}: ${error.message}. Choose an audio file or use manual reference entry.`;
  }
}

recordButton.addEventListener("click", () => {
  if (recorder?.state === "recording") {
    recorder.stop();
    stopTracks();
    return;
  }
  startRecording();
});

function showResult(prefix, result, settings) {
  document.getElementById(`${prefix}-model`).textContent = `Model: ${result.model || "—"}`;
  document.getElementById(`${prefix}-language`).textContent = `Language: ${result.language || "—"}`;
  document.getElementById(`${prefix}-settings`).textContent = `Settings: ${settings}`;
  const transcript = document.getElementById(`${prefix}-transcript`);
  const error = document.getElementById(`${prefix}-error`);
  transcript.value = result.transcript || "";
  error.hidden = !result.error;
  error.textContent = result.error ? `Exact model error: ${result.error}` : "";
}

compareButton.addEventListener("click", async () => {
  if (!selectedAudio) return;
  compareButton.disabled = true;
  recordButton.disabled = true;
  comparisonStatus.textContent = "Running both local models on the same audio. First model loads can take time.";
  const mimeType = selectedMimeType || "application/octet-stream";
  try {
    const response = await fetch(`/api/asr/compare?language=${encodeURIComponent(whisperLanguage.value)}`, {
      method: "POST",
      headers: { "Content-Type": mimeType },
      body: selectedAudio,
    });
    const result = await response.json();
    if (!response.ok) {
      const detail = result.detail;
      throw new Error(typeof detail === "object" ? detail.message : detail || `HTTP ${response.status}`);
    }
    const whisperSettings = `task=transcribe, beam_size=1, language=${whisperLanguage.value}`;
    showResult("whisper", result.whisper, whisperSettings);
    showResult("indic", result.indicconformer, "CTC decoder, language_id=te, input=16 kHz mono WAV");
    const conversion = result.audio.indicconformer_conversion;
    pipelineDetails.textContent = conversion
      ? `Uploaded ${result.audio.mime_type} (${result.audio.bytes.toLocaleString()} bytes). Decoded input: ${conversion.input_sample_rate_hz} Hz, ${conversion.input_channels} channel(s). IndicConformer WAV: ${conversion.output_sample_rate_hz} Hz, ${conversion.output_channels} channel, ${conversion.duration_seconds}s, peak ${conversion.peak_percent}%, RMS ${conversion.rms_percent}%. Full audio duration is retained; no loudness normalization is applied.`
      : `Uploaded ${result.audio.mime_type} (${result.audio.bytes.toLocaleString()} bytes). IndicConformer conversion did not complete; see its exact model error.`;
    comparisonStatus.textContent = "Comparison complete. Listen again and compare both outputs with the reference transcript.";
  } catch (error) {
    comparisonStatus.textContent = `Comparison request failed: ${error.message}`;
  } finally {
    compareButton.disabled = !selectedAudio;
    recordButton.disabled = false;
  }
});
