const healthPill = document.getElementById("health-pill");
const healthText = document.getElementById("health-text");
const refreshButton = document.getElementById("refresh-health");
const recordButton = document.getElementById("record-button");
const recordingState = document.getElementById("recording-state");
const recordingMessage = document.getElementById("recording-message");
const transcriptField = document.getElementById("transcript");
const languageSelect = document.getElementById("language");
const detectedLanguage = document.getElementById("detected-language");

let recorder = null;
let microphoneStream = null;
let recordedChunks = [];

function setRecordingState(label, message, kind = "pending") {
  recordingState.textContent = label;
  recordingState.className = `pill pill-${kind}`;
  recordingMessage.textContent = message;
  recordingMessage.className = `muted state-message${kind === "err" ? " error" : kind === "ok" ? " success" : ""}`;
}

function chooseRecordingType() {
  if (!window.MediaRecorder) return "";
  const candidates = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus", "audio/mp4"];
  return candidates.find((type) => MediaRecorder.isTypeSupported(type)) || "";
}

async function startRecording() {
  if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
    setRecordingState("Error", "This browser does not support audio recording. Type your transcript in the text area instead.", "err");
    return;
  }
  const mimeType = chooseRecordingType();
  if (!mimeType) {
    setRecordingState("Error", "This browser has no supported audio recording format. Type your transcript in the text area instead.", "err");
    return;
  }
  try {
    microphoneStream = await navigator.mediaDevices.getUserMedia({ audio: true });
  } catch (error) {
    const denied = error.name === "NotAllowedError" || error.name === "PermissionDeniedError";
    setRecordingState("Error", denied
      ? "Microphone permission was denied. Allow microphone access in your browser, or type your transcript below."
      : `Could not access the microphone (${error.message || error.name}). Type your transcript below instead.`, "err");
    return;
  }

  try {
    recordedChunks = [];
    recorder = new MediaRecorder(microphoneStream, { mimeType });
    recorder.addEventListener("dataavailable", (event) => {
      if (event.data?.size) recordedChunks.push(event.data);
    });
    recorder.addEventListener("stop", processRecording, { once: true });
    recorder.start();
    recordButton.textContent = "■ Stop recording";
    recordButton.setAttribute("aria-pressed", "true");
    recordingState.textContent = "Listening";
    recordingState.className = "pill pill-listening";
    recordingMessage.textContent = "Recording… Select Stop recording when you are done.";
    recordingMessage.className = "muted state-message";
  } catch (error) {
    stopMicrophone();
    setRecordingState("Error", `Recording could not start (${error.message}). Type your transcript below instead.`, "err");
  }
}

function stopMicrophone() {
  microphoneStream?.getTracks().forEach((track) => track.stop());
  microphoneStream = null;
}

function stopRecording() {
  if (recorder?.state === "recording") recorder.stop();
  stopMicrophone();
  recordButton.textContent = "🎙 Start recording";
  recordButton.setAttribute("aria-pressed", "false");
}

async function processRecording() {
  stopMicrophone();
  recordButton.disabled = true;
  recordButton.textContent = "Processing…";
  const mimeType = recorder?.mimeType || "";
  const blob = new Blob(recordedChunks, { type: mimeType });
  if (!blob.size) {
    setRecordingState("Error", "No audio was captured. Check your microphone and try again, or type your transcript below.", "err");
    finishProcessing();
    return;
  }
  if (!mimeType.startsWith("audio/") && !mimeType.startsWith("video/webm")) {
    setRecordingState("Error", "The recording format is unsupported. Try another browser or type your transcript below.", "err");
    finishProcessing();
    return;
  }
  setRecordingState("Processing", "Uploading audio to the local server and transcribing… The first run may download the speech model.", "pending");
  const extension = mimeType.includes("ogg") ? "ogg" : mimeType.includes("mp4") ? "mp4" : "webm";
  try {
    const contentType = mimeType.split(";", 1)[0] || (extension === "webm" ? "audio/webm" : `audio/${extension}`);
    const response = await fetch(`/api/transcribe?language=${encodeURIComponent(languageSelect.value)}`, {
      method: "POST",
      headers: { "Content-Type": contentType },
      body: blob,
    });
    const result = await response.json();
    if (!response.ok) {
      const detail = result.detail;
      throw new Error(typeof detail === "object" ? detail.message : detail || `HTTP ${response.status}`);
    }
    const languageNames = { te: "Telugu", en: "English", hi: "Hindi", ta: "Tamil", kn: "Kannada", ml: "Malayalam" };
    detectedLanguage.textContent = `Detected language: ${languageNames[result.language] || result.language || "Unknown"}`;
    if (!result.transcript) {
      setRecordingState("Success", "No speech was recognized. You can type or edit the transcript below.", "ok");
    } else {
      transcriptField.value = result.transcript;
      setRecordingState("Success", "Transcription complete. Review and edit the text below.", "ok");
    }
  } catch (error) {
    setRecordingState("Error", `${error.message} You can enter the transcript manually below.`, "err");
  } finally {
    finishProcessing();
  }
}

function finishProcessing() {
  recordButton.disabled = false;
  recordButton.textContent = "🎙 Start recording";
  recordButton.setAttribute("aria-pressed", "false");
}

recordButton.addEventListener("click", () => {
  if (recorder?.state === "recording") stopRecording();
  else startRecording();
});

async function checkHealth() {
  healthPill.className = "pill pill-pending";
  healthPill.textContent = "Checking";
  healthText.textContent = "Checking backend connection...";

  try {
    const response = await fetch("/health");
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    const data = await response.json();
    if (data.status === "ok") {
      healthPill.className = "pill pill-ok";
      healthPill.textContent = "Healthy";
      healthText.textContent = `${data.app} backend is online.`;
    } else {
      throw new Error("Unexpected health payload");
    }
  } catch (error) {
    healthPill.className = "pill pill-err";
    healthPill.textContent = "Offline";
    healthText.textContent = `Health check failed: ${error.message}`;
  }
}

refreshButton.addEventListener("click", checkHealth);
checkHealth();
