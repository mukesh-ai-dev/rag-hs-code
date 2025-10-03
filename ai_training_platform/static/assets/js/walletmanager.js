/**
 * Manages wallet connections and interactions through a Chrome extension.
 */
export class WalletManager {
    /**
     * Initializes a new instance of WalletManager.
     * @param {string} extensionId - The unique identifier for the Chrome extension.
     * @throws {Error} If the extension ID is not provided.
     */
    constructor(extensionId) {
        if (!extensionId) {
            throw new Error("Extension ID is missing. Please provide a valid Extension ID.");
        }
        this.extensionId = extensionId; // Store the extension ID for later use.
    }

    /**
     * Requests connection to the user's wallet via the extension.
     * @returns {Promise<string>} A promise that resolves with the auth token if user approves.
     * @throws {Error} If connection is not approved or fails.
     */
    async connectWallet() {
        try {
            const response = await this.sendMessageToExtension("request_connection");
            if (response && response.success) {
                const authToken = response.authToken;
                if (authToken) {
                    return response;
                } else {

                    throw new Error("User did not approve the Connection.");
                }
            } else {
                throw new Error(response.error || "Connection Rejected By The User.");
            }
        } catch (error) {
            console.error("Error connecting wallet:", error);
            this.showErrorMessage(error.message || "An error occurred during wallet connection.");
        }
    }

    /**
     * Detects if the wallet extension is installed and available.
     * @returns {Promise<boolean>} A promise that resolves to true if the extension is detected, false otherwise.
     */
    async detectExtension() {
        try {
            const response = await this.sendMessageToExtension("detect_extension");
            return response && response.success;
        } catch (error) {
            console.error("Error detecting wallet extension:", error);
            return false;
        }
    }

    /**
     * Retrieves the current authentication token from the extension.
     * @returns {Promise<string|null>} A promise that resolves to the current auth token or null if not available.
     */
    async getCurrentAuthToken() {
        try {
            const response = await this.sendMessageToExtension("get_auth");
            if (response && response.success && response.authToken) {
                console.log("Current Auth Token:", response.authToken);
                return response.authToken;
            } else {
                throw new Error(response.error || "Auth token not available.");
            }
        } catch (error) {
            console.error("Error fetching current auth token:", error);
            this.showErrorMessage(error.message || "An error occurred while fetching the auth token.");
            return null;
        }
    }

    /**
     * Wrapper function to handle authentication checks.
     * @returns {Promise<any>} A promise that resolves with the authentication check response.
     */
    async getAuth() {
        try {
            const response = await this.sendMessageToExtension("check_auth");
            return response;
        } catch (error) {
            console.error("Error checking auth:", error);
            return false;
        }
    }

    async updateConnectedSite(domain, operation) {
        try {
            const response = await this.sendMessageToExtension(
                "update_connected_site",
                {
                    domain: domain,
                    operation: operation,
                }
            );
            return response;
        } catch (error) {
            console.error("Error updating connected site:", error);
            return false;
        }
    }

    /**
     * Fetches and updates the user's balance from the wallet.
     * @returns {Promise<number|boolean>} The current balance if successful, or false if the fetch fails.
     */
    async fetchAndUpdateBalance() {
        const loader = document.getElementById("balance-loader");
        try {
            if (loader) {
                loader.style.display = "inline-block"; // Show loader before fetching balance
            }

            const response = await this.sendMessageToExtension("getbalance");
            if (response && response.success) {
                console.log("Balance fetched:", response.balance);
                return response.balance; // Return the balance for further use
            } else {
                console.error("Failed to fetch balance. Response:", response);
                return false;
            }
        } catch (error) {
            console.error("Error fetching balance:", error);
            return false;
        } finally {
            if (loader) {
                loader.style.display = "none"; // Hide loader after fetching balance
            }
        }
    }

    /**
     * Sends a transaction request to the wallet via the Chrome extension.
     * @param {string} username - The user's username.
     * @param {string} fromWalletAddress - The sender's wallet address.
     * @param {string} toWalletAddress - The recipient's wallet address.
     * @param {number} amount - The transaction amount.
     * @param {string} authToken - The user's authorization token.
     * @param {string} transactionId - The transaction ID.
     * @param {string} url - The URL of Pusher.
     * @returns {Promise<any>} A promise that resolves with the transaction response or an error if the transaction fails.
     */
    async sendTransactionRequest(
        username,
        fromWalletAddress,
        toWalletAddress,
        amount,
        authToken,
        transactionId,
        url
    ) {
        try {
            const response = await this.sendMessageToExtension(
                "transaction_request",
                {
                    toAddress: toWalletAddress,
                    amount,
                    fromAddress: fromWalletAddress,
                    transaction_id: transactionId,
                    username,
                    authToken,
                    url,
                }
            );

            if (response && response.success) {
                return response;
            } else {
                throw new Error(
                    response.error || "Failed to send transaction request."
                );
            }
        } catch (error) {
            console.error("Error in sendTransactionRequest:", error);
            this.showErrorMessage(
                error.message ||
                "An error occurred while sending the transaction request."
            );
        }
    }

    /**
     * Communicates with the Chrome extension by sending messages.
     * @param {string} action - The action type to send to the extension.
     * @param {object} data - Additional data to send with the action.
     * @returns {Promise<any>} A promise that resolves with the response from the extension or rejects if an error occurs.
     */
    sendMessageToExtension(action, data = {}) {
        return new Promise((resolve, reject) => {
            console.log(`Sending message to extension with action: ${action}`, {
                action,
                ...data,
            });

            const requestId = `req_${Date.now()}_${Math.random().toString(36).substring(2)}`;
            let resolved = false;

            function handleMessage(event) {
                if (
                    event.source !== window ||
                    !event.data ||
                    event.data.type !== "FROM_EXTENSION" ||
                    event.data.requestId !== requestId
                ) {
                    return;
                }

                window.removeEventListener("message", handleMessage);
                resolved = true;

                if (event.data.error) {
                    console.error("Error in sendMessageToExtension:", event.data.error);
                    return reject(new Error(event.data.error));
                }

                resolve(event.data.payload);
            }

            window.addEventListener("message", handleMessage);

            window.postMessage(
                {
                    type: "TO_EXTENSION",
                    action,
                    payload: {
                        extensionId: this.extensionId,
                        ...data,
                    },
                    requestId
                },
                "*"
            );

            const maxWaitTime = 2000; // 2 seconds
            setTimeout(() => {
                if (action == "detect_extension" && !resolved) {
                    window.removeEventListener("message", handleMessage);
                    console.error("No response from extension after waiting.");
                    reject(new Error("Extension is not found or took too long to respond"));
                }
            }, maxWaitTime);
        });
    }

    /**
     * Displays an error message to the user using a modal dialog.
     * @param {string} message - The error message to display.
     */
    showErrorMessage(message) {
        if (message.includes('asynchronous')) {
            message = "Please ensure extension is installed and enabled";
        }
        else if (message.includes('response')) {
            message = "Please login again or contact the admin if the problem persists";
        }
        Swal.fire({
            text: message,
            icon: "warning",
            confirmButtonColor: "#3085d6",
            confirmButtonText: "OK",
        }).then((result) => {
            if (result.isConfirmed) {
                window.location.reload();
            }
        });
    }

    /**
     * Formats a numeric amount into a more readable format with abbreviations for thousands, millions, or billions.
     * @param {string|number} amount - The amount to format.
     * @returns {string} The formatted amount.
     */
    async formatAmount(amount) {
        // Convert the amount to a number
        amount = parseFloat(amount);

        // Check if the amount is a number after conversion
        if (isNaN(amount)) return "0"; // Return default if it's not a valid number

        // Handle numbers greater than 1,000 and format them accordingly
        if (amount >= 1e9) {
            return (amount / 1e9).toFixed(1) + "B"; // Billion
        } else if (amount >= 1e6) {
            return (amount / 1e6).toFixed(1) + "M"; // Million
        } else if (amount >= 1e3) {
            return (amount / 1e3).toFixed(1) + "K"; // Thousand
        } else {
            return amount.toFixed(2); // If it's less than 1,000, show the number with two decimals
        }
    }
}

export class DesktopWalletManager {
    constructor(config = {}) {
        // Default to employee app values if no config provided
        const {
            ports = [5050],
            protocol = 'imeempdesktop://'
        } = config;

        this.AVAILABLE_PORTS = ports;
        this.ws = null;
        this.appProtocol = protocol;
        this.activePort = null;
        this.pendingRequests = new Map();
        this.connectionListeners = [];
        this.reconnectAttempts = 0;
        this.maxReconnectAttempts = 5;
        this.reconnectDelay = 1000;
        this.isConnecting = false;
        this.pendingConnectionResolve = null;
        this.pendingConnectionReject = null;
        this.connectionTimeout = 300000; // 5 minutes timeout for login
    }

    async resetConfiguration(config = {}) {
        // Default to employee app values if no config provided
        const {
            ports = [5050],
            protocol = 'imeempdesktop://'
        } = config;
        // Close existing connection if any
        if (this.ws) {
            await this.ws.close();
        }
        // Reset all values to initial state
        this.AVAILABLE_PORTS = ports;
        this.ws = null;
        this.appProtocol = protocol;
        this.activePort = null;
        this.pendingRequests = new Map();
        this.connectionListeners = [];
        this.reconnectAttempts = 0;
        this.maxReconnectAttempts = 5;
        this.reconnectDelay = 1000;
        this.isConnecting = false;
        this.pendingConnectionResolve = null;
        this.pendingConnectionReject = null;
        this.connectionTimeout = 300000;
    }

    /**
     * Opens the desktop app via protocol
     */
    async openApp() {
        try {
            window.location.href = this.appProtocol;
            return {
                success: true,
                message: 'Opening Electron app via protocol'
            };
        } catch (error) {
            return {
                success: false,
                error: 'Failed to open app via protocol',
                details: error.message
            };
        }
    }

    /**
     * Launches the desktop app with detection
     */
    async launchApp() {
        return new Promise((resolve) => {
            let appOpened = false;
            const protocolUrl = this.appProtocol;
            const detectionDelay = 2000;

            // Create event listeners for app focus detection
            const visibilityHandler = () => {
                if (document.hidden) {
                    appOpened = true;
                }
            };

            const blurHandler = () => {
                appOpened = true;
            };

            const pagehideHandler = () => {
                appOpened = true;
            };

            // Add event listeners
            document.addEventListener('visibilitychange', visibilityHandler);
            window.addEventListener('blur', blurHandler);
            window.addEventListener('pagehide', pagehideHandler);

            // Cleanup function
            const cleanup = () => {
                document.removeEventListener('visibilitychange', visibilityHandler);
                window.removeEventListener('blur', blurHandler);
                window.removeEventListener('pagehide', pagehideHandler);
            };

            // Open the protocol-based app
            const iframe = document.createElement('iframe');
            iframe.style.display = 'none';
            iframe.src = protocolUrl;
            document.body.appendChild(iframe);

            // Check after delay if app opened
            setTimeout(() => {
                cleanup();
                document.body.removeChild(iframe);

                if (appOpened) {
                    resolve({
                        success: true,
                        message: 'App launched successfully',
                        data: {
                            protocol: protocolUrl,
                            detectionDelay: detectionDelay
                        }
                    });
                } else {
                    resolve({
                        success: false,
                        error: 'App launch failed or not detected',
                        details: 'App did not respond to protocol launch within detection timeout'
                    });
                }
            }, detectionDelay);
        });
    }

    /**
     * Creates a WebSocket connection to a specific port
     */
    async createWebSocketConnection(port, isPersistent = false) {
        return new Promise((resolve, reject) => {
            try {
                console.log(`Attempting WebSocket connection to ws://localhost:${port}`);
                const ws = new WebSocket(`ws://localhost:${port}`);

                let resolved = false;

                const timeout = setTimeout(() => {
                    if (!resolved) {
                        console.log(`Connection timeout for port ${port}`);
                        resolved = true;
                        if (ws.readyState === WebSocket.CONNECTING) {
                            ws.close();
                        }
                        reject(new Error(`Connection timeout for port ${port}`));
                    }
                }, 5000);

                ws.onopen = () => {
                    if (!resolved) {
                        console.log(`WebSocket connected successfully to port ${port}`);
                        resolved = true;
                        clearTimeout(timeout);
                        resolve(ws);
                    }
                };

                ws.onerror = (error) => {
                    if (!resolved) {
                        console.log(`WebSocket error on port ${port}:`, error);
                        resolved = true;
                        clearTimeout(timeout);
                        reject(new Error(`WebSocket error on port ${port}: ${error.message || 'Connection failed'}`));
                    }
                };

                ws.onclose = (event) => {
                    if (!resolved) {
                        console.log(`WebSocket closed on port ${port}. Code: ${event.code}, Reason: ${event.reason}`);
                        resolved = true;
                        clearTimeout(timeout);
                        reject(new Error(`Connection closed before opening. Code: ${event.code}, Reason: ${event.reason || 'Unknown'}`));
                    }
                };
            } catch (error) {
                console.log(`Error creating WebSocket for port ${port}:`, error);
                reject(error);
            }
        });
    }

    /**
     * Checks if a port has an active WebSocket server
     */
    async checkPort(port) {
        console.log(`Checking port ${port}...`);
        try {
            const ws = await this.createWebSocketConnection(port, false);
            console.log(`âœ… WebSocket connection established on port ${port}`);

            // Send detection message
            console.log(`Sending detection message to port ${port}`);
            const response = await this.sendWebSocketMessage(ws, {
                action: 'detect',
                requestId: `detect_${Date.now()}`
            }, 5000);

            console.log(`âœ… Response received from port ${port}:`, response);

            // Close the test connection
            ws.close(1000, 'Test complete');

            if (response && (response.status === 'ime-emp-desktop-detected' || response.success)) {
                console.log(`âœ… Desktop app detected on port ${port}`);
                return {
                    success: true,
                    port: port,
                    data: response,
                    message: 'Port is active'
                };
            }

            console.log(`âŒ App not detected on port ${port} - invalid response`);
            return {
                success: false,
                port: port,
                error: 'App not detected on this port - invalid response',
                response: response
            };
        } catch (error) {
            console.log(`âŒ Error checking port ${port}:`, error.message);
            return {
                success: false,
                port: port,
                error: 'Port not available',
                details: error.message
            };
        }
    }

    /**
     * Sends a message via WebSocket and waits for response
     */
    async sendWebSocketMessage(ws, message, timeout = 5000) {

        return new Promise((resolve, reject) => {
            const requestId = message.requestId || `req_${Date.now()}_${Math.random().toString(36).substring(2)}`;
            message.requestId = requestId;

            console.log(`Sending WebSocket message with requestId: ${requestId}`, message);

            let responseReceived = false;

            const timeoutId = setTimeout(() => {
                if (!responseReceived) {
                    console.log(`âŒ WebSocket message timeout for requestId: ${requestId}`);
                    responseReceived = true;
                    ws.removeEventListener('message', messageHandler);
                    reject(new Error(`WebSocket message timeout for requestId: ${requestId}`));
                }
            }, timeout);

            const messageHandler = (event) => {
                try {
                    const response = JSON.parse(event.data);
                    console.log(`Parsed response:`, response);

                    if (response.requestId === requestId) {
                        if (!responseReceived) {
                            console.log(`âœ… Matching response received for requestId: ${requestId}`);
                            responseReceived = true;
                            clearTimeout(timeoutId);
                            ws.removeEventListener('message', messageHandler);

                            if (response.error || response.statusCode >= 400) {
                                console.log(`âŒ Response contains error:`, response.error);
                                reject(new Error(response.error || `Server error: ${response.statusCode}`));
                            } else {
                                console.log(`âœ… Successful response:`, response);
                                resolve(response);
                            }
                        }
                    } else {
                        console.log(`Ignoring message with different requestId. Expected: ${requestId}, Got: ${response.requestId}`);
                    }
                } catch (error) {
                    console.log(`Error parsing WebSocket message:`, error);
                    // Continue listening for other messages
                }
            };

            ws.addEventListener('message', messageHandler);

            // Send the message
            if (ws.readyState === WebSocket.OPEN) {
                console.log(`âœ… Sending message via WebSocket:`, JSON.stringify(message));
                ws.send(JSON.stringify(message));
            } else {
                console.log(`âŒ WebSocket not open. ReadyState: ${ws.readyState}`);
                responseReceived = true;
                clearTimeout(timeoutId);
                ws.removeEventListener('message', messageHandler);
                reject(new Error(`WebSocket not open. ReadyState: ${ws.readyState}`));
            }
        });
    }

    /**
     * Finds active WebSocket server port
     */
    async findActivePort() {
        const promises = this.AVAILABLE_PORTS.map(port => this.checkPort(port));
        try {
            const results = await Promise.all(promises);
            const activeResults = results.filter(result => result.success);

            if (activeResults.length > 0) {
                return {
                    success: true,
                    port: activeResults[0].port,
                    message: `Found active Electron app on port ${activeResults[0].port}`,
                    allActiveResults: activeResults
                };
            } else {
                return {
                    success: false,
                    error: 'No active Electron app found on any port',
                    checkedPorts: this.AVAILABLE_PORTS
                };
            }
        } catch (error) {
            return {
                success: false,
                error: 'Error during port scanning',
                details: error.message
            };
        }
    }

    /**
     * Detects app on specific port
     */
    async detectApp(port) {
        if (!port) {
            return {
                success: false,
                error: 'Port not provided'
            };
        }

        try {
            const ws = await this.createWebSocketConnection(port, false);
            const response = await this.sendWebSocketMessage(ws, {
                action: 'detect'
            }, 5000);

            ws.close(1000, 'Detection complete');

            return {
                success: true,
                port: port,
                message: response.message || 'App detected successfully',
                data: response
            };
        } catch (error) {
            return {
                success: false,
                port: port,
                error: 'Port not available or app not running',
                details: error.message
            };
        }
    }

    /**
   * Establishes persistent WebSocket connection to app
   */

    async connectToApp(port) {
        if (!port) {
            return {
                success: false,
                error: 'Port not provided'
            };
        }

        if (this.isConnecting) {
            return {
                success: false,
                error: 'Connection attempt already in progress'
            };
        }

        this.isConnecting = true;

        try {
            // Close existing connection if any
            if (this.ws && this.ws.readyState === WebSocket.OPEN) {
                console.log('Closing existing connection before creating new one');
                this.ws.close(1000, 'Reconnecting');
            }

            console.log(`Creating persistent WebSocket connection to port ${port}`);
            this.ws = await this.createWebSocketConnection(port, true);
            this.activePort = port;
            this.reconnectAttempts = 0;

            // Set up persistent connection event handlers
            this.ws.onmessage = (event) => {
                try {
                    const data = JSON.parse(event.data);
                    this.handleWebSocketMessage(data);
                } catch (error) {
                    console.error('Error parsing WebSocket message:', error);
                }
            };

            this.ws.onclose = (event) => {
                console.log('Persistent WebSocket connection closed:', event.code, event.reason);

                // If we're waiting for login completion, reject the pending promise
                if (this.pendingConnectionReject) {
                    this.pendingConnectionReject(new Error('Connection closed while waiting for login'));
                    this.pendingConnectionResolve = null;
                    this.pendingConnectionReject = null;
                }

                if (event.code !== 1000 && this.activePort) {
                    this.handleConnectionLoss();
                } else {
                    console.log('WebSocket closed normally');
                    this.ws = null;
                    this.activePort = null;
                }
            };

            this.ws.onerror = (error) => {
                console.error('Persistent WebSocket error:', error);
            };

            // Send connect message and wait for response (including login wait)
            const response = await this.sendConnectRequest({
                action: 'connect',
                origin: window.location.origin,
                siteName: window.location.hostname // Add site name for approval process
            });

            this.isConnecting = false;

            return {
                success: true,
                port: port,
                message: 'Connected successfully and maintaining persistent connection',
                token: response.token || null,
                data: response
            };
        } catch (error) {
            console.error('Connection failed:', error);
            this.isConnecting = false;

            // Clean up WebSocket connection
            if (this.ws) {
                this.ws.close(1000, 'Connection attempt failed');
                this.ws = null;
            }
            this.activePort = null;

            // Check if it's a user rejection
            const isUserRejection = error.message.includes('denied') ||
                error.message.includes('rejected') ||
                error.message.includes('Connection request denied by user') ||
                error.message.includes('User denied access');

            return {
                success: false,
                port: port,
                error: isUserRejection ?
            ( error.message || 'Connection request denied by user'):                    
                    'Port not available or connection failed',
                details: error.message,
                userRejected: isUserRejection
            };
        }
    }
    /**
 * Sends connect request and waits for approval/token
 */
    async sendConnectRequest(message) {
        return new Promise((resolve, reject) => {
            // Clear any existing pending connection promises
            if (this.pendingConnectionResolve || this.pendingConnectionReject) {
                console.log('Clearing existing pending connection promises');
                if (this.pendingConnectionReject) {
                    this.pendingConnectionReject(new Error('New connection request started'));
                }
            }

            // Set up timeout
            const timeoutId = setTimeout(() => {
                console.log('Connection timeout - login/approval took too long');
                this.pendingConnectionResolve = null;
                this.pendingConnectionReject = null;
                reject(new Error('Connection timeout - login/approval took too long'));
            }, this.connectionTimeout);

            // Store resolve/reject for later use
            this.pendingConnectionResolve = (response) => {
                console.log('Connection request resolved:', response);
                clearTimeout(timeoutId);
                this.pendingConnectionResolve = null;
                this.pendingConnectionReject = null;
                resolve(response);
            };

            this.pendingConnectionReject = (error) => {
                console.log('Connection request rejected:', error.message);
                clearTimeout(timeoutId);
                this.pendingConnectionResolve = null;
                this.pendingConnectionReject = null;

                // Ensure connection state is cleaned up
                this.isConnecting = false;
                if (this.ws && (error.message.includes('denied') || error.message.includes('rejected'))) {
                    this.activePort = null;
                }

                reject(error);
            };

            // Send the message
            const requestId = this.generateRequestId();
            message.requestId = requestId;

            if (this.ws && this.ws.readyState === WebSocket.OPEN) {
                this.ws.send(JSON.stringify(message));
                console.log('Connect request sent, waiting for response (possibly after login/approval)...', requestId);
            } else {
                this.pendingConnectionReject(new Error('WebSocket not connected'));
            }
        });
    }

    /**
     * Handles incoming WebSocket messages
     */
    handleWebSocketMessage(data) {
        console.log('Received WebSocket message:', data);

        // Handle pending connection requests (connect action responses)
        if (this.pendingConnectionResolve && data.requestId) {

            // Check if this is a response to our connect request
            if (data.action === 'connect-response' || data.token || data.status === 'connected') {
                console.log('Received connection response, resolving pending connection');
                this.pendingConnectionResolve(data);
                return;
            }

            // Handle connection denials/rejections with requestId
            if (data.action === 'connection-denied' || data.action === 'connection-rejected' ||
                data.status === 'denied' || data.message === 'User denied access' ||
                data.statusCode === 403) {
                console.log('Received connection denial with requestId, rejecting pending connection');
                this.pendingConnectionReject(new Error(data.message || 'Connection request denied by user'));
                // Close the WebSocket connection to stop further popups
                if (this.ws) {
                    console.log('Closing WebSocket after rejection (with requestId)');
                    this.ws.close(1000, 'Connection rejected by user');
                    this.ws = null;
                    this.activePort = null;
                    this.isConnecting = false;
                }
                return;
            }

            // Handle connection errors
            if (data.error && (data.action === 'connect-response' || data.error.includes('denied') || data.error.includes('rejected'))) {
                console.log('Received connection error, rejecting pending connection');
                this.pendingConnectionReject(new Error(data.message || data.error));
                return;
            }
        }

        // Handle regular pending requests
        if (data.requestId && this.pendingRequests.has(data.requestId)) {
            const { resolve, reject } = this.pendingRequests.get(data.requestId);
            this.pendingRequests.delete(data.requestId);

            // Check for rejection/denial responses
            if (data.action === 'connection-denied' || data.action === 'connection-rejected' ||
                data.status === 'denied' || data.message === 'User denied access' ||
                data.statusCode === 403) {
                console.log('Connection denied in regular request handling');
                // Close the WebSocket connection
                if (this.ws) {
                    console.log('Closing WebSocket after rejection (regular request)');
                    this.ws.close(1000, 'Connection rejected by user');
                    this.ws = null;
                    this.activePort = null;
                    this.isConnecting = false;
                }
                reject(new Error(data.message || 'Connection request denied by user'));
                return;
            }

            if (data.error || data.statusCode >= 400) {
                reject(new Error(data.error || `Server error: ${data.statusCode}`));
            } else {
                resolve(data);
            }
            return;
        }

        // Handle broadcast messages (messages without specific requestId)
        if (!data.requestId) {
            // Handle token broadcasts (when user logs in or approves connection)
            if (data.action === 'token-broadcast' || (data.token && data.action === 'connection-approved')) {
                console.log('Received token broadcast');
                if (this.pendingConnectionResolve) {
                    console.log('Resolving pending connection with broadcasted token');
                    this.pendingConnectionResolve(data);
                    return;
                }
            }

            // Handle connection denial broadcasts
            if (data.action === 'connection-denied' || data.action === 'connection-rejected') {
                console.log('Received connection denial broadcast - closing connection');
                if (this.pendingConnectionReject) {
                    console.log('Rejecting pending connection due to denial');
                    this.pendingConnectionReject(new Error(data.message || 'Connection request denied by user'));
                    // Close the WebSocket connection to stop further popups
                    if (this.ws) {
                        console.log('Closing WebSocket after rejection');
                        this.ws.close(1000, 'Connection rejected by user');
                        this.ws = null;
                        this.activePort = null;
                        this.isConnecting = false;
                    }
                    return;
                }
            }

            // Handle login status broadcasts
            if (data.action === 'login-status' || data.action === 'auth-status-changed') {
                console.log('Received auth status broadcast:', data);
                // You can add additional logic here if needed
            }

            if (data.action === 'user-logged-out') {
                // Handle user logout - clear token and notify
                if (this.pendingConnectionResolve) {
                    this.pendingConnectionResolve({
                        success: false,
                        action: 'user-logged-out',
                        message: data.message || 'User has logged out',
                        token: null,
                        statusCode: data.statusCode || 200,
                        timestamp: data.timestamp
                    });
                }

                // Also trigger a logout event for any existing connections
                this.notifyConnectionListeners({
                    action: 'user-logged-out',
                    message: data.message || 'User has logged out',
                    token: null,
                    statusCode: data.statusCode || 200,
                    timestamp: data.timestamp
                });

                return;
            }

            // Handle other broadcast messages
            console.log('Received unhandled broadcast message:', data);
        }
    }

    /**
     * Handles WebSocket connection loss
     */
    async handleConnectionLoss() {
        console.log('Handling unexpected connection loss');
        this.ws = null;

        // Reject all pending requests
        for (const [requestId, { reject }] of this.pendingRequests) {
            reject(new Error('Connection lost'));
        }
        this.pendingRequests.clear();

        // Attempt reconnection
        if (this.reconnectAttempts < this.maxReconnectAttempts && this.activePort) {
            this.reconnectAttempts++;
            console.log(`Attempting to reconnect... (${this.reconnectAttempts}/${this.maxReconnectAttempts})`);

            setTimeout(async () => {
                try {
                    await this.connectToApp(this.activePort);
                    console.log('Reconnected successfully');
                } catch (error) {
                    console.error('Reconnection failed:', error);
                }
            }, this.reconnectDelay * this.reconnectAttempts);
        } else if (this.reconnectAttempts >= this.maxReconnectAttempts) {
            console.log('Max reconnection attempts reached. Giving up.');
            this.activePort = null;
        }
    }

    /**
     * Sends message via established persistent WebSocket connection
     */
    async sendMessage(action, data = {}) {
        if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
            throw new Error('WebSocket not connected');
        }

        const requestId = `req_${Date.now()}_${Math.random().toString(36).substring(2)}`;
        const message = {
            action,
            requestId,
            ...data
        };

        return new Promise((resolve, reject) => {
            const timeout = setTimeout(() => {
                this.pendingRequests.delete(requestId);
                reject(new Error('Request timeout'));
            }, 10000);

            this.pendingRequests.set(requestId, {
                resolve: (data) => {
                    clearTimeout(timeout);
                    resolve(data);
                },
                reject: (error) => {
                    clearTimeout(timeout);
                    reject(error);
                }
            });

            this.ws.send(JSON.stringify(message));
        });
    }

    /**
     * Gets authentication token
     */
    async getAuthToken(port) {
        if (!port && !this.activePort) {
            return {
                success: false,
                error: 'Port not provided'
            };
        }

        const targetPort = port || this.activePort;

        try {
            if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
                const connectResult = await this.connectToApp(targetPort);
                if (!connectResult.success) {
                    return connectResult;
                }
            }

            const response = await this.sendMessage('request-token');

            if (response.token) {
                return {
                    success: true,
                    port: targetPort,
                    message: 'Token received successfully',
                    token: response.token,
                    data: response
                };
            } else {
                return {
                    success: false,
                    port: targetPort,
                    error: response.error || 'No token received',
                    data: response
                };
            }
        } catch (error) {
            return {
                success: false,
                port: targetPort,
                error: 'Failed to get token',
                details: error.message
            };
        }
    }

    /**
     * Adds connected site
     */
    async addConnectedSite(port, siteName) {
        if (!port && !this.activePort) {
            return {
                success: false,
                error: 'Port not provided'
            };
        }

        const targetPort = port || this.activePort;

        try {
            if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
                await this.connectToApp(targetPort);
            }

            const response = await this.sendMessage('add-site', { siteName });

            return {
                success: true,
                port: targetPort,
                message: 'Site added successfully',
                siteName: siteName,
                data: response
            };
        } catch (error) {
            return {
                success: false,
                port: targetPort,
                error: 'Failed to add site',
                details: error.message
            };
        }
    }

    /**
     * Checks authentication status
     */
    async checkAuth(port) {
        if (!port && !this.activePort) {
            return {
                success: false,
                error: 'Port not provided'
            };
        }

        const targetPort = port || this.activePort;

        try {
            if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
                await this.connectToApp(targetPort);
            }

            const response = await this.sendMessage('check-auth');

            return {
                success: true,
                port: targetPort,
                message: 'Authentication check successful',
                authenticated: response.authenticated || false,
                data: response
            };
        } catch (error) {
            return {
                success: false,
                port: targetPort,
                error: 'Authentication check failed',
                details: error.message
            };
        }
    }

    /**
     * Manually closes WebSocket connection
     */
    disconnect() {
        if (this.ws) {
            console.log('Manually disconnecting WebSocket');
            this.ws.close(1000, 'Manual disconnect'); // Normal closure
            this.ws = null;
            this.activePort = null;
        }

        // Reject all pending requests
        for (const [requestId, { reject }] of this.pendingRequests) {
            reject(new Error('Connection manually closed'));
        }
        this.pendingRequests.clear();
        this.reconnectAttempts = 0;
    }

    /**
     * Gets connection status
     */
    isConnected() {
        return this.ws && this.ws.readyState === WebSocket.OPEN;
    }

    /**
     * Gets active port
     */
    getActivePort() {
        return this.activePort;
    }

    async sendConnectMessageWithLoginWait(message) {
        return new Promise((resolve, reject) => {
            // Set up timeout
            const timeoutId = setTimeout(() => {
                this.pendingConnectionResolve = null;
                this.pendingConnectionReject = null;
                reject(new Error('Connection timeout - login took too long'));
            }, this.connectionTimeout);

            // Store resolve/reject for later use
            this.pendingConnectionResolve = (response) => {
                clearTimeout(timeoutId);
                this.pendingConnectionResolve = null;
                this.pendingConnectionReject = null;
                resolve(response);
            };

            this.pendingConnectionReject = (error) => {
                clearTimeout(timeoutId);
                this.pendingConnectionResolve = null;
                this.pendingConnectionReject = null;
                reject(error);
            };

            // Send the message
            const requestId = this.generateRequestId();
            message.requestId = requestId;

            if (this.ws && this.ws.readyState === WebSocket.OPEN) {
                this.ws.send(JSON.stringify(message));
                console.log('Connect message sent, waiting for response (possibly after login)...');
            } else {
                this.pendingConnectionReject(new Error('WebSocket not connected'));
            }
        });
    }

    async sendWebSocketMessageWithLoginSupport(message, timeout = this.connectionTimeout) {
        return new Promise((resolve, reject) => {
            const requestId = this.generateRequestId();
            message.requestId = requestId;

            // Use longer timeout for connect messages that might require login
            const timeoutId = setTimeout(() => {
                if (this.pendingRequests.has(requestId)) {
                    this.pendingRequests.delete(requestId);
                    reject(new Error('Request timeout - operation took too long (possibly waiting for login)'));
                }
            }, timeout);

            // Store in your existing pendingRequests map
            this.pendingRequests.set(requestId, {
                resolve: (data) => {
                    clearTimeout(timeoutId);
                    resolve(data);
                },
                reject: (error) => {
                    clearTimeout(timeoutId);
                    reject(error);
                }
            });

            if (this.ws && this.ws.readyState === WebSocket.OPEN) {
                this.ws.send(JSON.stringify(message));
                console.log('Connect message sent, waiting for response (may require login)...', requestId);
            } else {
                this.pendingRequests.delete(requestId);
                clearTimeout(timeoutId);
                reject(new Error('WebSocket not connected'));
            }
        });
    }

    /**
     * Launches app and seamlessly connects (for scenario 3)
     */
    async launchAndConnect() {
        try {
            console.log('Launching app and attempting seamless connection...');

            // First launch the app
            const launchResult = await this.launchApp();
            if (!launchResult.success) {
                return {
                    success: false,
                    error: 'App not found',
                    details: launchResult.error,
                    app_not_found: true,
                };
            }

            // Wait for app to start (give it some time)
            await new Promise(resolve => setTimeout(resolve, 3000));

            // Try to find active port with retries
            let activePortResult = null;
            const maxRetries = 10;
            const retryDelay = 2000;

            for (let i = 0; i < maxRetries; i++) {
                console.log(`Attempting to find active port (attempt ${i + 1}/${maxRetries})`);
                activePortResult = await this.findActivePort();

                if (activePortResult.success) {
                    console.log('Found active port:', activePortResult.port);
                    break;
                }

                if (i < maxRetries - 1) {
                    console.log(`Port not found, waiting ${retryDelay}ms before retry...`);
                    await new Promise(resolve => setTimeout(resolve, retryDelay));
                }
            }

            if (!activePortResult || !activePortResult.success) {
                return {
                    success: false,
                    error: 'App launched but WebSocket server not found',
                    details: 'Could not establish connection after app launch'
                };
            }

            // Now connect to the app
            const connectResult = await this.connectToApp(activePortResult.port);

            return {
                success: connectResult.success,
                message: connectResult.success ?
                    'App launched and connected successfully' :
                    (connectResult.userRejected ? 'Connection request denied by user' : 'App launched but connection failed'),
                port: activePortResult.port,
                token: connectResult.token,
                userRejected: connectResult.userRejected,
                launchResult,
                connectResult
            };

        } catch (error) {
            return {
                success: false,
                error: 'Launch and connect failed',
                details: error.message
            };
        }
    }
    /**
 * Resets connection state completely
 */
    resetConnectionState() {
        console.log('Resetting connection state');

        // Close WebSocket if open
        if (this.ws) {
            this.ws.close(1000, 'Resetting connection state');
            this.ws = null;
        }

        // Clear state
        this.activePort = null;
        this.isConnecting = false;
        this.reconnectAttempts = 0;

        // Clear pending connection promises
        if (this.pendingConnectionReject) {
            this.pendingConnectionReject(new Error('Connection state reset'));
        }
        this.pendingConnectionResolve = null;
        this.pendingConnectionReject = null;

        // Clear all pending requests
        for (const [requestId, { reject }] of this.pendingRequests) {
            reject(new Error('Connection state reset'));
        }
        this.pendingRequests.clear();
    }


    /**
 * Notifies connection listeners about events
 */
    notifyConnectionListeners(data) {
        console.log('Notifying connection listeners:', data);
        this.connectionListeners.forEach(listener => {
            try {
                listener(data);
            } catch (error) {
                console.error('Error in connection listener:', error);
            }
        });
    }

    /**
     * Adds a connection event listener
     */
    addConnectionListener(listener) {
        this.connectionListeners.push(listener);
    }

    /**
     * Removes a connection event listener
     */
    removeConnectionListener(listener) {
        const index = this.connectionListeners.indexOf(listener);
        if (index > -1) {
            this.connectionListeners.splice(index, 1);
        }
    }

    generateRequestId() {
        return Date.now().toString(36) + Math.random().toString(36).substr(2);
    }
}