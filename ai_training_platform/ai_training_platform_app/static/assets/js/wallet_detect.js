import { WalletManager } from "{% static 'assets/wallet/walletmanager.js' %}";
const walletManager = new WalletManager(extensionId);
const isDetected = await walletManager.detectExtension();