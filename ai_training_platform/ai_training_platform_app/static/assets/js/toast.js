// Toast notification functions
const toast = document.querySelector("#toast");
const toastTimer = document.querySelector("#timer");
const closeToastBtn = document.querySelector("#toast-close");
let countdown;

// Function to close the toast
export const closeToast = () => {
  toast.style.animation = "close 0.3s cubic-bezier(.87,-1,.57,.97) forwards";
  toastTimer.classList.remove("timer-animation");
  clearTimeout(countdown);
  setTimeout(() => {
    toast.style.display = 'none';  // Hide the toast after it closes
  }, 300);  // Match the animation duration
};

// Function to open the toast
export const openToast = (type, message) => {
  const toastMessage = document.querySelector("#toast-message p");
  toastMessage.textContent = message;
  toast.classList = [type];
  toast.style.display = 'flex';  // Show the toast
  toast.style.animation = "open 0.3s cubic-bezier(.47,.02,.44,2) forwards";
  toastTimer.classList.add("timer-animation");
  clearTimeout(countdown);
  countdown = setTimeout(() => {
    closeToast();
  }, 5000);
};

