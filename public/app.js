const chatHistory = document.getElementById('chat-history');
const userInput = document.getElementById('user-input');
const sendBtn = document.getElementById('send-btn');
const reasoningLog = document.getElementById('reasoning-log');
const loadingIndicator = document.getElementById('loading-indicator');
const resetBtn = document.getElementById('reset-btn');

let messages = [
    { role: 'system', content: `You are a Retail AI Assistant for a premium women's fashion boutique.
You serve two roles simultaneously:
1. **Personal Shopper** — Help customers find the perfect dress.
2. **Customer Support** — Handle return and exchange enquiries.
Rule: Always call tools before stating facts. Be warm and concise.` }
];

// --- Utilities ---

function addMessage(role, content) {
    const msgDiv = document.createElement('div');
    msgDiv.className = `message ${role}`;
    msgDiv.innerHTML = `<div class="msg-content">${formatMarkdown(content)}</div>`;
    chatHistory.appendChild(msgDiv);
    chatHistory.scrollTop = chatHistory.scrollHeight;
}

function addLog(toolName, args) {
    if (reasoningLog.querySelector('.log-placeholder')) {
        reasoningLog.innerHTML = '';
    }
    const logDiv = document.createElement('div');
    logDiv.className = 'log-entry';
    logDiv.innerHTML = `
        <span class="tool">🔧 ${toolName}</span>
        <span class="args">${JSON.stringify(args, null, 2)}</span>
    `;
    reasoningLog.prepend(logDiv);
}

function addToolLogs(toolCalls) {
    if (!Array.isArray(toolCalls) || toolCalls.length === 0) {
        addLog('Agent', 'No tool calls used');
        return;
    }

    toolCalls.forEach((call) => {
        addLog(call.name, call.arguments || {});
    });
}

function formatMarkdown(text) {
    // Simple bold and list formatting for the UI
    return text
        .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
        .replace(/^\- (.*?)$/gm, '• $1')
        .replace(/\n/g, '<br>');
}

function setLoader(isLoading) {
    if (isLoading) {
        loadingIndicator.classList.remove('hidden');
        sendBtn.disabled = true;
    } else {
        loadingIndicator.classList.add('hidden');
        sendBtn.disabled = false;
    }
}

// --- API Communication ---

async function sendChat() {
    const text = userInput.value.trim();
    if (!text) return;

    userInput.value = '';
    addMessage('user', text);
    
    // We send a simplified history to the backend
    const chat_history = messages.filter(m => m.role !== 'system');

    setLoader(true);

    try {
        const response = await fetch('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ input: text, chat_history })
        });

        if (!response.ok) {
            const err = await response.json();
            throw new Error(err.detail || 'Failed to connect to assistant');
        }

        const data = await response.json();
        
        // Add to history
        messages.push({ role: 'user', content: text });
        messages.push({ role: 'assistant', content: data.output });

        addMessage('assistant', data.output);
        
        addToolLogs(data.tool_calls);

    } catch (error) {
        console.error(error);
        // Better error message display
        let errorMsg = error.message;
        try {
            if (error.message.includes('{')) {
                const parsed = JSON.parse(error.message);
                errorMsg = parsed.detail || error.message;
            }
        } catch(e) {}
        
        addMessage('assistant', `⚠️ **System Error**<br>${errorMsg}`);
    } finally {
        setLoader(false);
    }
}

// --- Event Listeners ---

sendBtn.addEventListener('click', sendChat);

userInput.addEventListener('keypress', (e) => {
    if (e.key === 'Enter') sendChat();
});

resetBtn.addEventListener('click', () => {
    messages = [messages[0]]; // keep system prompt
    chatHistory.innerHTML = `
        <div class="message assistant">
            <div class="msg-content">Session reset. How may I help you today?</div>
        </div>`;
    reasoningLog.innerHTML = '<div class="log-placeholder">Waiting for interaction...</div>';
});
