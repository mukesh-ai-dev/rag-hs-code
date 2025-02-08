import { web3Enable, web3Accounts } from 'https://cdn.jsdelivr.net/npm/@polkadot/extension-dapp@latest/+esm';
var talisman_extension = true;

function error_function() {
        Swal.fire({
        text: "Your wallet is not configured properly",
        showCancelButton: false,
        position: "center",
        icon: "warning",
        confirmButtonColor: "#3085d6",
        confirmButtonText: 'OK',
        customClass: {
            confirmButton: 'confirmbtn sweetdanger',
        }
    });
}

async function loginWithTalisman() {
    try {
        const extensions = await web3Enable('Talisman Wallet Demo');
        console.log(extensions)
        const talismanExtension = extensions.find(ext => ext.name.includes('Dubai Customs Wallet'));
        if (!talismanExtension) {
            error_function();
            await web3Enable('Talisman Wallet Demo');
            return;
        }

        const allAccounts = await web3Accounts();

        if (allAccounts.length === 0) {
            error_function();
            return;
        }

        // Send the accounts to the backend
        const response = await fetch('/check-talisman-accounts/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken')  // Assumes you have a function to get the CSRF token
            },
            body: JSON.stringify({ accounts: allAccounts.map(account => account.address) })
        });

        const data = await response.json();

        if (data.status === 'error') {
            Swal.fire({
                text: data.message,
                showCancelButton: false,
                position: "center",
                icon: "warning",
                confirmButtonColor: "#3085d6",
                confirmButtonText: 'OK',
                customClass: {
                    confirmButton: 'confirmbtn sweetdanger',
                }
                });
        } else {
            // Handle successful login (e.g., redirect to a dashboard)
            window.location.href = '/';
        }
    } catch (error) {
        console.error('Error:', error);
    }
}

function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (const cookie of cookies) {
            // Does this cookie string begin with the name we want?
            if (cookie.trim().substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.trim().substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}

document.querySelector('.talisman-btn').addEventListener('click', loginWithTalisman);