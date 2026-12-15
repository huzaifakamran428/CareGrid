let accessToken = null;
let swaggerUI = null;

const sessionStatus = document.getElementById("session-status");
const loginMessage = document.getElementById("login-message");

const groups = {
    "Authentication": /\/api\/(login|logout)\//,
    "NGO Management": /\/api\/(ngos|profile|dashboard)\//,
    "Beneficiaries": /\/api\/(beneficiaries|applications)\//,
    "Digital ID": /digital-id/,
    "Licensing": /renew/,
    "Documents": /\/api\/documents\//,
    "Participants": /\/api\/participants\//,
    "Database": /\/api\/database\//,
    "Audit": /\/api\/history\//
};

// Initialize Swagger UI
swaggerUI = SwaggerUIBundle({
    url: "/api/schema/",
    dom_id: "#swagger-ui",
    deepLinking: true,
    filter: true,
    docExpansion: "list",
    displayRequestDuration: true,
    persistAuthorization: false,
    defaultModelsExpandDepth: -1,
    validatorUrl: null,

    requestInterceptor: (request) => {
        const url = new URL(request.url, window.location.origin);

        if (
            accessToken &&
            url.origin === window.location.origin &&
            url.pathname.startsWith("/api/") &&
            url.pathname !== "/api/login/" &&
            url.pathname !== "/api/schema/"
        ) {
            request.headers.Authorization = `Bearer ${accessToken}`;
        }

        return request;
    }
});

// Login and automatic authorization
document.getElementById("login-form")
    .addEventListener("submit", async (event) => {
        event.preventDefault();

        if (accessToken) {
            loginMessage.textContent = "Please logout before switching accounts.";
            return;
        }

        const username = document.getElementById("username").value;
        const password = document.getElementById("password").value;

        loginMessage.textContent = "Authenticating...";

        try {
            const response = await fetch("/api/login/", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({ username, password })
            });

            const data = await response.json();

            if (!response.ok || !data.token) {
                throw new Error(data.detail || "Login failed");
            }

            accessToken = data.token;

            swaggerUI.preauthorizeApiKey(
                "bearerAuth",
                accessToken
            );

            sessionStatus.textContent =
                `${username} | ${data.role}`;

            loginMessage.style.color = "#087e70";
            loginMessage.textContent =
                "Login successful. API requests are authorized.";

        } catch (error) {
            loginMessage.style.color = "#b91c1c";
            loginMessage.textContent = error.message;
        } finally {
            document.getElementById("password").value = "";
        }
    });

// Logout
document.getElementById("logout-btn")
    .addEventListener("click", async () => {
        if (!accessToken) {
            loginMessage.textContent = "No active session.";
            return;
        }

        try {
            const response = await fetch("/api/logout/", {
                method: "POST",
                headers: {
                    Authorization: `Bearer ${accessToken}`
                }
            });

            if (!response.ok && response.status !== 401) {
                throw new Error("Logout failed. Please try again.");
            }

            accessToken = null;
            document.getElementById("database-results").replaceChildren();
            document.getElementById("database-message").textContent = "Login as System Admin.";

            swaggerUI.authActions.logout(["bearerAuth"]);

            sessionStatus.textContent = "Not authenticated";

            loginMessage.style.color = "#087e70";
            loginMessage.textContent = "Logged out successfully.";

            document.getElementById("login-form").reset();

        } catch (error) {
            loginMessage.style.color = "#b91c1c";
            loginMessage.textContent = error.message;
        }
    });

// Sidebar navigation
let selectedGroup = "";

function filterEndpoints() {
    document.querySelectorAll(".opblock").forEach(block => {
        const pathElement = block.querySelector(".opblock-summary-path");
        const path = pathElement?.textContent || "";

        const visible =
            !selectedGroup ||
            groups[selectedGroup]?.test(path);

        block.style.display = visible ? "" : "none";
    });

    document.querySelectorAll(".opblock-tag-section")
        .forEach(section => {
            const blocks = [...section.querySelectorAll(".opblock")];

            section.style.display =
                selectedGroup &&
                blocks.length &&
                blocks.every(block => block.style.display === "none")
                    ? "none"
                    : "";
        });
}

document.querySelectorAll("#navigation button")
    .forEach(button => {
        button.addEventListener("click", () => {
            document.querySelectorAll("#navigation button")
                .forEach(item => item.classList.remove("active"));

            button.classList.add("active");
           selectedGroup = button.dataset.group;

const databasePanel = document.getElementById("database-panel");
const apiPanel = document.querySelector(".api-panel");

if (selectedGroup === "Database") {
    databasePanel.hidden = false;
    apiPanel.hidden = true;

    loadDatabase();

    databasePanel.scrollIntoView({
        behavior: "smooth"
    });
} else {
    databasePanel.hidden = true;
    apiPanel.hidden = false;

    filterEndpoints();

    apiPanel.scrollIntoView({
        behavior: "smooth"
    });
}
        });
    });

const observer = new MutationObserver(filterEndpoints);

observer.observe(document.getElementById("swagger-ui"), {
    childList: true,
    subtree: true
});
let databaseRequest = 0;
async function loadDatabase() {
    const requestId = ++databaseRequest;
    const results = document.getElementById("database-results");
    const message = document.getElementById("database-message");
    results.replaceChildren();
    if (!accessToken) { message.textContent = "Login as System Admin."; return; }
    const token = accessToken;
    message.textContent = "Loading live database counts...";
    try {
        const response = await fetch("/api/database/overview/", {headers: {Authorization: `Bearer ${token}`}});
        if (requestId !== databaseRequest || token !== accessToken) return;
        if (!response.ok) throw new Error(response.status === 403 ? "System Admin access required." : "Database request failed: " + response.status);
        const data = await response.json();
        if (requestId !== databaseRequest || token !== accessToken) return;
        for (const db of data.databases) {
            const card = document.createElement("section");
            card.className = "database-card";
            const heading = document.createElement("h3");
            heading.textContent = db.module;
            card.append(heading);
            const detail = document.createElement("p");
            detail.textContent = db.database + " | " + db.status;
            card.append(detail);
            for (const [name, count] of Object.entries(db.counts)) {
                const row = document.createElement("p");
                row.textContent = name + ": " + count;
                card.append(row);
            }
            results.append(card);
        }
        message.textContent = "Database overview loaded.";
    } catch (error) {
        if (requestId === databaseRequest && token === accessToken) message.textContent = error.message;
    }
}
document.getElementById("database-refresh").addEventListener("click", loadDatabase);
