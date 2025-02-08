const extensionId = '{{ extension_id }}';
import { WalletManager } from "/proxy/walletmanager.js";
const walletManager = new WalletManager(extensionId);


const balance = await walletManager.fetchAndUpdateBalance();


<script src="{% static 'js/walletmanager.js' %}"></script>




const fromWalletAddress = "{{ wallet_address }}";
const toWalletAddress = "{{ to_wallet_address }}";
const token = "{{ token }}";
const username = "{{ name }}";
const extension_id = "{{ extension_id }}";
const amountText = $("#total_amount").text();
const amount = parseFloat(amountText.replace(/[^\d.]/g, ""));

if (!fromWalletAddress || !toWalletAddress || !amount) {
    Swal.fire({
        text: "Missing required information. Please check wallet addresses or amount.",
        icon: "warning",
        confirmButtonText: "OK",
    });
    return;
}

let timeStamp = new Date().getTime() + new Date().getTimezoneOffset() * 60 * 1000;
localStorage.setItem("timeStamp", timeStamp);

const requestData = {
    from_wallet_address: fromWalletAddress,
    to_wallet_address: toWalletAddress,
    amount: parseInt(amount, 10),
    module_id: declarationId,
    unique_id: timeStamp,
    module_type: "Declaration",
};

const transactionUrl = "{{ transaction_url }}";

const response = await $.ajax({
    url: transactionUrl,
    type: "POST",
    headers: {
        "Content-Type": "application/x-www-form-urlencoded",
        Authorization: `Bearer ${token}`,
    },
    data: JSON.stringify(requestData),
    dataType: "json",
});

if (response && response.status === "success") {
    walletManager.sendMessageToExtension(
        "transaction request",
        {
            action: "transaction_request",
            username: username,
            fromAddress: fromWalletAddress,
            toAddress: toWalletAddress,
            amount: amount,
            authToken: token,
            transaction_id: response.transaction_id,
            url: window.location.origin,
        },
        function (response) {
            if (response.status) {
                alert("Transaction request sent for approval.");
            } else {
                alert(response.message);
            }
        }
    );
}


