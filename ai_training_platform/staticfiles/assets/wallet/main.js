import { web3Enable, web3Accounts } from 'https://cdn.jsdelivr.net/npm/@polkadot/extension-dapp@latest/+esm';

document.addEventListener('DOMContentLoaded', () => {
    document.getElementById('connectButton').addEventListener('click', async () => {
        try {
            // Enable the extension and request access to accounts
            const extensions = await web3Enable('Talisman Wallet Demo');

            // Check if any extensions are available
            if (extensions.length === 0) {
                alert('Talisman wallet is not installed. Opening installation page in a new tab...');
                const userAgent = navigator.userAgent.toLowerCase();
                if (userAgent.indexOf('firefox') > -1) {
                    // Open Talisman's Firefox Add-on page in a new tab
                    window.open('https://talisman.xyz/download', '_blank');
                } else {
                    // Open Talisman's Chrome installation page in a new tab
                    window.open('https://chrome.google.com/webstore/detail/talisman-polkadot-wallet/gmfdeijepbnnkihfgjbipjhclkacbajk', '_blank');
                }
                return;
            }

            // Retrieve all accounts that the user has allowed access to
            const allAccounts = await web3Accounts();

            if (allAccounts.length === 0) {
                alert('No accounts found.');
                return;
            }

            // Use the first account as the logged-in account
            const account = allAccounts[0];
            console.log('Logged-in Account:', account);

            // Display the account address
            document.getElementById('accountInfo').style.display = 'block';
            document.getElementById('accountAddress').textContent = account.address;
        } catch (error) {
            console.error('Error fetching account:', error);
            alert('Error fetching account. Check the console for more details.');
        }
    });
});