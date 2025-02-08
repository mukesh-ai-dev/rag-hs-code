import { WalletManager } from "../wallet/walletmanager.js";

const walletManager = new WalletManager(extensionId);
const isDetected = await walletManager.detectExtension();
console.log("extension id",extensionId,isDetected,sessionToken)
async function check() {
  if (isDetected) {
    chrome.runtime.sendMessage(
      extensionId,
      { action: "check_auth" },
      function (response) {
        if (chrome.runtime.lastError) {
          console.error("Error:", chrome.runtime.lastError.message);
          window.location.href = "/logout";
        } else if (response && response.success) {
          if (response.authToken) {
            if (response.authToken !== sessionToken) {
              window.location.href = "/logout";
            }
          } else {
            window.location.href = "/logout";
          }
        } else {
          window.location.href = "/logout";
        }
      }
    );
  } else {
    console.log("wallet not detected",isDetected)
    window.location.href = "/logout";
  }
}
window.onload = check
document.addEventListener("DOMContentLoaded", check);
