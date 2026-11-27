const healthPill = document.getElementById("health-pill");
const healthText = document.getElementById("health-text");
const refreshButton = document.getElementById("refresh-health");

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
