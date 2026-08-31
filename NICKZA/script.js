/**
 * SpeakSmart — AI English Practice App
 * Main application logic
 */

// ═══════════════════════════════════════════════════════════════
//  State
// ═══════════════════════════════════════════════════════════════

const state = {
    isRecording: false,
    recognition: null,
    recordingTimer: null,
    recordingSeconds: 0,
    audioContext: null,
    analyser: null,
    animationFrame: null,
    audioStream: null,
};

const topics = [
    "Tell me about your favorite hobby and why you enjoy it.",
    "Describe your dream vacation destination and what you would do there.",
    "What is the most important lesson you have learned in life?",
    "If you could have dinner with any person, living or dead, who would it be and why?",
    "Describe your morning routine in detail.",
    "What are the advantages and disadvantages of social media?",
    "Tell me about a book or movie that changed your perspective.",
    "What would you do if you won a million dollars?",
    "Describe your hometown and what makes it special.",
    "What skills do you think are most important for success in the modern world?",
    "Talk about a challenge you overcame and what you learned from it.",
    "If you could change one thing about the world, what would it be?",
    "Describe your ideal job and why it appeals to you.",
    "What is your opinion on remote work versus office work?",
    "Tell me about a cultural tradition that is important to you.",
    "What are the biggest environmental issues facing the world today?",
    "Describe a meal you love to cook or eat, including the ingredients and preparation.",
    "What advice would you give to someone learning English for the first time?",
    "Talk about a technological invention that has had a big impact on your life.",
    "If you could live in any time period, which would you choose and why?",
    "Describe a person who has inspired you and explain why.",
    "What is your favorite way to spend a weekend?",
    "Describe a memorable experience from your school or college life.",
    "If you could learn any new skill instantly, what would you choose and why?",
    "What does success mean to you?",
    "Describe a perfect day from morning to night.",
    "How do you handle stress or difficult situations?",
    "What is one habit you would like to develop and why?",
    "Describe a place you have visited that you will never forget.",
    "What do you think life will be like 20 years from now?",
    "Describe your favorite place to relax and what you usually do there.",
    "Describe a funny or embarrassing moment you remember.",
    "What is one thing you are proud of achieving?",
    "What makes a good friend?",
    "Describe your favorite season and explain why you like it.",
    "What is something you would like to accomplish this year?",
    "How do you usually spend your free time?",
    "Describe a teacher who made a difference in your life.",
    "What is one decision that changed your life?",
    "If you could create your own mobile app, what would it do?",
    "What are three things you cannot live without?",
    "Describe your favorite childhood memory.",
    "What do you think makes a person happy?",
    "If you could become an expert in anything, what would you choose?",
    "Describe a day when everything went differently than you expected.",
    "What is one thing you would like to improve about yourself?",
    "Do you prefer working alone or working in a team? Why?",
    "What kind of person do you want to become in the future?",
    "If you had an extra hour every day, how would you use it?",
    "If you could meet your future self, what would you ask?"
];

// ═══════════════════════════════════════════════════════════════
//  DOM Elements
// ═══════════════════════════════════════════════════════════════

const $ = (id) => document.getElementById(id);

const els = {
    // Nav
    navTabs: document.querySelectorAll(".nav-tab"),
    tabContents: document.querySelectorAll(".tab-content"),

    // Practice
    topicText: $("topic-text"),
    btnNewRecording: $("btn-new-recording"),
    btnNewTopic: $("btn-new-topic"),
    btnRecord: $("btn-record"),
    recorderStatus: $("recorder-status"),
    recorderTimer: $("recorder-timer"),
    transcriptionArea: $("transcription-area"),
    transcriptionText: $("transcription-text"),
    btnClear: $("btn-clear"),
    btnAnalyze: $("btn-analyze"),
    textInput: $("text-input"),
    btnAnalyzeTyped: $("btn-analyze-typed"),
    loadingCard: $("loading-card"),
    resultsContainer: $("results-container"),
    scoreFill: $("score-fill"),
    scoreValue: $("score-value"),
    scoreTitle: $("score-title"),
    scoreFeedback: $("score-feedback"),
    scoreBadges: $("score-badges"),
    diffView: $("diff-view"),
    mistakesList: $("mistakes-list"),
    strengthsList: $("strengths-list"),
    btnTryAgain: $("btn-try-again"),
    waveformCanvas: $("waveform-canvas"),

    // Toast
    toast: $("toast"),
    toastIcon: $("toast-icon"),
    toastMessage: $("toast-message"),
};

// ═══════════════════════════════════════════════════════════════
//  Navigation
// ═══════════════════════════════════════════════════════════════

function initNavigation() {
    els.navTabs.forEach((tab) => {
        tab.addEventListener("click", () => {
            const target = tab.dataset.tab;
            els.navTabs.forEach((t) => t.classList.remove("active"));
            els.tabContents.forEach((c) => c.classList.remove("active"));
            tab.classList.add("active");
            const content = $(`tab-${target}`);
            if (content) content.classList.add("active");

        });
    });
}

// ═══════════════════════════════════════════════════════════════
//  Toast
// ═══════════════════════════════════════════════════════════════

function showToast(message, type = "success") {
    const icons = { success: "✓", error: "✕", info: "ℹ" };
    els.toastIcon.textContent = icons[type] || "✓";
    els.toastMessage.textContent = message;
    els.toast.className = "toast show";
    setTimeout(() => {
        els.toast.className = "toast";
    }, 3000);
}

// ═══════════════════════════════════════════════════════════════
//  Topics
// ═══════════════════════════════════════════════════════════════

function randomTopic() {
    const current = els.topicText.textContent;
    let next;
    do {
        next = topics[Math.floor(Math.random() * topics.length)];
    } while (next === current && topics.length > 1);
    els.topicText.textContent = next;
    els.topicText.style.animation = "none";
    void els.topicText.offsetHeight; // trigger reflow
    els.topicText.style.animation = "fadeIn 0.4s ease";
}

// ═══════════════════════════════════════════════════════════════
//  Voice Recording (Web Speech API)
// ═══════════════════════════════════════════════════════════════

function initSpeechRecognition() {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
        els.recorderStatus.textContent = "Speech recognition not supported. Please use Chrome or Edge.";
        els.btnRecord.disabled = true;
        return;
    }

    state.recognition = new SpeechRecognition();
    state.recognition.lang = "en-US";
    state.recognition.continuous = true;
    state.recognition.interimResults = true;

    let finalTranscript = "";

    state.recognition.onresult = (event) => {
        let interim = "";
        for (let i = event.resultIndex; i < event.results.length; i++) {
            const transcript = event.results[i][0].transcript;
            if (event.results[i].isFinal) {
                finalTranscript += transcript + " ";
            } else {
                interim += transcript;
            }
        }
        els.transcriptionText.textContent = finalTranscript + interim;
        els.transcriptionArea.style.display = "block";
    };

    state.recognition.onerror = (event) => {
        if (event.error === "no-speech") return;
        console.error("Speech recognition error:", event.error);
        stopRecording();

        if (event.error === "not-allowed") {
            showToast("Microphone access denied. Please allow microphone permission.", "error");
        } else if (event.error === "network") {
            showToast("The mic is blocked in this browser environment. Please use Chrome or Edge outside the embedded Electron browser, or type your text instead.", "error");
        } else {
            showToast("Microphone could not start. Please try again or use typed text.", "error");
        }
    };

    state.recognition.onend = () => {
        if (state.isRecording) {
            try { state.recognition.start(); } catch (e) { /* ignore */ }
        }
    };
}

async function ensureMicrophoneAccess() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        throw new Error("Microphone access is not supported in this browser.");
    }

    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    state.audioStream = stream;
    return stream;
}

async function startRecording() {
    if (!state.recognition) {
        showToast("Speech recognition not available", "error");
        return;
    }

    try {
        await ensureMicrophoneAccess();
    } catch (error) {
        console.error("Microphone permission error:", error);
        showToast("Please allow microphone access in Chrome or Edge, or use the type-to-speak option.", "error");
        return;
    }

    state.isRecording = true;
    els.btnRecord.classList.add("recording");
    els.btnRecord.querySelector(".mic-icon").style.display = "none";
    els.btnRecord.querySelector(".stop-icon").style.display = "flex";
    els.recorderStatus.textContent = "Listening... Speak now!";
    els.recorderTimer.style.display = "block";
    els.transcriptionText.textContent = "";
    els.transcriptionArea.style.display = "none";
    els.resultsContainer.style.display = "none";

    state.recordingSeconds = 0;
    updateTimer();
    state.recordingTimer = setInterval(() => {
        state.recordingSeconds++;
        updateTimer();
    }, 1000);

    try {
        state.recognition.start();
    } catch (e) {
        console.error("Could not start recognition:", e);
        showToast("Speech recognition is already starting. Please try again in a moment.", "error");
    }

    startWaveformAnimation();
}

function stopRecording() {
    state.isRecording = false;
    els.btnRecord.classList.remove("recording");
    els.btnRecord.querySelector(".mic-icon").style.display = "block";
    els.btnRecord.querySelector(".stop-icon").style.display = "none";
    els.recorderStatus.textContent = "Tap the microphone to start speaking";
    els.recorderTimer.style.display = "none";

    clearInterval(state.recordingTimer);

    if (state.audioStream) {
        state.audioStream.getTracks().forEach((track) => track.stop());
        state.audioStream = null;
    }

    if (state.recognition) {
        try { state.recognition.stop(); } catch (e) { /* ignore */ }
    }

    stopWaveformAnimation();

    const text = els.transcriptionText.textContent.trim();
    if (text) {
        els.transcriptionArea.style.display = "block";
    }
}

function updateTimer() {
    const mins = String(Math.floor(state.recordingSeconds / 60)).padStart(2, "0");
    const secs = String(state.recordingSeconds % 60).padStart(2, "0");
    els.recorderTimer.textContent = `${mins}:${secs}`;
}

// ═══════════════════════════════════════════════════════════════
//  Waveform Animation
// ═══════════════════════════════════════════════════════════════

function startWaveformAnimation() {
    const canvas = els.waveformCanvas;
    const ctx = canvas.getContext("2d");
    const W = canvas.width;
    const H = canvas.height;
    let phase = 0;

    function draw() {
        ctx.clearRect(0, 0, W, H);

        // Draw multiple wave layers
        const layers = [
            { color: "rgba(124, 92, 252, 0.6)", amp: 20, freq: 0.02, speed: 0.05 },
            { color: "rgba(0, 212, 170, 0.4)", amp: 15, freq: 0.03, speed: 0.03 },
            { color: "rgba(255, 77, 106, 0.3)", amp: 10, freq: 0.015, speed: 0.07 },
        ];

        layers.forEach((layer) => {
            ctx.beginPath();
            ctx.strokeStyle = layer.color;
            ctx.lineWidth = 2;
            for (let x = 0; x < W; x++) {
                const y = H / 2 + Math.sin(x * layer.freq + phase * layer.speed) * layer.amp * (state.isRecording ? 1 : 0.2);
                if (x === 0) ctx.moveTo(x, y);
                else ctx.lineTo(x, y);
            }
            ctx.stroke();
        });

        phase += 1;
        if (state.isRecording) {
            state.animationFrame = requestAnimationFrame(draw);
        }
    }

    draw();
}

function stopWaveformAnimation() {
    if (state.animationFrame) {
        cancelAnimationFrame(state.animationFrame);
        state.animationFrame = null;
    }
    // Draw idle waveform
    drawIdleWaveform();
}

function drawIdleWaveform() {
    const canvas = els.waveformCanvas;
    const ctx = canvas.getContext("2d");
    const W = canvas.width;
    const H = canvas.height;
    ctx.clearRect(0, 0, W, H);

    ctx.beginPath();
    ctx.strokeStyle = "rgba(124, 92, 252, 0.2)";
    ctx.lineWidth = 1.5;
    for (let x = 0; x < W; x++) {
        const y = H / 2 + Math.sin(x * 0.02) * 5;
        if (x === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
    }
    ctx.stroke();
}

// ═══════════════════════════════════════════════════════════════
//  Grammar Analysis
// ═══════════════════════════════════════════════════════════════

async function analyzeText(text) {
    if (!text.trim()) {
        showToast("Please record or type some text first", "error");
        return;
    }

    // Show loading
    els.loadingCard.style.display = "block";
    els.resultsContainer.style.display = "none";
    els.loadingCard.scrollIntoView({ behavior: "smooth", block: "center" });

    try {
        const response = await fetch("/api/analyze", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                text: text.trim(),
                difficulty: "medium",
            }),
        });

        const responseText = await response.text();
        let data;
        try {
            data = JSON.parse(responseText);
        } catch (parseError) {
            throw new Error(
                responseText.trim().startsWith("<!DOCTYPE")
                    ? "The app must be opened at http://localhost:5000, not directly as an HTML file."
                    : `Server returned an unexpected response (${response.status}).`
            );
        }

        if (!response.ok) {
            throw new Error(data.error || "Analysis failed");
        }

        displayResults(data, text.trim());
    } catch (error) {
        showToast(error.message || "Failed to analyze text", "error");
    } finally {
        els.loadingCard.style.display = "none";
    }
}

function displayResults(data, originalText) {
    // ── Score Circle ──
    const score = data.score || 0;
    els.scoreValue.textContent = score;

    // Animate circle
    const circumference = 326.73;
    const offset = circumference - (score / 100) * circumference;
    els.scoreFill.style.strokeDashoffset = circumference; // reset
    setTimeout(() => {
        els.scoreFill.style.strokeDashoffset = offset;
    }, 50);

    // Dynamic gradient color for score circle (inline SVG gradient)
    updateScoreGradient(score);

    // Score title
    if (score >= 90) els.scoreTitle.textContent = "🌟 Excellent!";
    else if (score >= 75) els.scoreTitle.textContent = "👏 Great Job!";
    else if (score >= 60) els.scoreTitle.textContent = "👍 Good Effort!";
    else if (score >= 40) els.scoreTitle.textContent = "💪 Keep Practicing!";
    else els.scoreTitle.textContent = "📚 Room to Improve";

    // Feedback
    els.scoreFeedback.textContent = data.overall_feedback || "";

    // Badges
    els.scoreBadges.innerHTML = "";
    if (score === 100) addBadge("Perfect Score! 🏆");
    if ((data.mistakes || []).length === 0) addBadge("No Mistakes ✨");
    if (originalText.split(" ").length > 30) addBadge("Long Response 📝");

    // ── Diff View ──
    renderDiffView(originalText, data.corrected_text || originalText, data.mistakes || []);

    // ── Mistakes ──
    const mistakes = data.mistakes || [];
    if (mistakes.length === 0) {
        els.mistakesList.innerHTML = '<p class="mistakes-empty">🎉 No mistakes found! Perfect grammar!</p>';
    } else {
        els.mistakesList.innerHTML = mistakes
            .map((m, i) => `
                <div class="mistake-item" style="animation-delay: ${i * 0.08}s">
                    <div class="mistake-header">
                        <span class="mistake-type">${escapeHtml(m.type || "grammar")}</span>
                        <span class="mistake-original">${escapeHtml(m.original)}</span>
                        <span class="mistake-arrow">→</span>
                        <span class="mistake-correction">${escapeHtml(m.correction)}</span>
                    </div>
                    <p class="mistake-explanation">${escapeHtml(m.explanation)}</p>
                </div>
            `).join("");
    }

    // ── Strengths ──
    const strengths = data.strengths || [];
    if (strengths.length > 0) {
        els.strengthsList.innerHTML = strengths
            .map((s) => `<div class="strength-item">${escapeHtml(s)}</div>`)
            .join("");
        $("strengths-card").style.display = "block";
    } else {
        $("strengths-card").style.display = "none";
    }

    // Show results
    els.resultsContainer.style.display = "block";
    els.resultsContainer.scrollIntoView({ behavior: "smooth", block: "start" });
}

function addBadge(text) {
    const badge = document.createElement("span");
    badge.className = "badge";
    badge.textContent = text;
    els.scoreBadges.appendChild(badge);
}

function renderDiffView(original, corrected, mistakes) {
    if (mistakes.length === 0) {
        els.diffView.innerHTML = `<span style="color: var(--success-color)">${escapeHtml(corrected)}</span>`;
        return;
    }

    // Simple diff: highlight corrections inline
    let html = escapeHtml(corrected);

    // Highlight each correction in the corrected text
    mistakes.forEach((m) => {
        const correctionEscaped = escapeHtml(m.correction);
        const idx = html.indexOf(correctionEscaped);
        if (idx !== -1) {
            html = html.substring(0, idx) +
                `<span class="diff-added">${correctionEscaped}</span>` +
                html.substring(idx + correctionEscaped.length);
        }
    });

    els.diffView.innerHTML = html;
}

function updateScoreGradient(score) {
    // Create or update SVG gradient definition
    let svgDefs = document.querySelector(".score-circle defs");
    if (!svgDefs) {
        svgDefs = document.createElementNS("http://www.w3.org/2000/svg", "defs");
        document.querySelector(".score-circle").prepend(svgDefs);
    }

    let color1, color2;
    if (score >= 80) { color1 = "#00d4aa"; color2 = "#00e8bb"; }
    else if (score >= 60) { color1 = "#ffaa2c"; color2 = "#ffcc00"; }
    else { color1 = "#ff4d6a"; color2 = "#ff6b8a"; }

    svgDefs.innerHTML = `
        <linearGradient id="scoreGradient" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" style="stop-color:${color1}"/>
            <stop offset="100%" style="stop-color:${color2}"/>
        </linearGradient>
    `;

    els.scoreFill.setAttribute("stroke", "url(#scoreGradient)");
}

// ═══════════════════════════════════════════════════════════════
//  Utilities
// ═══════════════════════════════════════════════════════════════

function escapeHtml(str) {
    if (!str) return "";
    const div = document.createElement("div");
    div.textContent = str;
    return div.innerHTML;
}

// ═══════════════════════════════════════════════════════════════
//  Event Listeners
// ═══════════════════════════════════════════════════════════════

function initEventListeners() {
    // Record button
    els.btnRecord.addEventListener("click", () => {
        if (state.isRecording) {
            stopRecording();
        } else {
            startRecording();
        }
    });

    // New topic
    els.btnNewTopic.addEventListener("click", randomTopic);

    // Refresh the page for a clean recording
    els.btnNewRecording.addEventListener("click", () => {
        window.location.reload();
    });

    // Clear transcription
    els.btnClear.addEventListener("click", () => {
        els.transcriptionText.textContent = "";
        els.transcriptionArea.style.display = "none";
        els.resultsContainer.style.display = "none";
    });

    // Analyze (voice)
    els.btnAnalyze.addEventListener("click", () => {
        analyzeText(els.transcriptionText.textContent);
    });

    // Analyze (typed)
    els.btnAnalyzeTyped.addEventListener("click", () => {
        analyzeText(els.textInput.value);
    });

    // Try again
    els.btnTryAgain.addEventListener("click", () => {
        els.resultsContainer.style.display = "none";
        els.transcriptionText.textContent = "";
        els.transcriptionArea.style.display = "none";
        els.textInput.value = "";
        randomTopic();
        window.scrollTo({ top: 0, behavior: "smooth" });
    });

    // Keyboard: Enter to analyze typed text
    els.textInput.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            analyzeText(els.textInput.value);
        }
    });
}

// ═══════════════════════════════════════════════════════════════
//  Initialization
// ═══════════════════════════════════════════════════════════════

function init() {
    initNavigation();
    initSpeechRecognition();
    initEventListeners();
    drawIdleWaveform();

}

document.addEventListener("DOMContentLoaded", init);

