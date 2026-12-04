/* =========================================
   STUDENT MANAGEMENT SYSTEM - FRONTEND JS
   Safe DOM rendering, CSRF & API handling
   ========================================= */

(function () {
    "use strict";

    const NAME_REGEX = /^[A-Za-z][A-Za-z .'-]{1,99}$/;
    const CITY_REGEX = /^[A-Za-z][A-Za-z .'-]{1,99}$/;
    const DEPARTMENT_REGEX = /^[A-Za-z][A-Za-z0-9 &.'/-]{1,99}$/;

    let allStudents = [];
    let csrfToken = "";
    let authEnabled = false;
    let pendingDeleteId = null;
    let toastTimer = null;

    // ===============================
    // HELPERS: API & NOTIFICATIONS
    // ===============================

    function setBanner(elementId, message, type) {
        const banner = document.getElementById(elementId);
        if (!banner) return;

        if (!message) {
            banner.textContent = "";
            banner.className = "status-banner is-hidden";
            return;
        }

        banner.textContent = message;
        banner.className = `status-banner ${type || "info"}`;
    }

    function showToast(message, type) {
        const toast = document.getElementById("global-toast");
        if (!toast) return;

        if (toastTimer) {
            clearTimeout(toastTimer);
        }

        toast.textContent = message;
        toast.className = `toast ${type || "info"}`;

        toastTimer = setTimeout(function () {
            toast.className = "toast is-hidden";
            toast.textContent = "";
        }, 4000);
    }

    async function apiFetch(url, options) {
        const config = Object.assign({}, options || {});
        const method = (config.method || "GET").toUpperCase();
        const headers = Object.assign({}, config.headers || {});

        if (config.body && !headers["Content-Type"]) {
            headers["Content-Type"] = "application/json";
        }

        if (["POST", "PUT", "PATCH", "DELETE"].includes(method) && csrfToken) {
            headers["X-CSRF-Token"] = csrfToken;
        }

        config.headers = headers;
        config.credentials = "same-origin";

        const response = await fetch(url, config);
        let data = null;

        try {
            data = await response.json();
        } catch (_err) {
            data = { success: false, message: "Unexpected server response." };
        }

        if (response.status === 401 && authEnabled) {
            showLoginView("Session expired. Please sign in again.", "error");
        }

        return { response: response, data: data };
    }

    function validateStudentFields(fields) {
        const { name, ageRaw, gender, city, department } = fields;

        if (!name || ageRaw === "" || !gender || !city || !department) {
            return "Please fill all required fields.";
        }

        const age = Number(ageRaw);
        if (!Number.isInteger(age) || age < 5 || age > 100) {
            return "Age must be a whole number between 5 and 100.";
        }

        if (!NAME_REGEX.test(name)) {
            return "Name must be 2-100 characters and start with a letter.";
        }

        if (!CITY_REGEX.test(city)) {
            return "City must be 2-100 characters and start with a letter.";
        }

        if (!DEPARTMENT_REGEX.test(department)) {
            return "Department must be 2-100 characters and start with a letter.";
        }

        return null;
    }

    // ===============================
    // AUTHENTICATION VIEWS
    // ===============================

    function showLoginView(message, type) {
        const loginView = document.getElementById("login-view");
        const appShell = document.getElementById("app-shell");

        if (loginView) loginView.classList.remove("is-hidden");
        if (appShell) appShell.classList.add("is-hidden");
        setBanner("login-message", message || "", type || "info");
    }

    function showAppShell(username) {
        const loginView = document.getElementById("login-view");
        const appShell = document.getElementById("app-shell");
        const authBox = document.getElementById("auth-user-box");
        const usernameLabel = document.getElementById("auth-username-label");

        if (loginView) loginView.classList.add("is-hidden");
        if (appShell) appShell.classList.remove("is-hidden");

        if (authEnabled && authBox && usernameLabel) {
            authBox.classList.remove("is-hidden");
            usernameLabel.textContent = `Signed in as: ${username || "admin"}`;
        } else if (authBox) {
            authBox.classList.add("is-hidden");
        }
    }

    async function checkAuthAndInit() {
        try {
            const { response, data } = await apiFetch("/api/auth/status");
            if (!response.ok) {
                showToast("Unable to verify session status.", "error");
                return;
            }

            authEnabled = Boolean(data.auth_enabled);
            csrfToken = data.csrf_token || "";

            if (authEnabled && !data.authenticated) {
                showLoginView("", "info");
                return;
            }

            showAppShell(data.username);
            await loadStudents();
        } catch (error) {
            console.error("Initialization error:", error);
            showAppShell(null);
            setBanner("view-message", "Unable to connect to the Flask server.", "error");
        }
    }

    // ===============================
    // SIDEBAR & SECTION NAVIGATION
    // ===============================

    function closeMobileSidebar() {
        const sidebar = document.getElementById("sidebar");
        const backdrop = document.getElementById("sidebar-backdrop");
        const toggleBtn = document.getElementById("menu-toggle-btn");

        if (sidebar) sidebar.classList.remove("open");
        if (backdrop) backdrop.classList.add("is-hidden");
        if (toggleBtn) toggleBtn.setAttribute("aria-expanded", "false");
    }

    function openMobileSidebar() {
        const sidebar = document.getElementById("sidebar");
        const backdrop = document.getElementById("sidebar-backdrop");
        const toggleBtn = document.getElementById("menu-toggle-btn");

        if (sidebar) sidebar.classList.add("open");
        if (backdrop) backdrop.classList.remove("is-hidden");
        if (toggleBtn) toggleBtn.setAttribute("aria-expanded", "true");
    }

    function showSection(sectionId) {
        const sections = document.querySelectorAll(".content-section");
        sections.forEach(function (section) {
            section.classList.remove("active");
        });

        const selectedSection = document.getElementById(sectionId);
        if (selectedSection) {
            selectedSection.classList.add("active");
        }

        const navButtons = document.querySelectorAll(".nav-link");
        navButtons.forEach(function (button) {
            const isMatch = button.getAttribute("data-section") === sectionId;
            button.classList.toggle("active", isMatch);
        });

        closeMobileSidebar();

        if (sectionId === "view-section") {
            loadStudents();
        }
    }

    // ===============================
    // LOAD & RENDER STUDENTS (XSS-SAFE)
    // ===============================

    async function loadStudents() {
        setBanner("view-message", "", "info");

        try {
            const { response, data } = await apiFetch("/api/students");
            if (!response.ok) {
                setBanner(
                    "view-message",
                    data.message || "Failed to load students.",
                    "error"
                );
                return;
            }

            allStudents = Array.isArray(data) ? data : [];
            updateDashboard(allStudents);
            applyQuickFilter();
        } catch (error) {
            console.error("Error loading students:", error);
            setBanner("view-message", "Unable to connect to the server.", "error");
        }
    }

    function updateDashboard(students) {
        const totalEl = document.getElementById("total-students");
        const maleEl = document.getElementById("male-students");
        const femaleEl = document.getElementById("female-students");
        const deptEl = document.getElementById("total-departments");

        const maleCount = students.filter(function (s) {
            return String(s.gender || "").trim().toLowerCase() === "male";
        }).length;

        const femaleCount = students.filter(function (s) {
            return String(s.gender || "").trim().toLowerCase() === "female";
        }).length;

        const deptSet = new Set(
            students
                .map(function (s) {
                    return String(s.department || "").trim().toLowerCase();
                })
                .filter(Boolean)
        );

        if (totalEl) totalEl.textContent = String(students.length);
        if (maleEl) maleEl.textContent = String(maleCount);
        if (femaleEl) femaleEl.textContent = String(femaleCount);
        if (deptEl) deptEl.textContent = String(deptSet.size);
    }

    function createActionButtons(student) {
        const wrapper = document.createElement("div");
        wrapper.className = "row-actions";

        const editBtn = document.createElement("button");
        editBtn.type = "button";
        editBtn.className = "table-btn table-btn-edit";
        editBtn.textContent = "Edit";
        editBtn.addEventListener("click", function () {
            populateUpdateForm(student);
            showSection("update-section");
        });

        const deleteBtn = document.createElement("button");
        deleteBtn.type = "button";
        deleteBtn.className = "table-btn table-btn-delete";
        deleteBtn.textContent = "Delete";
        deleteBtn.addEventListener("click", function () {
            openDeleteModal(student.student_id, student.name);
        });

        wrapper.appendChild(editBtn);
        wrapper.appendChild(deleteBtn);
        return wrapper;
    }

    function displayStudents(students) {
        const tableBody = document.getElementById("student-table-body");
        if (!tableBody) return;

        tableBody.textContent = "";

        if (students.length === 0) {
            const emptyRow = document.createElement("tr");
            const emptyCell = document.createElement("td");
            emptyCell.colSpan = 7;
            emptyCell.className = "empty-cell";
            emptyCell.textContent = "No students match your current view.";
            emptyRow.appendChild(emptyCell);
            tableBody.appendChild(emptyRow);
            return;
        }

        students.forEach(function (student) {
            const row = document.createElement("tr");

            const columns = [
                { label: "ID", value: student.student_id },
                { label: "Name", value: student.name },
                { label: "Age", value: student.age },
                { label: "Gender", value: student.gender },
                { label: "City", value: student.city },
                { label: "Department", value: student.department },
            ];

            columns.forEach(function (col) {
                const cell = document.createElement("td");
                cell.setAttribute("data-label", col.label);
                cell.textContent = String(col.value ?? "");
                row.appendChild(cell);
            });

            const actionCell = document.createElement("td");
            actionCell.setAttribute("data-label", "Actions");
            actionCell.appendChild(createActionButtons(student));
            row.appendChild(actionCell);

            tableBody.appendChild(row);
        });
    }

    function applyQuickFilter() {
        const input = document.getElementById("quick-filter-input");
        const query = input ? input.value.trim().toLowerCase() : "";

        if (!query) {
            displayStudents(allStudents);
            return;
        }

        const filtered = allStudents.filter(function (student) {
            const haystack = [
                student.student_id,
                student.name,
                student.gender,
                student.city,
                student.department,
            ]
                .join(" ")
                .toLowerCase();
            return haystack.includes(query);
        });

        displayStudents(filtered);
    }

    function renderSearchCards(students) {
        const container = document.getElementById("search-result");
        if (!container) return;

        container.textContent = "";

        students.forEach(function (student) {
            const card = document.createElement("article");
            card.className = "card result-card";

            const heading = document.createElement("h3");
            heading.textContent = student.name;
            card.appendChild(heading);

            const details = [
                `ID: ${student.student_id}`,
                `Age: ${student.age}`,
                `Gender: ${student.gender}`,
                `City: ${student.city}`,
                `Department: ${student.department}`,
            ];

            details.forEach(function (line) {
                const p = document.createElement("p");
                p.textContent = line;
                card.appendChild(p);
            });

            card.appendChild(createActionButtons(student));
            container.appendChild(card);
        });
    }

    // ===============================
    // UPDATE HELPERS & DELETE MODAL
    // ===============================

    function populateUpdateForm(student) {
        document.getElementById("update-id").value = student.student_id;
        document.getElementById("update-name").value = student.name;
        document.getElementById("update-age").value = student.age;
        document.getElementById("update-gender").value = student.gender;
        document.getElementById("update-city").value = student.city;
        document.getElementById("update-department").value = student.department;
        setBanner("update-message", `Loaded student #${student.student_id}.`, "info");
    }

    function openDeleteModal(studentId, studentName) {
        pendingDeleteId = studentId;
        const modal = document.getElementById("confirm-modal");
        const text = document.getElementById("confirm-modal-text");

        if (text) {
            text.textContent = studentName
                ? `Are you sure you want to delete ${studentName} (ID #${studentId})?`
                : `Are you sure you want to delete student ID #${studentId}?`;
        }
        if (modal) modal.classList.remove("is-hidden");
    }

    function closeDeleteModal() {
        pendingDeleteId = null;
        const modal = document.getElementById("confirm-modal");
        if (modal) modal.classList.add("is-hidden");
    }

    async function performDelete(studentId, bannerId) {
        try {
            const { response, data } = await apiFetch(`/api/students/${studentId}`, {
                method: "DELETE",
            });

            if (!response.ok) {
                const msg = data.message || "Failed to delete student.";
                if (bannerId) setBanner(bannerId, msg, "error");
                showToast(msg, "error");
                return false;
            }

            const successMsg = data.message || "Student deleted successfully!";
            if (bannerId) setBanner(bannerId, successMsg, "success");
            showToast(successMsg, "success");
            await loadStudents();
            return true;
        } catch (error) {
            console.error("Delete error:", error);
            if (bannerId) setBanner(bannerId, "Unable to connect to server.", "error");
            showToast("Unable to connect to server.", "error");
            return false;
        }
    }

    // ===============================
    // EVENT LISTENERS
    // ===============================

    function bindEvents() {
        // Navigation links
        document.querySelectorAll(".nav-link").forEach(function (button) {
            button.addEventListener("click", function () {
                const sectionId = button.getAttribute("data-section");
                if (sectionId) showSection(sectionId);
            });
        });

        // Mobile drawer toggle
        const menuToggleBtn = document.getElementById("menu-toggle-btn");
        const backdrop = document.getElementById("sidebar-backdrop");
        if (menuToggleBtn) {
            menuToggleBtn.addEventListener("click", function () {
                const sidebar = document.getElementById("sidebar");
                if (sidebar && sidebar.classList.contains("open")) {
                    closeMobileSidebar();
                } else {
                    openMobileSidebar();
                }
            });
        }
        if (backdrop) {
            backdrop.addEventListener("click", closeMobileSidebar);
        }

        document.addEventListener("keydown", function (event) {
            if (event.key === "Escape") {
                closeMobileSidebar();
                closeDeleteModal();
            }
        });

        // Refresh & Quick Filter
        const refreshBtn = document.getElementById("refresh-btn");
        if (refreshBtn) {
            refreshBtn.addEventListener("click", loadStudents);
        }

        const quickFilterInput = document.getElementById("quick-filter-input");
        if (quickFilterInput) {
            quickFilterInput.addEventListener("input", applyQuickFilter);
        }

        // Login Form
        const loginForm = document.getElementById("login-form");
        if (loginForm) {
            loginForm.addEventListener("submit", async function (event) {
                event.preventDefault();
                setBanner("login-message", "", "info");

                const username = document.getElementById("login-username").value.trim();
                const password = document.getElementById("login-password").value;

                if (!username || !password) {
                    setBanner("login-message", "Please enter username and password.", "error");
                    return;
                }

                try {
                    const { response, data } = await apiFetch("/api/auth/login", {
                        method: "POST",
                        body: JSON.stringify({ username: username, password: password }),
                    });

                    if (!response.ok) {
                        setBanner("login-message", data.message || "Sign in failed.", "error");
                        return;
                    }

                    csrfToken = data.csrf_token || csrfToken;
                    loginForm.reset();
                    showAppShell(data.username);
                    await loadStudents();
                } catch (error) {
                    console.error("Login error:", error);
                    setBanner("login-message", "Unable to connect to server.", "error");
                }
            });
        }

        // Logout Button
        const logoutBtn = document.getElementById("logout-btn");
        if (logoutBtn) {
            logoutBtn.addEventListener("click", async function () {
                try {
                    const { data } = await apiFetch("/api/auth/logout", { method: "POST" });
                    csrfToken = data.csrf_token || csrfToken;
                } catch (_err) {
                    // Proceed to login view even if request fails
                }
                showLoginView("Signed out successfully.", "info");
            });
        }

        // Add Student Form
        const studentForm = document.getElementById("student-form");
        if (studentForm) {
            studentForm.addEventListener("submit", async function (event) {
                event.preventDefault();
                setBanner("add-message", "", "info");

                const name = document.getElementById("student-name").value.trim();
                const ageRaw = document.getElementById("student-age").value.trim();
                const gender = document.getElementById("student-gender").value;
                const city = document.getElementById("student-city").value.trim();
                const department = document.getElementById("student-department").value.trim();

                const errorMsg = validateStudentFields({
                    name: name,
                    ageRaw: ageRaw,
                    gender: gender,
                    city: city,
                    department: department,
                });

                if (errorMsg) {
                    setBanner("add-message", errorMsg, "error");
                    return;
                }

                try {
                    const { response, data } = await apiFetch("/api/students", {
                        method: "POST",
                        body: JSON.stringify({
                            name: name,
                            age: Number(ageRaw),
                            gender: gender,
                            city: city,
                            department: department,
                        }),
                    });

                    if (!response.ok) {
                        setBanner("add-message", data.message || "Failed to add student.", "error");
                        return;
                    }

                    setBanner(
                        "add-message",
                        `${data.message} (Assigned ID: ${data.student_id})`,
                        "success"
                    );
                    showToast("Student added successfully!", "success");
                    studentForm.reset();
                    await loadStudents();
                } catch (error) {
                    console.error("Add student error:", error);
                    setBanner("add-message", "Unable to connect to Flask server.", "error");
                }
            });
        }

        // Search by ID Form
        const searchIdForm = document.getElementById("search-id-form");
        if (searchIdForm) {
            searchIdForm.addEventListener("submit", async function (event) {
                event.preventDefault();
                setBanner("search-message", "", "info");
                const resultContainer = document.getElementById("search-result");
                if (resultContainer) resultContainer.textContent = "";

                const id = Number(document.getElementById("search-id").value);
                if (!Number.isInteger(id) || id <= 0) {
                    setBanner("search-message", "Please enter a valid positive student ID.", "error");
                    return;
                }

                try {
                    const { response, data } = await apiFetch(`/api/students/${id}`);
                    if (!response.ok) {
                        setBanner("search-message", data.message || "Student not found.", "error");
                        return;
                    }
                    renderSearchCards([data]);
                } catch (error) {
                    console.error("Search by ID error:", error);
                    setBanner("search-message", "Unable to connect to server.", "error");
                }
            });
        }

        // Search by Name Form
        const searchNameForm = document.getElementById("search-name-form");
        if (searchNameForm) {
            searchNameForm.addEventListener("submit", async function (event) {
                event.preventDefault();
                setBanner("search-message", "", "info");
                const resultContainer = document.getElementById("search-result");
                if (resultContainer) resultContainer.textContent = "";

                const nameQuery = document.getElementById("search-input").value.trim();
                if (!nameQuery) {
                    setBanner("search-message", "Please enter a student name.", "error");
                    return;
                }

                try {
                    const { response, data } = await apiFetch(
                        `/api/students/search?name=${encodeURIComponent(nameQuery)}`
                    );
                    if (!response.ok) {
                        setBanner("search-message", data.message || "Search failed.", "error");
                        return;
                    }
                    if (!Array.isArray(data) || data.length === 0) {
                        setBanner("search-message", "No matching students found.", "info");
                        return;
                    }
                    renderSearchCards(data);
                } catch (error) {
                    console.error("Search by name error:", error);
                    setBanner("search-message", "Unable to connect to server.", "error");
                }
            });
        }

        // Update Lookup Form
        const updateLoadForm = document.getElementById("update-load-form");
        if (updateLoadForm) {
            updateLoadForm.addEventListener("submit", async function (event) {
                event.preventDefault();
                setBanner("update-message", "", "info");

                const id = Number(document.getElementById("update-id").value);
                if (!Number.isInteger(id) || id <= 0) {
                    setBanner("update-message", "Please enter a valid student ID.", "error");
                    return;
                }

                try {
                    const { response, data } = await apiFetch(`/api/students/${id}`);
                    if (!response.ok) {
                        setBanner("update-message", data.message || "Student ID not found.", "error");
                        return;
                    }
                    populateUpdateForm(data);
                } catch (error) {
                    console.error("Load student error:", error);
                    setBanner("update-message", "Unable to connect to server.", "error");
                }
            });
        }

        // Update Submit Form
        const updateForm = document.getElementById("update-form");
        if (updateForm) {
            updateForm.addEventListener("submit", async function (event) {
                event.preventDefault();
                setBanner("update-message", "", "info");

                const id = Number(document.getElementById("update-id").value);
                if (!Number.isInteger(id) || id <= 0) {
                    setBanner("update-message", "Please enter a valid student ID.", "error");
                    return;
                }

                const name = document.getElementById("update-name").value.trim();
                const ageRaw = document.getElementById("update-age").value.trim();
                const gender = document.getElementById("update-gender").value;
                const city = document.getElementById("update-city").value.trim();
                const department = document.getElementById("update-department").value.trim();

                const errorMsg = validateStudentFields({
                    name: name,
                    ageRaw: ageRaw,
                    gender: gender,
                    city: city,
                    department: department,
                });

                if (errorMsg) {
                    setBanner("update-message", errorMsg, "error");
                    return;
                }

                try {
                    const { response, data } = await apiFetch(`/api/students/${id}`, {
                        method: "PUT",
                        body: JSON.stringify({
                            name: name,
                            age: Number(ageRaw),
                            gender: gender,
                            city: city,
                            department: department,
                        }),
                    });

                    if (!response.ok) {
                        setBanner("update-message", data.message || "Update failed.", "error");
                        return;
                    }

                    setBanner("update-message", data.message || "Student updated!", "success");
                    showToast("Student updated successfully!", "success");
                    updateForm.reset();
                    document.getElementById("update-id").value = "";
                    await loadStudents();
                } catch (error) {
                    console.error("Update error:", error);
                    setBanner("update-message", "Unable to connect to server.", "error");
                }
            });
        }

        // Delete Form (by ID)
        const deleteForm = document.getElementById("delete-form");
        if (deleteForm) {
            deleteForm.addEventListener("submit", function (event) {
                event.preventDefault();
                setBanner("delete-message", "", "info");

                const id = Number(document.getElementById("delete-id").value);
                if (!Number.isInteger(id) || id <= 0) {
                    setBanner("delete-message", "Please enter a valid student ID.", "error");
                    return;
                }

                const match = allStudents.find(function (s) {
                    return Number(s.student_id) === id;
                });
                openDeleteModal(id, match ? match.name : "");
            });
        }

        // Delete Confirmation Modal Buttons
        const cancelBtn = document.getElementById("confirm-cancel-btn");
        const confirmBtn = document.getElementById("confirm-delete-btn");
        if (cancelBtn) {
            cancelBtn.addEventListener("click", closeDeleteModal);
        }
        if (confirmBtn) {
            confirmBtn.addEventListener("click", async function () {
                if (!pendingDeleteId) {
                    closeDeleteModal();
                    return;
                }
                const targetId = pendingDeleteId;
                closeDeleteModal();

                const activeDeleteSection = document
                    .getElementById("delete-section")
                    .classList.contains("active");

                const deleted = await performDelete(
                    targetId,
                    activeDeleteSection ? "delete-message" : null
                );

                if (deleted) {
                    const deleteInput = document.getElementById("delete-id");
                    if (deleteInput && Number(deleteInput.value) === targetId) {
                        deleteInput.value = "";
                    }
                    const searchResult = document.getElementById("search-result");
                    if (searchResult && searchResult.children.length > 0) {
                        searchResult.textContent = "";
                    }
                }
            });
        }
    }

    document.addEventListener("DOMContentLoaded", function () {
        bindEvents();
        checkAuthAndInit();
    });
})();
