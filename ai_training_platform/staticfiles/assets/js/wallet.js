import { web3Enable, web3Accounts } from 'https://cdn.jsdelivr.net/npm/@polkadot/extension-dapp@latest/+esm';
import { ApiPromise, WsProvider } from 'https://cdn.jsdelivr.net/npm/@polkadot/api@latest/+esm';

let walletAddresses = [];

async function fetchWalletAddresses() {
  try {
    const response = await fetch('/wallet-addresses/');
    const data = await response.json();
    walletAddresses = data.wallet_addresses.map(wallet => wallet.wallet_address);
  } catch (error) {
    console.error('Error fetching wallet addresses:', error);
  }
}

function logout_user() {
  Swal.fire({
    text: "Your wallet is not configured properly or unauthorized wallet is selected.",
    showCancelButton: false,
    icon: "error",
    confirmButtonColor: "#3085d6",
    confirmButtonText: 'OK',
    customClass: {
      confirmButton: 'confirmbtn sweetdanger',
    }
  }).then((result) => {
    if (result.isConfirmed) {
      window.location.href = '/logout/';
    }
  });
}

async function checkTalismanExtension() {
  try {
    // Check if Talisman extension is available
    if (!window.injectedWeb3.talisman) {
      logout_user();
      return;
    }

    const extensions = await web3Enable('Talisman Wallet Demo');
    const talismanExtension = extensions.find(ext => ext.name.toLowerCase().includes('talisman'));

    if (!talismanExtension) {
      logout_user();
      return;
    }

    // Retrieve all accounts the user has allowed access to
    const allAccounts = await web3Accounts();

    // Handle case where no accounts are found
    if (allAccounts.length === 0) {
      logout_user();
    }

    // Fetch wallet addresses if not already fetched
    if (walletAddresses.length === 0) {
      await fetchWalletAddresses();
    }

    // Function to match current account with authorized addresses
    async function matchAccount(account) {
      if (walletAddresses.includes(account.address)) {
        document.querySelector('.wallet-address').value = account.address;
        
        // Fetch RPC URL from the server with an API key (optional: use headers)
        return new Promise((resolve, reject) => {
          $.ajax({
            type: "GET",
            url: "/data/",
            async: true,
            success: async function (data) {
              const socketUrl = data.rpc;

              try {
                // Fetch and log the account balance using the retrieved socketUrl
                const provider = new WsProvider(socketUrl);
                const api = await ApiPromise.create({ provider });
                const { data: { free: balance } } = await api.query.system.account(account.address);
    
                // Fetch the token decimals
                const decimals = api.registry.chainDecimals[0]; // Usually for native token like AED
    
                // Convert balance to human-readable format
                const aedBalance = balance / Math.pow(10, decimals);
    
                // Show only 2 decimal places
                const balanceFormatted = aedBalance.toFixed(2);
    
                // Get the username element
                const usernameElement = document.querySelector('.username');
    
                if (usernameElement) {
                  // Check if the balance span already exists
                  let balanceSpan = usernameElement.querySelector('.wallet-balance');
    
                  if (!balanceSpan) {
                    // If it doesn't exist, create a new span element for the balance
                    balanceSpan = document.createElement('span');
                    balanceSpan.classList.add('wallet-balance', 'float-end', 'text-success');
    
                    // Append the balance span to the username element
                    usernameElement.appendChild(balanceSpan);
                  }
                  // Set the text content of the balance span, add AED
                  balanceSpan.textContent = `${balanceFormatted} AED`;
                  $.ajax({
                    type: "POST",
                    url: "/wallet-balance/",
                    contentType: "application/json",  // Send data as JSON
                    data: JSON.stringify({ balance: balanceFormatted, address: account.address }),  // Convert data to JSON string
                    async: true,
                    success: function (data) {
                        console.log(data);
                    },
                    error: function (_xhr, _status, error) {
                        console.log('Error:', error);
                    }
                });
                
                }
                resolve(true);
              } catch (balanceError) {
                console.error("Error fetching balance:", balanceError);
                resolve(false); // Return false if fetching balance fails
              }
            },
            error: function (_xhr, status, error) {
              console.error("AJAX error:", status, error);
              reject(error); // Reject the promise if AJAX fails
            }
          });
        });
      }
      return false;
    }

    // Check the account only once when the page loads
    const currentAccount = allAccounts[0]; // Assuming the first account is active

    // If the current account is not the authorized one, log out the user
    if (!await matchAccount(currentAccount)) {
      logout_user();
    }

  } catch (error) {
    console.error('Error checking Talisman extension:', error);
  }
}

// Run the initialization when the page loads
window.onload = checkTalismanExtension;
