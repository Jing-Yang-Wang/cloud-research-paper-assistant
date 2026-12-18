const API_BASE = "/api";

let documentId = null;

const serverStatus = document.getElementById("server-status");
const pdfFile = document.getElementById("pdf-file");
const uploadBtn = document.getElementById("upload-btn");
const uploadStatus = document.getElementById("upload-status");
const documentInfo = document.getElementById("document-info");

const question = document.getElementById("question");
const askBtn = document.getElementById("ask-btn");
const askStatus = document.getElementById("ask-status");

const resultSection = document.getElementById("result-section");
const answer = document.getElementById("answer");
const sources = document.getElementById("sources");

// Display status messages
function showMessage(element, message, type = "") {
    element.textContent = message;
    element.className = `message ${type}`;
}

// Send requests to the backend
async function apiRequest(path, options = {}, timeout = 90000) {
    const response = await fetch(`${API_BASE}${path}`, {
        ...options,
        signal: AbortSignal.timeout(timeout)
    });

    const data = await response.json();

    if (!response.ok) {
        throw new Error(
            typeof data.detail === "string"
                ? data.detail
                : `Request failed (${response.status})`
        );
    }

    return data;
}

// Check backend health
async function checkHealth() {
    try {
        const data = await apiRequest("/health", {}, 10000);

        if (data.status !== "ok") {
            throw new Error("Backend unavailable");
        }

        serverStatus.textContent = data.mock
            ? "● Mock Mode"
            : "● Online";

        serverStatus.className = "status online";
    } catch (error) {
        serverStatus.textContent = "● Offline";
        serverStatus.className = "status offline";
    }
}

// Wait for document processing
async function pollDocument(id) {
    const maxAttempts = 150;

    for (let i = 0; i < maxAttempts; i++) {
        const data = await apiRequest(`/documents/${id}`);

        if (data.status === "ready") {
            return data;
        }

        if (data.status === "failed") {
            throw new Error(data.error || "Document processing failed.");
        }

        showMessage(
            uploadStatus,
            "Processing PDF and generating embeddings...",
            "processing"
        );

        await new Promise(resolve => setTimeout(resolve, 2000));
    }

    throw new Error("Document processing timed out.");
}

// Upload PDF
async function uploadDocument() {
    const file = pdfFile.files[0];

    if (!file) {
        showMessage(uploadStatus, "Please select a PDF file.", "error");
        return;
    }

    if (!file.name.toLowerCase().endsWith(".pdf")) {
        showMessage(uploadStatus, "Only PDF files are supported.", "error");
        return;
    }

    if (file.size > 20 * 1024 * 1024) {
        showMessage(uploadStatus, "File exceeds the 20 MB limit.", "error");
        return;
    }

    documentId = null;

    uploadBtn.disabled = true;
    pdfFile.disabled = true;
    question.disabled = true;
    askBtn.disabled = true;

    documentInfo.hidden = true;
    resultSection.hidden = true;

    showMessage(askStatus, "");
    showMessage(uploadStatus, "Uploading PDF...", "processing");

    try {
        const formData = new FormData();
        formData.append("file", file);

        const data = await apiRequest("/documents", {
            method: "POST",
            body: formData
        });

        const document = await pollDocument(data.document_id);

        documentId = document.document_id;

        showMessage(
            uploadStatus,
            "Paper is ready for questions.",
            "success"
        );

        documentInfo.textContent =
            `${document.filename} | ` +
            `${document.page_count} page(s) | ` +
            `${document.chunk_count} text chunk(s)`;

        documentInfo.hidden = false;

        question.disabled = false;
        askBtn.disabled = false;

    } catch (error) {
        showMessage(uploadStatus, error.message, "error");
    } finally {
        uploadBtn.disabled = false;
        pdfFile.disabled = false;
    }
}

// Ask a question
async function askQuestion() {
    const text = question.value.trim();

    if (!documentId) {
        showMessage(askStatus, "Please upload a paper first.", "error");
        return;
    }

    if (!text) {
        showMessage(askStatus, "Please enter a question.", "error");
        return;
    }

    askBtn.disabled = true;
    uploadBtn.disabled = true;
    pdfFile.disabled = true;
    question.disabled = true;

    resultSection.hidden = true;

    showMessage(
        askStatus,
        "Retrieving relevant sources and generating an answer...",
        "processing"
    );

    try {
        const data = await apiRequest("/ask", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                document_id: documentId,
                question: text,
                top_k: 4
            })
        });

        renderAnswer(data);

        showMessage(
            askStatus,
            data.mock ? "Mock answer generated." : "Answer generated successfully.",
            "success"
        );

    } catch (error) {
        showMessage(askStatus, error.message, "error");
    } finally {
        askBtn.disabled = false;
        uploadBtn.disabled = false;
        pdfFile.disabled = false;
        question.disabled = false;
    }
}

// Safely render basic Markdown formatting
function renderMarkdown(container, text) {
    container.replaceChildren();

    const lines = String(text ?? "").split("\n");

    lines.forEach((line, index) => {
        const parts = line.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);

        parts.forEach(part => {
            if (part.startsWith("**") && part.endsWith("**")) {
                const strong = document.createElement("strong");
                strong.textContent = part.slice(2, -2);
                container.appendChild(strong);
            } else if (part.startsWith("`") && part.endsWith("`")) {
                const code = document.createElement("code");
                code.textContent = part.slice(1, -1);
                container.appendChild(code);
            } else {
                container.appendChild(
                    document.createTextNode(part)
                );
            }
        });

        if (index < lines.length - 1) {
            container.appendChild(document.createElement("br"));
        }
    });
}

// Display answer and source references
function renderAnswer(data) {
    renderMarkdown(answer, data.answer);
    sources.replaceChildren();

    if (!data.sources || data.sources.length === 0) {
        sources.textContent = "No source references available.";
    } else {
        data.sources.forEach((source, index) => {
            const card = document.createElement("div");
            card.className = "source-card";

            const heading = document.createElement("h4");
            heading.textContent =
                `Source ${index + 1} · Page ${source.page}`;

            const score = document.createElement("p");

            if (Number.isFinite(source.rerank_score)) {
                score.textContent =
                    `Reranker relevance: ${(source.rerank_score * 100).toFixed(1)}%`;
            } else {
                score.textContent =
                    `Vector similarity: ${(source.score * 100).toFixed(1)}%`;
            }

            const content = document.createElement("p");
            content.textContent = source.text;

            card.append(heading, score, content);
            sources.appendChild(card);
        });
    }

    resultSection.hidden = false;
}

// Event listeners
uploadBtn.addEventListener("click", uploadDocument);
askBtn.addEventListener("click", askQuestion);

// Initial backend health check
checkHealth();
setInterval(checkHealth, 30000);