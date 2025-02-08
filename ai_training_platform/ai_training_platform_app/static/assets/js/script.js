// <!-- For timepicker -->
document.addEventListener("DOMContentLoaded", function () {
  flatpickr(".flatpickr-input", {
    enableTime: true,
    noCalendar: true,
    dateFormat: "H:i",
    altInput: true,
    altFormat: "h:i K",
    time_24hr: false,
  });
});


// For tabs
var currentTab = 0; // Current tab is set to be the first tab (0)
showTab(currentTab); // Display the current tab

function showTab(n) {
  // This function will display the specified tab of the form ...
  var x = document.getElementsByClassName("hide");
  x[n].style.display = "block";
  x[n].classList.add("show");
  // ... and fix the Previous/Next buttons:
  if (n == 0) {
    document.getElementById("prevBtn").style.display = "none";
  } else {
    document.getElementById("prevBtn").style.display = "inline";
    document.getElementById("nextBtn").style.display = "inline";
  }
  if (n == x.length - 1) {
    document.getElementById("nextBtn").innerHTML = "Submit";
    document.getElementById("nextBtn").style.display = "none";
    document.getElementById("submitForm").style.display = "inline";
  } else {
    document.getElementById("nextBtn").innerHTML = "Next";
    document.getElementById("submitForm").style.display = "none";
  }
  // ... and run a function that displays the correct step indicator:
}

function nextPrev(n) {
  // This function will figure out which tab to display
  var x = document.getElementsByClassName("hide");
  // Exit the function if any field in the current tab is invalid:
  // Hide the current tab:
  console.log('next called')
    if (n > 0){

      if (validateForm()) {
        console.log("Next button clicked");
      } else {
        console.log('Form not valid');  
        return false;
      }
    }

  x[currentTab].style.display = "none";
  x[currentTab].classList.remove("show");
  currentTab = currentTab + n;
  // Increase or decrease the current tab by 1:
  // if you have reached the end of the form... :

  if (currentTab >= x.length) {
    //...the form gets submitted:
    document.getElementById("regForm").submit();
    return false;
  }
  // Otherwise, display the correct tab:
  showTab(currentTab);

  var tabs = document.querySelectorAll(".shadow-sm");
  // Filter out only the button elements
  var buttons = Array.from(tabs).filter(tab => tab.tagName.toLowerCase() === 'button');
  buttons.forEach(function(button, index) {
    console.log(index === currentTab);
    if (index === currentTab) {
      button.setAttribute("aria-selected", "true");
      button.classList.add("active");
      button.disabled = false;
    } else {
      button.setAttribute("aria-selected", "false");
      button.classList.remove("active");
      button.disabled = true; // Optionally disable non-active buttons
    }
  });
   if (currentTab < buttons.length) {
    buttons[currentTab].disabled = false;
  }
}

function validateForm2() {
  // This function deals with validation of the form fields
  var x,
    y,
    i,
    valid = true;
  x = document.getElementsByClassName("hide");
  y = x[currentTab].getElementsByTagName("input");
  // A loop that checks every input field in the current tab:
  for (i = 0; i < y.length; i++) {
    // If a field is empty...
    if (y[i].value == "") {
      // add an "invalid" class to the field:
      y[i].className += " invalid";
      // and set the current valid status to false:
      valid = false;
    }
  }
  // If the valid status is true, mark the step as finished and valid:
  if (valid) {
    document.getElementsByClassName("step")[currentTab].className += " finish";
  }
  return valid; // return the valid status
}

//  <!-- For select2 -->
$(document).ready(function () {
  $("#mySelect").select2({
    placeholder: "Select options",
    allowClear: true,
  });
});
function addDescriptionField() {
  const container = document.getElementById("descriptionFieldsContainer");
  const newField = document.createElement("div");
  newField.classList.add("descriptionField");
  newField.innerHTML = 
  `<div class="procedure-fields">
    <div class="row mt-3 align-items-center">
        <div class="col">
            <label for="service_discription" class="label-name">Service Description</label>
        </div>
        <div class="col text-end">
            <span class="remove-field" onclick="removeProcedure(this)">
                <i class="bi bi-x-circle-fill text-danger"></i>
            </span>
        </div>
    </div>
    <div class="row">
        <div class="col">
        <input type="text" class="form-control label-field mt-2"
                id="descriptionInput"
                name="service_discription[]"
                placeholder="Ex:- service" />
            </div>
    </div>
</div>`;
  container.appendChild(newField);
}
// < !--Sidebar -->
document.addEventListener("DOMContentLoaded", function () {
  const navLinks = document.querySelectorAll(".sidebar .nav-link");

  navLinks.forEach(function (navLink) {
    navLink.addEventListener("click", function (event) {
      // Remove 'active' class from all nav-items
      document.querySelectorAll(".sidebar .nav-item").forEach(function (item) {
        item.classList.remove("active");
      });

      // Add 'active' class to the clicked nav-item
      event.target.closest(".nav-item").classList.add("active");
    });
  });
});

// < !--procedureCount -->
var procedureCount = 1;

function addProcedure() {
  // Clone the template
  var template = document.getElementById("procedureTemplate");
  var clone = template.content.cloneNode(true);
  clone.querySelector(".procedure-fields").id =
  "procedureFields_" + procedureCount;
  clone.querySelector('input[name="service_description"]').name =
  "service_description_" + procedureCount;
  
  // Append cloned fields to container
  var container = document.getElementById("procedureFieldsContainer");
  container.appendChild(clone);
  
  // Update the procedure count display
  var procedureCountDisplay = document.getElementById("procedureCount");
  procedureCountDisplay.textContent = procedureCount;
  procedureCount+=1;
}

function removeProcedure(element) {
  var parent = element.closest(".procedure-fields");
  parent.remove();

  // If all fields are removed, reset procedureCount
  var container = document.getElementById("procedureFieldsContainer");
  var fields = container.querySelectorAll(".procedure-fields");
  if (fields.length === 0) {
    procedureCount = 0; // Reset procedureCount
  }
}

// < !--dynamicFieldsContainer -->


  function validateForm() {
    let isValid = true;
    const submitButton = document.getElementById("submitForm");

    // Validate fields in the first tab
    if (document.querySelector("#services1").classList.contains("show")) {
      const serviceName = document.getElementById("service_name");
      const serviceUrl = document.getElementById("service_url");
      document.getElementById("service_image_display");
      const serviceDetails = document.getElementById("service_details");
      const serviceImage = document.getElementById("service_image");

      const serviceType = document.getElementById("service_type");
      const fees = document.getElementById("fees");
      const serviceCategory = document.getElementById("service_category");

      if (serviceName.value.trim() === "") {
        showTemporaryError("service_name", "Service name is required");
        isValid = false;
      } else {
        hideError("service_name");
      }

      if (serviceUrl.value.trim() === "" || !isValidUrl(serviceUrl.value)) {
        showTemporaryError("service_url", "Valid Service URL is required");
        isValid = false;
      } else {
        hideError("service_url");
      }
      if (serviceImage.hasAttribute("required")) {
        if (!serviceImage.files.length) {
          showTemporaryError("service_image", "Service image is required");
          isValid = false;
        } else {
          const file = serviceImage.files[0];
          const allowedTypes = ['image/png', 'image/jpeg', 'image/jpg'];
          if (!allowedTypes.includes(file.type)) {
            showTemporaryError("service_image", "Invalid file type. Only PNG, JPG, and JPEG images are allowed.");
            isValid = false;
          } else {
            hideError("service_image");
          }
        }
      } else if (serviceImage.files.length) {
        const file = serviceImage.files[0];
        const allowedTypes = ['image/png', 'image/jpeg', 'image/jpg'];
        if (!allowedTypes.includes(file.type)) {
          showTemporaryError("service_image", "Invalid file type. Only PNG, JPG, and JPEG images are allowed.");
          isValid = false;
        } else {
          hideError("service_image");
        }
      }
            
      if (serviceType.value === "") {
        showTemporaryError("service_type", "Service type is required");
        isValid = false;
      } else {
        hideError("service_type");
      }

      if (serviceDetails.value === "") {
        showTemporaryError("service_details", "Service description is required");
        isValid = false;
      } else {
        hideError("service_details");
      }

      if (fees.value.trim() === "") {
        showTemporaryError("fees", "Fees are required");
        isValid = false;
      } else {
        const feePattern = /^(?!-)\d+(\.\d{1,2})?$/; // Allow numbers and decimals up to two decimal places
        if (!feePattern.test(fees.value)) {
          showTemporaryError("fees", "Fee must be a valid number");
          isValid = false;    
        } else {
          hideError("fees");
        }
      }      

      if (serviceCategory.value === "") {
        showTemporaryError("service_category", "Service Category is required");
        isValid = false;
      } else {
        hideError("service_category");
      }
    }

    // Validate fields in the second tab
    if (document.querySelector("#services2").classList.contains("show")) {
      const descriptions = document.querySelectorAll("input[name='service_discription[]']");
      let descriptionValid = false;
      descriptions.forEach(description => {
        if (description.value.trim() === "") {
          showTemporaryError(description.id, "Description is required");
          isValid = false;
        } else {
          hideError(description.id);
          descriptionValid = true;
        }
      });

      if (!descriptionValid) {
        isValid = false;
      }
    }

    // Validate fields in the third tab
    if (document.querySelector("#services3").classList.contains("show")) {
      // Use querySelector for name attributes if they match
      const deliveryTime = document.getElementById('delivery_time');
      const completionTime = document.querySelector("input[name='completion_time']");
      const service_fee = serviceFeesEditor.getData()
  
      // Validate delivery time
      if (deliveryTime.value.trim() === '') {
        showTemporaryError("delivery_time", "Service delivery time is required");
        isValid = false;
      } else {
        hideError("delivery_time");
      }
  
      // Validate completion time
      if (completionTime && !completionTime.value.trim()) {
        showTemporaryError("completion_time", "Completion time is required");
        isValid = false;
      } else {
        hideError("completion_time");
      }
  
      // Validate fee structure
      if (service_fee === "") {
        showTemporaryError("service_fees", "Fee structure is required");
        isValid = false;
      } else {
        hideError("service_fees");
      }
    }
  
  
    // Validate fields in the fourth tab
    if (document.querySelector("#services4").classList.contains("show")) {
      const serviceImageCustomer = document.getElementsByClassName("service_image_display");
      const serviceImageList = document.getElementsByClassName("service_image_cust");
      Array.from(serviceImageCustomer)
      Object.keys(titleEditorList).forEach(key => {
        if(titleEditorList[key].getData() == ""){
          showTemporaryError(`title-${key[key.length-1]}`,"Title is required")
          isValid=false
        }
        else{
          hideError(`title-${key[key.length-1]}`)
        }
      });
      Object.keys(descriptionEditorList).forEach(key => {
        if(descriptionEditorList[key].getData() == ""){
          showTemporaryError(`customer_description-${key[key.length-1]}`,"Description is required")
          isValid=false
        }
        else{
          hideError(`customer_description-${key[key.length-1]}`)
        }
      })
      const allowedTypes = ['image/png', 'image/jpeg', 'image/jpg'];
      Array.from(serviceImageList).forEach((ele,_id) => {
        const nid = ele.id.split('-')[ele.id.split('-').length-1]
        const nele = document.getElementById(`service_image_display_${nid}`)
        const file = ele.files[0];
        if(!nele && !ele.value){
          showTemporaryError(ele.id,"Service image is required");
          isValid=false;
        }
        else if(file && !allowedTypes.includes(file.type)){
          showTemporaryError(ele.id,"Invalid file type. Only PNG, JPG, and JPEG images are allowed.")
          isValid=false;
        }
        else{
          hideError(ele.id)
        }
      })
    }

    // Validate fields in the sixth tab
    if (document.querySelector("#services6").classList.contains("show")) {
      const termsAndConditions = terms_conditions.getData();
      if (termsAndConditions === "") {
        showTemporaryError("terms_and_conditions", "Terms and Conditions are required");
        submitButton.disabled = false;
        isValid = false;
      } else {
        hideError("terms_and_conditions");
        submitButton.disabled = true; 
      }
    }

    return isValid;
  }

  function showError(elementId, message) {
    const element = document.getElementById(elementId);
    if (!element) return;
    element.classList.add("is-invalid");
    let errorElement = document.getElementById(elementId + "-error");
    if (!errorElement) {
      errorElement = document.createElement("div");
      errorElement.id = elementId + "-error";
      errorElement.className = "invalid-feedback";
      element.parentNode.appendChild(errorElement);
    }
    errorElement.innerText = message;
  }

  function hideError(elementId) {
    const element = document.getElementById(elementId);
    if (!element) return;
    element.classList.remove("is-invalid");
    const errorElement = document.getElementById(elementId + "-error");
    if (errorElement) {
      errorElement.remove();
    }
  }
  function showTemporaryError(elementId, message) {
    showError(elementId, message);
  }   

  function isValidUrl(url) {
    const regex = /^(https?|ftp):\/\/[^\s/$.?#].[^\s]*$/i;
    return regex.test(url);
  }
