const { createApp, ref, computed, onMounted, watch, nextTick } = Vue;

const TOKEN_KEY = "tma_token";
const ROLE_KEY = "tma_role";
const NAME_KEY = "tma_name";

function roleHome(role) {
  if (role === "admin") return "admin";
  if (role === "staff") return "staff";
  return "user";
}

function emptyTrekForm() {
  return {
    id: null,
    name: "",
    location: "",
    difficulty: "Easy",
    duration_days: 1,
    available_slots: 0,
    status: "Pending",
    description: "",
    start_date: "",
    end_date: "",
    assigned_staff_id: "",
  };
}

// Chart.js instances live outside Vue state (reactive proxies break Chart.js)
const charts = {};
// Same hex values as the palette in custom.css (Chart.js cannot read CSS variables)
// 0 green, 1 teal, 2 orange, 3 brick red, 4 grey-brown, 5 dark green
const CHART_COLORS = ["#2f5d46", "#4f7f8a", "#d98a3d", "#b5483b", "#7a7468", "#234736"];
// Matches the difficulty badges: Easy green, Moderate orange, Hard red
const DIFFICULTY_COLORS = { Easy: "#2f5d46", Moderate: "#d98a3d", Hard: "#b5483b" };
const MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

function drawChart(id, type, data, options) {
  const canvas = document.getElementById(id);
  if (!canvas || !window.Chart) return;
  if (charts[id]) charts[id].destroy();
  charts[id] = new Chart(canvas, {
    type,
    data,
    options: Object.assign({ responsive: true, maintainAspectRatio: false }, options || {}),
  });
}

function monthLabel(key) {
  const [year, month] = key.split("-");
  return MONTH_NAMES[Number(month) - 1] + " " + year.slice(2);
}

function formatInr(amount) {
  return "₹" + Number(amount || 0).toLocaleString("en-IN");
}

const INT_AXIS = { y: { beginAtZero: true, ticks: { precision: 0 } } };

function isValidEmail(email) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test((email || "").trim());
}

function statusBadgeClass(status) {
  const map = {
    Open: "text-bg-success",
    Booked: "text-bg-success",
    Approved: "badge-soft",
    Pending: "text-bg-warning",
    Closed: "text-bg-secondary",
    Cancelled: "text-bg-secondary",
    Ongoing: "text-bg-primary",
    Completed: "text-bg-primary",
    Paid: "text-bg-success",
    Refunded: "text-bg-info",
  };
  return map[status] || "text-bg-light";
}

function showToast(message, variant) {
  const wrap = document.getElementById("tma-toast-wrap");
  if (!wrap || !window.bootstrap) {
    return;
  }
  const el = document.createElement("div");
  el.className =
    "toast align-items-center text-bg-" +
    (variant || "success") +
    " border-0 show";
  el.setAttribute("role", "alert");
  el.innerHTML =
    '<div class="d-flex"><div class="toast-body"></div>' +
    '<button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button></div>';
  el.querySelector(".toast-body").textContent = message;
  wrap.appendChild(el);
  const toast = bootstrap.Toast.getOrCreateInstance(el, { delay: 3500 });
  el.addEventListener("hidden.bs.toast", () => el.remove());
  toast.show();
}

createApp({
  setup() {
    const page = ref("login");
    const publicStats = ref(null);
    const analytics = ref(null);
    const payTarget = ref(null);
    const paying = ref(false);
    const error = ref("");
    const info = ref("");
    const loading = ref(false);
    const adminLoading = ref(false);
    const staffLoading = ref(false);
    const userLoading = ref(false);
    const saving = ref(false);
    const busyBookId = ref(null);
    const busyCancelId = ref(null);

    const token = ref(localStorage.getItem(TOKEN_KEY) || "");
    const role = ref(localStorage.getItem(ROLE_KEY) || "");
    const name = ref(localStorage.getItem(NAME_KEY) || "");
    const me = ref(null);

    const loginForm = ref({ email: "", password: "" });
    const registerForm = ref({ name: "", email: "", password: "" });

    const adminTab = ref("overview");
    const adminError = ref("");
    const adminInfo = ref("");
    const stats = ref(null);
    const treks = ref([]);
    const staffList = ref([]);
    const users = ref([]);
    const bookings = ref([]);
    const trekSearch = ref("");
    const staffSearch = ref("");
    const userSearch = ref("");
    const bookingFilters = ref({ status: "", q: "" });
    const adminReports = ref([]);
    const trekForm = ref(emptyTrekForm());
    const staffForm = ref({
      name: "",
      email: "",
      password: "",
      phone: "",
      contact_details: "",
    });

    const staffError = ref("");
    const staffInfo = ref("");
    const staffTreks = ref([]);
    const selectedStaffTrek = ref(null);
    const staffTrekEdit = ref({ available_slots: 0, status: "Open" });
    const staffParticipants = ref([]);

    const userTab = ref("treks");
    const userError = ref("");
    const userInfo = ref("");
    const openTreks = ref([]);
    const myBookings = ref([]);
    const trekFilters = ref({ difficulty: "", location: "", duration_days: "", q: "" });
    const profileForm = ref({ name: "", phone: "", password: "" });
    const exportJob = ref(null);
    const bookedCount = computed(
      () => myBookings.value.filter((b) => b.status === "Booked").length
    );
    const activeBookings = computed(() =>
      myBookings.value.filter((b) => b.status === "Booked")
    );
    const historyBookings = computed(() =>
      myBookings.value.filter((b) => b.status === "Cancelled" || b.status === "Completed")
    );

    const isLoggedIn = computed(() => Boolean(token.value));

    function saveSession(data) {
      token.value = data.access_token;
      role.value = data.role;
      name.value = data.name;
      localStorage.setItem(TOKEN_KEY, data.access_token);
      localStorage.setItem(ROLE_KEY, data.role);
      localStorage.setItem(NAME_KEY, data.name);
    }

    function clearSession() {
      token.value = "";
      role.value = "";
      name.value = "";
      me.value = null;
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(ROLE_KEY);
      localStorage.removeItem(NAME_KEY);
    }

    function go(next) {
      error.value = "";
      info.value = "";
      page.value = next;
      window.location.hash = next;
    }

    function logout() {
      clearSession();
      go("home");
    }

    function guardPage(target) {
      if (!token.value) {
        go("login");
        return false;
      }
      const home = roleHome(role.value);
      if (target !== home) {
        go(home);
        return false;
      }
      return true;
    }

    async function api(path, options = {}) {
      const headers = Object.assign(
        { "Content-Type": "application/json" },
        options.headers || {}
      );
      if (token.value) {
        headers.Authorization = "Bearer " + token.value;
      }
      const res = await fetch(path, Object.assign({}, options, { headers }));
      let body = null;
      try {
        body = await res.json();
      } catch (e) {
        body = null;
      }
      return { res, body };
    }

    async function doLogin() {
      error.value = "";
      if (!isValidEmail(loginForm.value.email)) {
        error.value = "Enter a valid email address";
        return;
      }
      if (!loginForm.value.password) {
        error.value = "Password is required";
        return;
      }
      loading.value = true;
      const { res, body } = await api("/api/auth/login", {
        method: "POST",
        body: JSON.stringify(loginForm.value),
      });
      loading.value = false;
      if (!res.ok) {
        error.value = (body && body.error) || "Login failed";
        return;
      }
      saveSession(body);
      go(roleHome(body.role));
    }

    async function doRegister() {
      error.value = "";
      if (!(registerForm.value.name || "").trim()) {
        error.value = "Name is required";
        return;
      }
      if (!isValidEmail(registerForm.value.email)) {
        error.value = "Enter a valid email address";
        return;
      }
      if ((registerForm.value.password || "").length < 6) {
        error.value = "Password must be at least 6 characters";
        return;
      }
      loading.value = true;
      const { res, body } = await api("/api/auth/register", {
        method: "POST",
        body: JSON.stringify(registerForm.value),
      });
      if (!res.ok) {
        loading.value = false;
        error.value = (body && body.error) || "Register failed";
        return;
      }
      const login = await api("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({
          email: registerForm.value.email,
          password: registerForm.value.password,
        }),
      });
      loading.value = false;
      if (!login.res.ok) {
        info.value = "Registered. Please log in.";
        go("login");
        return;
      }
      saveSession(login.body);
      go("user");
    }

    async function loadMe() {
      if (!token.value) return;
      const { res, body } = await api("/api/auth/me");
      if (!res.ok) {
        clearSession();
        go("login");
        return;
      }
      me.value = body;
      role.value = body.role;
      name.value = body.name;
      localStorage.setItem(ROLE_KEY, body.role);
      localStorage.setItem(NAME_KEY, body.name);
    }

    function adminBookingsQuery() {
      const params = new URLSearchParams();
      if (bookingFilters.value.status) params.set("status", bookingFilters.value.status);
      if (bookingFilters.value.q) params.set("q", bookingFilters.value.q);
      const qs = params.toString();
      return qs ? "?" + qs : "";
    }

    async function loadAdminBookings() {
      adminError.value = "";
      const b = await api("/api/admin/bookings" + adminBookingsQuery());
      if (!b.res.ok) {
        adminError.value = (b.body && b.body.error) || "Failed to load bookings";
        return;
      }
      bookings.value = b.body;
    }

    async function loadAdminReports() {
      adminError.value = "";
      const r = await api("/api/admin/reports");
      if (!r.res.ok) {
        adminError.value = (r.body && r.body.error) || "Failed to load reports";
        return;
      }
      adminReports.value = r.body || [];
    }

    async function runMonthlyReport() {
      adminError.value = "";
      adminInfo.value = "";
      const now = new Date();
      const year = now.getFullYear();
      const month = now.getMonth() + 1;
      const r = await api("/api/admin/reports/monthly", {
        method: "POST",
        body: JSON.stringify({ year, month }),
      });
      if (!r.res.ok) {
        adminError.value = (r.body && r.body.error) || "Failed to start report";
        return;
      }
      adminInfo.value = "Monthly report job queued/completed.";
      await loadAdminReports();
    }

    async function downloadAdminReport(name) {
      const res = await fetch("/api/admin/reports/" + encodeURIComponent(name), {
        headers: { Authorization: "Bearer " + token.value },
      });
      if (!res.ok) {
        adminError.value = "Download failed";
        return;
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = name;
      a.click();
      URL.revokeObjectURL(url);
    }

    async function loadAdminData() {
      adminError.value = "";
      adminLoading.value = true;
      const [s, t, st, u, b] = await Promise.all([
        api("/api/admin/stats"),
        api("/api/admin/treks" + (trekSearch.value ? "?q=" + encodeURIComponent(trekSearch.value) : "")),
        api("/api/admin/staff" + (staffSearch.value ? "?q=" + encodeURIComponent(staffSearch.value) : "")),
        api("/api/admin/users" + (userSearch.value ? "?q=" + encodeURIComponent(userSearch.value) : "")),
        api("/api/admin/bookings" + adminBookingsQuery()),
      ]);
      adminLoading.value = false;
      if (!s.res.ok || !t.res.ok || !st.res.ok || !u.res.ok || !b.res.ok) {
        adminError.value = "Failed to load admin data";
        return;
      }
      stats.value = s.body;
      treks.value = t.body;
      staffList.value = st.body;
      users.value = u.body;
      bookings.value = b.body;
      await loadAdminReports();
    }

    function editTrek(trek) {
      trekForm.value = {
        id: trek.id,
        name: trek.name,
        location: trek.location,
        difficulty: trek.difficulty,
        duration_days: trek.duration_days,
        available_slots: trek.available_slots,
        status: trek.status,
        description: trek.description || "",
        start_date: trek.start_date || "",
        end_date: trek.end_date || "",
        assigned_staff_id: trek.assigned_staff_id || "",
      };
      adminTab.value = "treks";
    }

    function resetTrekForm() {
      trekForm.value = emptyTrekForm();
    }

    async function saveTrek() {
      adminError.value = "";
      adminInfo.value = "";
      if (!(trekForm.value.name || "").trim() || !(trekForm.value.location || "").trim()) {
        adminError.value = "Name and location are required";
        return;
      }
      if (
        trekForm.value.start_date &&
        trekForm.value.end_date &&
        trekForm.value.end_date < trekForm.value.start_date
      ) {
        adminError.value = "End date must be on or after start date";
        return;
      }
      const payload = Object.assign({}, trekForm.value);
      const id = payload.id;
      delete payload.id;
      delete payload.assigned_staff_id;
      if (!payload.start_date) payload.start_date = null;
      if (!payload.end_date) payload.end_date = null;

      saving.value = true;
      let result;
      if (id) {
        result = await api("/api/admin/treks/" + id, {
          method: "PUT",
          body: JSON.stringify(payload),
        });
      } else {
        result = await api("/api/admin/treks", {
          method: "POST",
          body: JSON.stringify(payload),
        });
      }
      if (!result.res.ok) {
        saving.value = false;
        adminError.value = (result.body && result.body.error) || "Save trek failed";
        return;
      }

      const staffId = trekForm.value.assigned_staff_id;
      const assignBody = {
        assigned_staff_id: staffId === "" || staffId === null ? null : Number(staffId),
      };
      const assign = await api("/api/admin/treks/" + result.body.id + "/assign", {
        method: "PATCH",
        body: JSON.stringify(assignBody),
      });
      saving.value = false;
      if (!assign.res.ok) {
        adminError.value = (assign.body && assign.body.error) || "Assign staff failed";
        await loadAdminData();
        return;
      }

      adminInfo.value = id ? "Trek updated" : "Trek created";
      resetTrekForm();
      await loadAdminData();
    }

    async function deleteTrek(trekId) {
      adminError.value = "";
      adminInfo.value = "";
      if (!confirm("Delete this trek?")) return;
      const { res, body } = await api("/api/admin/treks/" + trekId, { method: "DELETE" });
      if (!res.ok) {
        adminError.value = (body && body.error) || "Delete failed";
        return;
      }
      adminInfo.value = "Trek deleted";
      await loadAdminData();
    }

    async function createStaff() {
      adminError.value = "";
      adminInfo.value = "";
      if (!(staffForm.value.name || "").trim()) {
        adminError.value = "Name is required";
        return;
      }
      if (!isValidEmail(staffForm.value.email)) {
        adminError.value = "Enter a valid email address";
        return;
      }
      if ((staffForm.value.password || "").length < 6) {
        adminError.value = "Password must be at least 6 characters";
        return;
      }
      saving.value = true;
      const { res, body } = await api("/api/admin/staff", {
        method: "POST",
        body: JSON.stringify(staffForm.value),
      });
      saving.value = false;
      if (!res.ok) {
        adminError.value = (body && body.error) || "Create staff failed";
        return;
      }
      adminInfo.value = "Staff created";
      staffForm.value = { name: "", email: "", password: "", phone: "", contact_details: "" };
      await loadAdminData();
    }

    async function patchStaff(userId, patch) {
      adminError.value = "";
      adminInfo.value = "";
      if ("is_blacklisted" in patch) {
        const msg = patch.is_blacklisted
          ? "Blacklist this staff member?"
          : "Remove blacklist from this staff member?";
        if (!confirm(msg)) return;
      } else if ("is_active" in patch) {
        const msg = patch.is_active
          ? "Activate this staff member?"
          : "Deactivate this staff member?";
        if (!confirm(msg)) return;
      }
      const { res, body } = await api("/api/admin/staff/" + userId, {
        method: "PATCH",
        body: JSON.stringify(patch),
      });
      if (!res.ok) {
        adminError.value = (body && body.error) || "Update staff failed";
        return;
      }
      adminInfo.value = "Staff updated";
      await loadAdminData();
    }

    async function patchUser(userId, patch) {
      adminError.value = "";
      adminInfo.value = "";
      if ("is_blacklisted" in patch) {
        const msg = patch.is_blacklisted
          ? "Blacklist this user?"
          : "Remove blacklist from this user?";
        if (!confirm(msg)) return;
      } else if ("is_active" in patch) {
        const msg = patch.is_active ? "Activate this user?" : "Deactivate this user?";
        if (!confirm(msg)) return;
      }
      const { res, body } = await api("/api/admin/users/" + userId, {
        method: "PATCH",
        body: JSON.stringify(patch),
      });
      if (!res.ok) {
        adminError.value = (body && body.error) || "Update user failed";
        return;
      }
      adminInfo.value = "User updated";
      await loadAdminData();
    }

    async function loadStaffDashboard() {
      staffError.value = "";
      staffLoading.value = true;
      const { res, body } = await api("/api/staff/dashboard");
      staffLoading.value = false;
      if (!res.ok) {
        staffError.value = (body && body.error) || "Failed to load staff dashboard";
        return;
      }
      staffTreks.value = body.treks || [];
    }

    async function openStaffTrek(trek) {
      staffError.value = "";
      staffInfo.value = "";
      const detail = await api("/api/staff/treks/" + trek.id);
      if (!detail.res.ok) {
        staffError.value = (detail.body && detail.body.error) || "Failed to load trek";
        return;
      }
      selectedStaffTrek.value = detail.body;
      staffTrekEdit.value = {
        available_slots: detail.body.available_slots,
        status: detail.body.status,
      };
      const parts = await api("/api/staff/treks/" + trek.id + "/participants");
      if (!parts.res.ok) {
        staffError.value = (parts.body && parts.body.error) || "Failed to load participants";
        return;
      }
      staffParticipants.value = parts.body || [];
    }

    function backToStaffList() {
      selectedStaffTrek.value = null;
      staffParticipants.value = [];
      loadStaffDashboard();
    }

    async function saveStaffTrek() {
      if (!selectedStaffTrek.value) return;
      staffError.value = "";
      staffInfo.value = "";
      const { res, body } = await api("/api/staff/treks/" + selectedStaffTrek.value.id, {
        method: "PATCH",
        body: JSON.stringify({
          available_slots: Number(staffTrekEdit.value.available_slots),
          status: staffTrekEdit.value.status,
        }),
      });
      if (!res.ok) {
        staffError.value = (body && body.error) || "Update trek failed";
        return;
      }
      selectedStaffTrek.value = body;
      staffInfo.value = "Trek updated";
      await loadStaffDashboard();
    }

    async function updateParticipantStatus(bookingId, status) {
      if (!selectedStaffTrek.value) return;
      staffError.value = "";
      staffInfo.value = "";
      const { res, body } = await api(
        "/api/staff/treks/" + selectedStaffTrek.value.id + "/participants/" + bookingId,
        {
          method: "PATCH",
          body: JSON.stringify({ status: status }),
        }
      );
      if (!res.ok) {
        staffError.value = (body && body.error) || "Update participant failed";
        return;
      }
      staffInfo.value = "Participant updated";
      await openStaffTrek(selectedStaffTrek.value);
    }

    function trekQueryString() {
      const params = [];
      if (trekFilters.value.difficulty) {
        params.push("difficulty=" + encodeURIComponent(trekFilters.value.difficulty));
      }
      if (trekFilters.value.location) {
        params.push("location=" + encodeURIComponent(trekFilters.value.location));
      }
      if (trekFilters.value.duration_days) {
        params.push("duration_days=" + encodeURIComponent(trekFilters.value.duration_days));
      }
      if (trekFilters.value.q) {
        params.push("q=" + encodeURIComponent(trekFilters.value.q));
      }
      return params.length ? "?" + params.join("&") : "";
    }

    async function loadOpenTreks() {
      userError.value = "";
      userLoading.value = true;
      const { res, body } = await api("/api/user/treks" + trekQueryString());
      userLoading.value = false;
      if (!res.ok) {
        userError.value = (body && body.error) || "Failed to load treks";
        return;
      }
      openTreks.value = body || [];
    }

    async function loadMyBookings() {
      userError.value = "";
      const { res, body } = await api("/api/user/bookings");
      if (!res.ok) {
        userError.value = (body && body.error) || "Failed to load bookings";
        return;
      }
      myBookings.value = body || [];
    }

    async function startHistoryExport() {
      userError.value = "";
      userInfo.value = "";
      const { res, body } = await api("/api/user/exports/history.csv", { method: "POST" });
      if (!res.ok) {
        userError.value = (body && body.error) || "Failed to start export";
        return;
      }
      exportJob.value = body;
      userInfo.value = "CSV export started (job #" + body.id + ").";
      if (body.status === "completed") {
        userInfo.value = "CSV export ready — click Download.";
        return;
      }
      for (let i = 0; i < 10; i++) {
        await new Promise((r) => setTimeout(r, 800));
        const poll = await api("/api/user/exports/" + body.id);
        if (!poll.res.ok) break;
        exportJob.value = poll.body;
        if (poll.body.status === "completed" || poll.body.status === "failed") break;
      }
      if (exportJob.value && exportJob.value.status === "completed") {
        userInfo.value = "CSV export ready — click Download.";
      } else if (exportJob.value && exportJob.value.status === "failed") {
        userError.value = exportJob.value.error_message || "Export failed";
      }
    }

    async function downloadHistoryExport() {
      if (!exportJob.value || !exportJob.value.id) return;
      const res = await fetch("/api/user/exports/" + exportJob.value.id + "/download", {
        headers: { Authorization: "Bearer " + token.value },
      });
      if (!res.ok) {
        userError.value = "Download failed";
        return;
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "trekking-history.csv";
      a.click();
      URL.revokeObjectURL(url);
    }

    async function loadUserProfileForm() {
      const { res, body } = await api("/api/user/profile");
      if (!res.ok) return;
      profileForm.value = {
        name: body.name || "",
        phone: body.phone || "",
        password: "",
      };
    }

    async function loadUserDashboard() {
      await Promise.all([loadOpenTreks(), loadMyBookings(), loadUserProfileForm()]);
    }

    async function bookTrek(trekId) {
      userError.value = "";
      userInfo.value = "";
      busyBookId.value = trekId;
      const { res, body } = await api("/api/user/treks/" + trekId + "/book", { method: "POST" });
      busyBookId.value = null;
      if (!res.ok) {
        userError.value = (body && body.error) || "Booking failed";
        showToast(userError.value, "danger");
        return;
      }
      const msg = "Booked: " + (body.trek_name || "trek");
      userInfo.value = msg;
      showToast(msg, "success");
      await loadUserDashboard();
      userTab.value = "bookings";
    }

    async function cancelMyBooking(bookingId) {
      userError.value = "";
      userInfo.value = "";
      if (!confirm("Cancel this booking?")) return;
      busyCancelId.value = bookingId;
      const { res, body } = await api("/api/user/bookings/" + bookingId + "/cancel", {
        method: "PATCH",
      });
      busyCancelId.value = null;
      if (!res.ok) {
        userError.value = (body && body.error) || "Cancel failed";
        showToast(userError.value, "danger");
        return;
      }
      userInfo.value = "Booking cancelled";
      showToast("Booking cancelled", "secondary");
      await loadUserDashboard();
    }

    async function saveUserProfile() {
      userError.value = "";
      userInfo.value = "";
      if (!(profileForm.value.name || "").trim()) {
        userError.value = "Name is required";
        return;
      }
      if (profileForm.value.password && profileForm.value.password.length < 6) {
        userError.value = "Password must be at least 6 characters";
        return;
      }
      const payload = {
        name: profileForm.value.name,
        phone: profileForm.value.phone,
      };
      if (profileForm.value.password) {
        payload.password = profileForm.value.password;
      }
      saving.value = true;
      const { res, body } = await api("/api/user/profile", {
        method: "PATCH",
        body: JSON.stringify(payload),
      });
      saving.value = false;
      if (!res.ok) {
        userError.value = (body && body.error) || "Profile update failed";
        return;
      }
      name.value = body.name;
      localStorage.setItem(NAME_KEY, body.name);
      profileForm.value.password = "";
      userInfo.value = "Profile updated";
      await loadMe();
    }

    async function loadPublicStats() {
      const { res, body } = await api("/api/public/stats");
      if (!res.ok) return;
      publicStats.value = body;
      await nextTick();
      drawChart("pub-popular", "bar", {
        labels: body.popular_treks.map((t) => t.name),
        datasets: [{ label: "Bookings", data: body.popular_treks.map((t) => t.bookings), backgroundColor: CHART_COLORS[0] }],
      }, { plugins: { legend: { display: false } }, scales: INT_AXIS });
      drawChart("pub-monthly", "line", {
        labels: body.monthly_participation.labels.map(monthLabel),
        datasets: [{
          label: "Participants",
          data: body.monthly_participation.participants.slice(),
          borderColor: CHART_COLORS[0],
          backgroundColor: "rgba(47, 93, 70, 0.15)",
          fill: true,
          tension: 0.3,
        }],
      }, { scales: INT_AXIS });
      const diff = body.difficulty_breakdown || {};
      drawChart("pub-difficulty", "doughnut", {
        labels: Object.keys(diff),
        datasets: [{ data: Object.values(diff), backgroundColor: Object.keys(diff).map((k) => DIFFICULTY_COLORS[k] || CHART_COLORS[4]) }],
      });
    }

    async function loadAdminAnalytics() {
      const { res, body } = await api("/api/admin/analytics");
      if (!res.ok) {
        adminError.value = (body && body.error) || "Failed to load analytics";
        return;
      }
      analytics.value = body;
      await nextTick();
      drawChart("adm-popular", "bar", {
        labels: body.popular_treks.map((t) => t.name),
        datasets: [{ label: "Bookings", data: body.popular_treks.map((t) => t.bookings), backgroundColor: CHART_COLORS[0] }],
      }, { indexAxis: "y", plugins: { legend: { display: false } }, scales: { x: { beginAtZero: true, ticks: { precision: 0 } } } });
      const part = body.participation_by_trek.slice(0, 10);
      drawChart("adm-participation", "bar", {
        labels: part.map((t) => t.name),
        datasets: ["Booked", "Completed", "Cancelled"].map((status, i) => ({
          label: status,
          data: part.map((t) => t[status]),
          backgroundColor: [CHART_COLORS[0], CHART_COLORS[1], CHART_COLORS[4]][i],
        })),
      }, { scales: { x: { stacked: true }, y: { stacked: true, beginAtZero: true, ticks: { precision: 0 } } } });
      drawChart("adm-trends", "line", {
        labels: body.booking_trends.labels.map(monthLabel),
        datasets: [
          { label: "New bookings", data: body.booking_trends.bookings.slice(), borderColor: CHART_COLORS[0], backgroundColor: CHART_COLORS[0], tension: 0.3 },
          { label: "Cancelled", data: body.booking_trends.cancellations.slice(), borderColor: CHART_COLORS[4], backgroundColor: CHART_COLORS[4], tension: 0.3 },
        ],
      }, { scales: INT_AXIS });
      drawChart("adm-monthly", "bar", {
        labels: body.monthly_participation.labels.map(monthLabel),
        datasets: [{ label: "Participants (Completed)", data: body.monthly_participation.participants.slice(), backgroundColor: CHART_COLORS[1] }],
      }, { scales: INT_AXIS });
    }

    function openPay(booking) {
      payTarget.value = booking;
    }

    function closePay() {
      if (!paying.value) payTarget.value = null;
    }

    async function confirmPay() {
      if (!payTarget.value) return;
      paying.value = true;
      const { res, body } = await api("/api/user/bookings/" + payTarget.value.id + "/pay", {
        method: "POST",
      });
      paying.value = false;
      payTarget.value = null;
      if (!res.ok) {
        showToast((body && body.error) || "Payment failed", "danger");
        return;
      }
      showToast("Payment successful · Ref " + body.transaction_ref, "success");
      await loadMyBookings();
    }

    function applyHash() {
      const hash = (window.location.hash || "#home").replace("#", "");
      if (hash === "register") {
        if (token.value) {
          go(roleHome(role.value));
          return;
        }
        page.value = "register";
        return;
      }
      if (hash === "login" || hash === "home") {
        if (token.value) {
          go(roleHome(role.value));
          return;
        }
        page.value = hash;
        return;
      }
      if (hash === "admin" || hash === "staff" || hash === "user") {
        if (!guardPage(hash)) return;
        // watch(page) loads dashboards once — avoid double-fetch here
        page.value = hash;
        return;
      }
      go(token.value ? roleHome(role.value) : "home");
    }

    onMounted(() => {
      applyHash();
      window.addEventListener("hashchange", applyHash);
      if ("serviceWorker" in navigator) {
        navigator.serviceWorker.register("/static/sw.js").catch(() => {});
      }
    });

    watch(adminTab, (tab) => {
      if (tab === "analytics") loadAdminAnalytics();
    });

    watch(page, (p) => {
      if (p === "home") {
        loadPublicStats();
      }
      if (p === "admin" || p === "staff" || p === "user") {
        loadMe();
      }
      if (p === "admin") {
        loadAdminData();
        if (adminTab.value === "analytics") loadAdminAnalytics();
      }
      if (p === "staff") {
        selectedStaffTrek.value = null;
        loadStaffDashboard();
      }
      if (p === "user") {
        loadUserDashboard();
      }
    });

    return {
      page,
      publicStats,
      analytics,
      payTarget,
      paying,
      formatInr,
      loadAdminAnalytics,
      openPay,
      closePay,
      confirmPay,
      error,
      info,
      loading,
      adminLoading,
      staffLoading,
      userLoading,
      saving,
      busyBookId,
      busyCancelId,
      token,
      role,
      name,
      me,
      loginForm,
      registerForm,
      isLoggedIn,
      go,
      logout,
      doLogin,
      doRegister,
      statusBadgeClass,
      adminTab,
      adminError,
      adminInfo,
      stats,
      treks,
      staffList,
      users,
      bookings,
      trekSearch,
      staffSearch,
      userSearch,
      bookingFilters,
      trekForm,
      staffForm,
      loadAdminData,
      loadAdminBookings,
      adminReports,
      loadAdminReports,
      runMonthlyReport,
      downloadAdminReport,
      editTrek,
      resetTrekForm,
      saveTrek,
      deleteTrek,
      createStaff,
      patchStaff,
      patchUser,
      staffError,
      staffInfo,
      staffTreks,
      selectedStaffTrek,
      staffTrekEdit,
      staffParticipants,
      loadStaffDashboard,
      openStaffTrek,
      backToStaffList,
      saveStaffTrek,
      updateParticipantStatus,
      userTab,
      userError,
      userInfo,
      openTreks,
      myBookings,
      trekFilters,
      profileForm,
      bookedCount,
      activeBookings,
      historyBookings,
      exportJob,
      startHistoryExport,
      downloadHistoryExport,
      loadOpenTreks,
      loadUserDashboard,
      bookTrek,
      cancelMyBooking,
      saveUserProfile,
    };
  },
  template: `
    <nav class="navbar navbar-expand-md navbar-dark tma-navbar">
      <div class="container">
        <a class="navbar-brand" href="#home">
          <i class="bi bi-signpost-split me-1"></i> TMA
        </a>
        <div v-if="!isLoggedIn" class="ms-auto d-flex gap-2">
          <button class="btn btn-sm btn-outline-light" @click="go('login')">
            <i class="bi bi-box-arrow-in-right me-1"></i> Login
          </button>
          <button class="btn btn-sm btn-light" @click="go('register')">
            <i class="bi bi-person-plus me-1"></i> Register
          </button>
        </div>
        <button
          v-if="isLoggedIn"
          class="navbar-toggler"
          type="button"
          data-bs-toggle="collapse"
          data-bs-target="#tmaNav"
          aria-controls="tmaNav"
          aria-expanded="false"
          aria-label="Toggle navigation"
        >
          <span class="navbar-toggler-icon"></span>
        </button>
        <div v-if="isLoggedIn" class="collapse navbar-collapse" id="tmaNav">
          <div class="ms-auto d-flex flex-column flex-md-row align-items-md-center gap-2 py-2 py-md-0 text-white">
            <span>
              <i class="bi bi-person-circle me-1"></i> {{ name }}
            </span>
            <span class="badge tma-role-badge text-capitalize align-self-start align-self-md-center">
              <i class="bi me-1" :class="role === 'admin' ? 'bi-shield-lock' : role === 'staff' ? 'bi-person-badge' : 'bi-backpack'"></i>{{ role }}
            </span>
            <button class="btn btn-sm btn-outline-light" @click="logout">
              <i class="bi bi-box-arrow-right me-1"></i> Logout
            </button>
          </div>
        </div>
      </div>
    </nav>

    <div id="tma-toast-wrap" class="toast-container position-fixed top-0 end-0 p-3 tma-toast-wrap"></div>

    <div v-if="page === 'home'">
      <section class="tma-hero text-white py-5">
        <div class="container py-md-4">
          <p class="mb-2"><i class="bi bi-signpost-split me-1"></i> Trekking Management</p>
          <h1 class="display-6 fw-bold text-white">Find your next trail</h1>
          <p class="lead mb-4">Guided treks across the Himalayas — browse what's coming up and book a seat in minutes.</p>
          <button class="btn btn-warning btn-lg me-2 mb-2" @click="go('register')">
            <i class="bi bi-person-plus me-1"></i> Join as trekker
          </button>
          <button class="btn btn-outline-light btn-lg mb-2" @click="go('login')">
            <i class="bi bi-box-arrow-in-right me-1"></i> Login
          </button>
        </div>
      </section>

      <div class="container py-4">
        <div v-if="!publicStats" class="text-center py-5">
          <div class="spinner-border text-success" role="status"></div>
          <p class="text-muted mt-2 mb-0">Loading trekking statistics...</p>
        </div>
        <template v-else>
          <div class="row g-3 mb-4">
            <div class="col-6 col-md-3">
              <div class="card h-100"><div class="card-body d-flex align-items-center gap-3">
                <div class="stat-icon"><i class="bi bi-map"></i></div>
                <div><div class="stat-number">{{ publicStats.total_treks }}</div><div class="small text-muted">Treks</div></div>
              </div></div>
            </div>
            <div class="col-6 col-md-3">
              <div class="card h-100"><div class="card-body d-flex align-items-center gap-3">
                <div class="stat-icon stat-icon-accent"><i class="bi bi-door-open"></i></div>
                <div><div class="stat-number">{{ publicStats.open_treks }}</div><div class="small text-muted">Open for booking</div></div>
              </div></div>
            </div>
            <div class="col-6 col-md-3">
              <div class="card h-100"><div class="card-body d-flex align-items-center gap-3">
                <div class="stat-icon"><i class="bi bi-people"></i></div>
                <div><div class="stat-number">{{ publicStats.total_trekkers }}</div><div class="small text-muted">Trekkers</div></div>
              </div></div>
            </div>
            <div class="col-6 col-md-3">
              <div class="card h-100"><div class="card-body d-flex align-items-center gap-3">
                <div class="stat-icon stat-icon-accent"><i class="bi bi-flag"></i></div>
                <div><div class="stat-number">{{ publicStats.completed_participations }}</div><div class="small text-muted">Summits completed</div></div>
              </div></div>
            </div>
          </div>

          <div class="row g-3 mb-4">
            <div class="col-12 col-lg-4">
              <div class="card h-100">
                <div class="card-header"><i class="bi bi-bar-chart me-2"></i>Most popular treks</div>
                <div class="card-body">
                  <div class="tma-chart"><canvas id="pub-popular"></canvas></div>
                  <p v-if="!publicStats.popular_treks.length" class="small text-muted mb-0">No bookings yet.</p>
                </div>
              </div>
            </div>
            <div class="col-12 col-lg-4">
              <div class="card h-100">
                <div class="card-header"><i class="bi bi-graph-up me-2"></i>Monthly participation</div>
                <div class="card-body">
                  <div class="tma-chart"><canvas id="pub-monthly"></canvas></div>
                </div>
              </div>
            </div>
            <div class="col-12 col-lg-4">
              <div class="card h-100">
                <div class="card-header"><i class="bi bi-pie-chart me-2"></i>Treks by difficulty</div>
                <div class="card-body">
                  <div class="tma-chart"><canvas id="pub-difficulty"></canvas></div>
                </div>
              </div>
            </div>
          </div>

          <h2 class="h5 mb-3"><i class="bi bi-calendar-event me-2"></i>Upcoming treks</h2>
          <div class="row g-3">
            <div class="col-12 col-md-6 col-lg-4" v-for="t in publicStats.upcoming_treks" :key="t.id">
              <div class="card h-100">
                <div class="card-body">
                  <div class="d-flex justify-content-between align-items-start mb-2">
                    <h3 class="h6 mb-0">{{ t.name }}</h3>
                    <span class="badge" :class="'badge-' + t.difficulty.toLowerCase()">{{ t.difficulty }}</span>
                  </div>
                  <ul class="list-unstyled small text-muted mb-0">
                    <li><i class="bi bi-geo-alt me-1"></i>{{ t.location }}</li>
                    <li><i class="bi bi-calendar3 me-1"></i>Starts {{ t.start_date }}</li>
                    <li><i class="bi bi-clock me-1"></i>{{ t.duration_days }} days</li>
                    <li><i class="bi bi-people me-1"></i>{{ t.available_slots }} slots left</li>
                  </ul>
                </div>
                <div class="card-footer d-flex justify-content-between align-items-center">
                  <span class="fw-bold">{{ formatInr(t.fee) }}</span>
                  <button class="btn btn-sm btn-success" @click="go('login')">
                    <i class="bi bi-box-arrow-in-right me-1"></i> Login to book
                  </button>
                </div>
              </div>
            </div>
          </div>
          <div v-if="!publicStats.upcoming_treks.length" class="card">
            <div class="empty-state">
              <i class="bi bi-compass"></i>
              <p class="mt-2 mb-0">No upcoming treks right now. Check back soon for new trails!</p>
            </div>
          </div>
        </template>
      </div>
    </div>

    <div v-else-if="page === 'login'" class="container py-5">
      <div class="row justify-content-center">
        <div class="col-12 col-md-6 col-lg-4">
          <div class="card auth-card">
            <div class="card-body">
              <div class="text-center mb-4">
                <i class="bi bi-signpost-split auth-icon"></i>
                <h1 class="h3 mt-2 mb-1">Welcome back</h1>
                <p class="text-muted mb-0">Sign in to manage or book treks.</p>
              </div>
              <div v-if="error" class="alert alert-danger py-2">
                <i class="bi bi-exclamation-triangle me-1"></i> {{ error }}
              </div>
              <div v-if="info" class="alert alert-success py-2">
                <i class="bi bi-check-circle me-1"></i> {{ info }}
              </div>
              <form @submit.prevent="doLogin" novalidate>
                <div class="mb-3">
                  <label class="form-label" for="login-email">Email</label>
                  <div class="input-group">
                    <span class="input-group-text"><i class="bi bi-envelope"></i></span>
                    <input id="login-email" v-model="loginForm.email" type="email" class="form-control" placeholder="you@example.com" required autocomplete="username">
                  </div>
                </div>
                <div class="mb-4">
                  <label class="form-label" for="login-password">Password</label>
                  <div class="input-group">
                    <span class="input-group-text"><i class="bi bi-lock"></i></span>
                    <input id="login-password" v-model="loginForm.password" type="password" class="form-control" placeholder="Your password" required minlength="1" autocomplete="current-password">
                  </div>
                </div>
                <button class="btn btn-success w-100 py-2" :disabled="loading">
                  <span v-if="loading" class="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span>
                  {{ loading ? 'Signing in...' : 'Login' }}
                </button>
              </form>
              <hr class="my-4">
              <p class="text-center mb-2 small text-muted">
                New trekker?
                <a href="#register" @click.prevent="go('register')">Create an account</a>
              </p>
              <p class="text-center mb-0 small">
                <a href="#home" @click.prevent="go('home')"><i class="bi bi-arrow-left me-1"></i>Back to home</a>
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div v-else-if="page === 'register'" class="container py-5">
      <div class="row justify-content-center">
        <div class="col-12 col-md-6 col-lg-4">
          <div class="card auth-card">
            <div class="card-body">
              <div class="text-center mb-4">
                <i class="bi bi-backpack auth-icon"></i>
                <h1 class="h3 mt-2 mb-1">Join as a trekker</h1>
                <p class="text-muted mb-0">Create an account to book treks.</p>
              </div>
              <div v-if="error" class="alert alert-danger py-2">
                <i class="bi bi-exclamation-triangle me-1"></i> {{ error }}
              </div>
              <form @submit.prevent="doRegister" novalidate>
                <div class="mb-3">
                  <label class="form-label" for="reg-name">Name</label>
                  <div class="input-group">
                    <span class="input-group-text"><i class="bi bi-person"></i></span>
                    <input id="reg-name" v-model="registerForm.name" class="form-control" placeholder="Your full name" required>
                  </div>
                </div>
                <div class="mb-3">
                  <label class="form-label" for="reg-email">Email</label>
                  <div class="input-group">
                    <span class="input-group-text"><i class="bi bi-envelope"></i></span>
                    <input id="reg-email" v-model="registerForm.email" type="email" class="form-control" placeholder="you@example.com" required autocomplete="username">
                  </div>
                </div>
                <div class="mb-4">
                  <label class="form-label" for="reg-password">Password</label>
                  <div class="input-group">
                    <span class="input-group-text"><i class="bi bi-lock"></i></span>
                    <input id="reg-password" v-model="registerForm.password" type="password" class="form-control" placeholder="At least 6 characters" required minlength="6" autocomplete="new-password">
                  </div>
                  <div class="form-text">At least 6 characters.</div>
                </div>
                <button class="btn btn-success w-100 py-2" :disabled="loading">
                  <span v-if="loading" class="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span>
                  {{ loading ? 'Creating...' : 'Register' }}
                </button>
              </form>
              <hr class="my-4">
              <p class="text-center mb-2 small text-muted">
                Already have an account?
                <a href="#login" @click.prevent="go('login')">Login</a>
              </p>
              <p class="text-center mb-0 small">
                <a href="#home" @click.prevent="go('home')"><i class="bi bi-arrow-left me-1"></i>Back to home</a>
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div v-else-if="page === 'admin'" class="container py-4">
      <div class="mb-4">
        <h1 class="h3 mb-1"><i class="bi bi-shield-lock me-2 text-success"></i>Admin dashboard</h1>
        <p v-if="me" class="text-muted mb-0">Welcome, <strong>{{ me.name }}</strong> · {{ me.email }}</p>
      </div>
      <div v-if="adminError" class="alert alert-danger py-2">
        <i class="bi bi-exclamation-triangle me-1"></i> {{ adminError }}
      </div>
      <div v-if="adminInfo" class="alert alert-success py-2">
        <i class="bi bi-check-circle me-1"></i> {{ adminInfo }}
      </div>
      <div v-if="adminLoading" class="d-flex align-items-center gap-2 text-muted mb-3">
        <div class="spinner-border spinner-border-sm text-success" role="status"></div> Loading admin data...
      </div>

      <ul class="nav nav-tabs nav-tabs-scroll mb-3">
        <li class="nav-item">
          <button class="nav-link" :class="{ active: adminTab === 'overview' }" @click="adminTab = 'overview'"><i class="bi bi-speedometer2 me-1"></i>Overview</button>
        </li>
        <li class="nav-item">
          <button class="nav-link" :class="{ active: adminTab === 'analytics' }" @click="adminTab = 'analytics'"><i class="bi bi-graph-up-arrow me-1"></i>Analytics</button>
        </li>
        <li class="nav-item">
          <button class="nav-link" :class="{ active: adminTab === 'treks' }" @click="adminTab = 'treks'"><i class="bi bi-map me-1"></i>Treks</button>
        </li>
        <li class="nav-item">
          <button class="nav-link" :class="{ active: adminTab === 'staff' }" @click="adminTab = 'staff'"><i class="bi bi-person-badge me-1"></i>Staff</button>
        </li>
        <li class="nav-item">
          <button class="nav-link" :class="{ active: adminTab === 'users' }" @click="adminTab = 'users'"><i class="bi bi-people me-1"></i>Users</button>
        </li>
        <li class="nav-item">
          <button class="nav-link" :class="{ active: adminTab === 'bookings' }" @click="adminTab = 'bookings'"><i class="bi bi-ticket-perforated me-1"></i>Bookings</button>
        </li>
      </ul>

      <div v-if="adminTab === 'overview'">
        <div class="row g-3 mb-4" v-if="stats">
          <div class="col-6 col-md-3">
            <div class="card h-100"><div class="card-body d-flex align-items-center gap-3">
              <div class="stat-icon"><i class="bi bi-map"></i></div>
              <div><div class="stat-number">{{ stats.total_treks }}</div><div class="small text-muted">Treks</div></div>
            </div></div>
          </div>
          <div class="col-6 col-md-3">
            <div class="card h-100"><div class="card-body d-flex align-items-center gap-3">
              <div class="stat-icon stat-icon-accent"><i class="bi bi-people"></i></div>
              <div><div class="stat-number">{{ stats.total_users }}</div><div class="small text-muted">Trekkers</div></div>
            </div></div>
          </div>
          <div class="col-6 col-md-3">
            <div class="card h-100"><div class="card-body d-flex align-items-center gap-3">
              <div class="stat-icon"><i class="bi bi-person-badge"></i></div>
              <div><div class="stat-number">{{ stats.total_staff }}</div><div class="small text-muted">Staff</div></div>
            </div></div>
          </div>
          <div class="col-6 col-md-3">
            <div class="card h-100"><div class="card-body d-flex align-items-center gap-3">
              <div class="stat-icon stat-icon-accent"><i class="bi bi-ticket-perforated"></i></div>
              <div><div class="stat-number">{{ stats.total_bookings }}</div><div class="small text-muted">Bookings</div></div>
            </div></div>
          </div>
        </div>
        <div v-else-if="adminLoading" class="text-center py-5">
          <div class="spinner-border text-success" role="status"></div>
          <p class="text-muted mt-2 mb-0">Loading overview...</p>
        </div>
        <div v-else class="card mb-4">
          <div class="empty-state">
            <i class="bi bi-speedometer2"></i>
            <p class="mt-2 mb-0">No stats yet. Click Refresh to load them.</p>
          </div>
        </div>

        <div class="row g-3">
          <div class="col-12 col-lg-5" v-if="stats">
            <div class="card h-100">
              <div class="card-header"><i class="bi bi-tags me-2"></i>Treks by status</div>
              <div class="card-body">
                <div class="d-flex flex-wrap gap-2" v-if="Object.keys(stats.treks_by_status || {}).length">
                  <span v-for="(count, status) in stats.treks_by_status" :key="status" class="badge fs-6" :class="statusBadgeClass(status)">
                    {{ status }} · {{ count }}
                  </span>
                </div>
                <p class="text-muted mb-0" v-else>No treks yet.</p>
              </div>
            </div>
          </div>
          <div class="col-12" :class="{ 'col-lg-7': stats }">
            <div class="card h-100 overflow-hidden">
              <div class="card-header d-flex justify-content-between align-items-center">
                <span><i class="bi bi-file-earmark-bar-graph me-2"></i>Monthly activity reports</span>
                <button class="btn btn-sm btn-success" @click="runMonthlyReport">
                  <i class="bi bi-plus-circle me-1"></i> Generate this month
                </button>
              </div>
              <ul class="list-group list-group-flush" v-if="adminReports.length">
                <li v-for="f in adminReports" :key="f.name" class="list-group-item d-flex justify-content-between align-items-center">
                  <span class="small"><i class="bi bi-file-earmark-text me-2 text-muted"></i>{{ f.name }}</span>
                  <button class="btn btn-sm btn-outline-success" @click="downloadAdminReport(f.name)">
                    <i class="bi bi-download me-1"></i> Download
                  </button>
                </li>
              </ul>
              <div v-else class="empty-state">
                <i class="bi bi-file-earmark-bar-graph"></i>
                <p class="mt-2 mb-0">No reports yet. Generate this month's report to get started.</p>
              </div>
            </div>
          </div>
        </div>
        <button class="btn btn-outline-success btn-sm mt-3" @click="loadAdminData">
          <i class="bi bi-arrow-clockwise me-1"></i> Refresh
        </button>
      </div>

      <div v-else-if="adminTab === 'analytics'">
        <div v-if="!analytics" class="text-center py-5">
          <div class="spinner-border text-success" role="status"></div>
          <p class="text-muted mt-2 mb-0">Loading analytics...</p>
        </div>
        <template v-else>
          <div class="row g-3 mb-4">
            <div class="col-6 col-md-3">
              <div class="card h-100"><div class="card-body d-flex align-items-center gap-3">
                <div class="stat-icon"><i class="bi bi-currency-rupee"></i></div>
                <div><div class="stat-number">{{ formatInr(analytics.payment_summary.revenue) }}</div><div class="small text-muted">Simulated revenue</div></div>
              </div></div>
            </div>
            <div class="col-6 col-md-3">
              <div class="card h-100"><div class="card-body d-flex align-items-center gap-3">
                <div class="stat-icon"><i class="bi bi-check-circle"></i></div>
                <div><div class="stat-number">{{ analytics.payment_summary.paid }}</div><div class="small text-muted">Paid bookings</div></div>
              </div></div>
            </div>
            <div class="col-6 col-md-3">
              <div class="card h-100"><div class="card-body d-flex align-items-center gap-3">
                <div class="stat-icon stat-icon-accent"><i class="bi bi-hourglass-split"></i></div>
                <div><div class="stat-number">{{ analytics.payment_summary.pending }}</div><div class="small text-muted">Payment pending</div></div>
              </div></div>
            </div>
            <div class="col-6 col-md-3">
              <div class="card h-100"><div class="card-body d-flex align-items-center gap-3">
                <div class="stat-icon stat-icon-accent"><i class="bi bi-arrow-counterclockwise"></i></div>
                <div><div class="stat-number">{{ analytics.payment_summary.refunded }}</div><div class="small text-muted">Refunded</div></div>
              </div></div>
            </div>
          </div>
          <div class="row g-3">
            <div class="col-12 col-lg-6">
              <div class="card h-100">
                <div class="card-header"><i class="bi bi-bar-chart me-2"></i>Most popular treks</div>
                <div class="card-body"><div class="tma-chart"><canvas id="adm-popular"></canvas></div></div>
              </div>
            </div>
            <div class="col-12 col-lg-6">
              <div class="card h-100">
                <div class="card-header"><i class="bi bi-people me-2"></i>Participation by trek</div>
                <div class="card-body"><div class="tma-chart"><canvas id="adm-participation"></canvas></div></div>
              </div>
            </div>
            <div class="col-12 col-lg-6">
              <div class="card h-100">
                <div class="card-header"><i class="bi bi-activity me-2"></i>Booking trends (12 months)</div>
                <div class="card-body"><div class="tma-chart"><canvas id="adm-trends"></canvas></div></div>
              </div>
            </div>
            <div class="col-12 col-lg-6">
              <div class="card h-100">
                <div class="card-header"><i class="bi bi-graph-up me-2"></i>Monthly participation</div>
                <div class="card-body"><div class="tma-chart"><canvas id="adm-monthly"></canvas></div></div>
              </div>
            </div>
          </div>
        </template>
        <button class="btn btn-outline-success btn-sm mt-3" @click="loadAdminAnalytics">
          <i class="bi bi-arrow-clockwise me-1"></i> Refresh
        </button>
      </div>

      <div v-else-if="adminTab === 'treks'">
        <div class="row g-3">
          <div class="col-12 col-lg-5">
            <div class="card">
              <div class="card-header">
                <i class="bi me-2" :class="trekForm.id ? 'bi-pencil-square' : 'bi-plus-circle'"></i>{{ trekForm.id ? 'Edit trek' : 'Create trek' }}
              </div>
              <div class="card-body">
                <form @submit.prevent="saveTrek">
                  <div class="mb-3">
                    <label class="form-label" for="t-name">Name</label>
                    <input id="t-name" v-model="trekForm.name" class="form-control" required>
                  </div>
                  <div class="mb-3">
                    <label class="form-label" for="t-location">Location</label>
                    <div class="input-group">
                      <span class="input-group-text"><i class="bi bi-geo-alt"></i></span>
                      <input id="t-location" v-model="trekForm.location" class="form-control" required>
                    </div>
                  </div>
                  <div class="row g-2">
                    <div class="col-6 mb-3">
                      <label class="form-label" for="t-difficulty">Difficulty</label>
                      <select id="t-difficulty" v-model="trekForm.difficulty" class="form-select" required>
                        <option>Easy</option>
                        <option>Moderate</option>
                        <option>Hard</option>
                      </select>
                    </div>
                    <div class="col-6 mb-3">
                      <label class="form-label" for="t-status">Status</label>
                      <select id="t-status" v-model="trekForm.status" class="form-select" required>
                        <option>Pending</option>
                        <option>Approved</option>
                        <option>Open</option>
                        <option>Closed</option>
                        <option>Ongoing</option>
                        <option>Completed</option>
                      </select>
                    </div>
                    <div class="col-6 mb-3">
                      <label class="form-label" for="t-days">Duration (days)</label>
                      <input id="t-days" v-model.number="trekForm.duration_days" type="number" min="1" class="form-control" required>
                    </div>
                    <div class="col-6 mb-3">
                      <label class="form-label" for="t-slots">Available slots</label>
                      <input id="t-slots" v-model.number="trekForm.available_slots" type="number" min="0" class="form-control" required>
                    </div>
                    <div class="col-6 mb-3">
                      <label class="form-label" for="t-start">Start date</label>
                      <input id="t-start" v-model="trekForm.start_date" type="date" class="form-control">
                    </div>
                    <div class="col-6 mb-3">
                      <label class="form-label" for="t-end">End date</label>
                      <input id="t-end" v-model="trekForm.end_date" type="date" class="form-control">
                    </div>
                  </div>
                  <div class="mb-3">
                    <label class="form-label" for="t-staff">Assign staff</label>
                    <select id="t-staff" v-model="trekForm.assigned_staff_id" class="form-select">
                      <option value="">None</option>
                      <option v-for="s in staffList" :key="s.id" :value="s.id">{{ s.name }} ({{ s.email }})</option>
                    </select>
                  </div>
                  <div class="mb-4">
                    <label class="form-label" for="t-desc">Description</label>
                    <textarea id="t-desc" v-model="trekForm.description" class="form-control" rows="2"></textarea>
                  </div>
                  <button class="btn btn-success me-2" type="submit" :disabled="saving">
                    <span v-if="saving" class="spinner-border spinner-border-sm me-1" role="status" aria-hidden="true"></span>
                    <i v-else class="bi bi-check-lg me-1"></i>{{ saving ? 'Saving...' : 'Save' }}
                  </button>
                  <button class="btn btn-outline-secondary" type="button" @click="resetTrekForm">
                    <i class="bi bi-eraser me-1"></i> Clear
                  </button>
                </form>
              </div>
            </div>
          </div>
          <div class="col-12 col-lg-7">
            <div class="card overflow-hidden">
              <div class="card-header"><i class="bi bi-map me-2"></i>All treks</div>
              <div class="card-body border-bottom">
                <div class="input-group">
                  <span class="input-group-text"><i class="bi bi-search"></i></span>
                  <input v-model="trekSearch" class="form-control" placeholder="Search treks by name, location, or id">
                  <button class="btn btn-outline-success" @click="loadAdminData">Search</button>
                </div>
              </div>
              <div v-if="treks.length" class="table-responsive">
                <table class="table table-hover align-middle">
                  <thead>
                    <tr>
                      <th>Trek</th><th>Difficulty</th><th>Status</th><th>Staff</th><th class="text-end">Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="t in treks" :key="t.id">
                      <td>
                        <div class="fw-semibold">{{ t.name }}</div>
                        <div class="small text-muted"><i class="bi bi-geo-alt me-1"></i>{{ t.location }} · #{{ t.id }}</div>
                      </td>
                      <td><span class="badge" :class="'badge-' + t.difficulty.toLowerCase()">{{ t.difficulty }}</span></td>
                      <td><span class="badge" :class="statusBadgeClass(t.status)">{{ t.status }}</span></td>
                      <td class="small">{{ t.assigned_staff_name || '-' }}</td>
                      <td class="text-end text-nowrap">
                        <button class="btn btn-sm btn-outline-primary me-1" @click="editTrek(t)">
                          <i class="bi bi-pencil-square me-1"></i>Edit
                        </button>
                        <button class="btn btn-sm btn-outline-danger" @click="deleteTrek(t.id)">
                          <i class="bi bi-trash me-1"></i>Delete
                        </button>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <div v-else class="empty-state">
                <i class="bi bi-map"></i>
                <p class="mt-2 mb-0">No treks yet. Create one using the form.</p>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div v-else-if="adminTab === 'staff'">
        <div class="row g-3">
          <div class="col-12 col-lg-4">
            <div class="card">
              <div class="card-header"><i class="bi bi-person-plus me-2"></i>Add staff</div>
              <div class="card-body">
                <form @submit.prevent="createStaff">
                  <div class="mb-3">
                    <label class="form-label" for="st-name">Name</label>
                    <input id="st-name" v-model="staffForm.name" class="form-control" required>
                  </div>
                  <div class="mb-3">
                    <label class="form-label" for="st-email">Email</label>
                    <div class="input-group">
                      <span class="input-group-text"><i class="bi bi-envelope"></i></span>
                      <input id="st-email" v-model="staffForm.email" type="email" autocomplete="off" class="form-control" required>
                    </div>
                  </div>
                  <div class="mb-3">
                    <label class="form-label" for="st-password">Password</label>
                    <div class="input-group">
                      <span class="input-group-text"><i class="bi bi-lock"></i></span>
                      <input id="st-password" v-model="staffForm.password" type="password" autocomplete="new-password" class="form-control" required minlength="6">
                    </div>
                    <div class="form-text">At least 6 characters.</div>
                  </div>
                  <div class="mb-3">
                    <label class="form-label" for="st-phone">Phone</label>
                    <input id="st-phone" v-model="staffForm.phone" type="tel" class="form-control">
                  </div>
                  <div class="mb-4">
                    <label class="form-label" for="st-contact">Contact details</label>
                    <input id="st-contact" v-model="staffForm.contact_details" class="form-control">
                  </div>
                  <button class="btn btn-success w-100" type="submit" :disabled="saving">
                    <span v-if="saving" class="spinner-border spinner-border-sm me-1" role="status" aria-hidden="true"></span>
                    <i v-else class="bi bi-person-plus me-1"></i>{{ saving ? 'Creating...' : 'Create staff' }}
                  </button>
                </form>
              </div>
            </div>
          </div>
          <div class="col-12 col-lg-8">
            <div class="card overflow-hidden">
              <div class="card-header"><i class="bi bi-person-badge me-2"></i>Staff members</div>
              <div class="card-body border-bottom">
                <div class="input-group">
                  <span class="input-group-text"><i class="bi bi-search"></i></span>
                  <input v-model="staffSearch" class="form-control" placeholder="Search staff by name, email, or id">
                  <button class="btn btn-outline-success" @click="loadAdminData">Search</button>
                </div>
              </div>
              <div v-if="staffList.length" class="table-responsive">
                <table class="table table-hover align-middle">
                  <thead>
                    <tr><th>Staff</th><th>Status</th><th class="text-end">Actions</th></tr>
                  </thead>
                  <tbody>
                    <tr v-for="s in staffList" :key="s.id">
                      <td>
                        <div class="fw-semibold">{{ s.name }}</div>
                        <div class="small text-muted">{{ s.email }} · #{{ s.id }}</div>
                      </td>
                      <td>
                        <span v-if="s.is_blacklisted" class="badge text-bg-danger">Blacklisted</span>
                        <span v-else-if="!s.is_active" class="badge text-bg-secondary">Inactive</span>
                        <span v-else class="badge text-bg-success">Active</span>
                      </td>
                      <td class="text-end text-nowrap">
                        <button class="btn btn-sm btn-outline-secondary me-1" @click="patchStaff(s.id, { is_active: !s.is_active })">
                          <i class="bi me-1" :class="s.is_active ? 'bi-person-slash' : 'bi-person-check'"></i>{{ s.is_active ? 'Deactivate' : 'Activate' }}
                        </button>
                        <button class="btn btn-sm btn-outline-danger" @click="patchStaff(s.id, { is_blacklisted: !s.is_blacklisted })">
                          <i class="bi bi-slash-circle me-1"></i>{{ s.is_blacklisted ? 'Unblacklist' : 'Blacklist' }}
                        </button>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <div v-else class="empty-state">
                <i class="bi bi-person-badge"></i>
                <p class="mt-2 mb-0">No staff yet. Add a guide using the form.</p>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div v-else-if="adminTab === 'users'">
        <div class="card overflow-hidden">
          <div class="card-header"><i class="bi bi-people me-2"></i>Trekkers</div>
          <div class="card-body border-bottom">
            <div class="input-group">
              <span class="input-group-text"><i class="bi bi-search"></i></span>
              <input v-model="userSearch" class="form-control" placeholder="Search users by name, email, or id">
              <button class="btn btn-outline-success" @click="loadAdminData">Search</button>
            </div>
          </div>
          <div v-if="users.length" class="table-responsive">
            <table class="table table-hover align-middle">
              <thead>
                <tr><th>Trekker</th><th>Status</th><th class="text-end">Actions</th></tr>
              </thead>
              <tbody>
                <tr v-for="u in users" :key="u.id">
                  <td>
                    <div class="fw-semibold">{{ u.name }}</div>
                    <div class="small text-muted">{{ u.email }} · #{{ u.id }}</div>
                  </td>
                  <td>
                    <span v-if="u.is_blacklisted" class="badge text-bg-danger">Blacklisted</span>
                    <span v-else-if="!u.is_active" class="badge text-bg-secondary">Inactive</span>
                    <span v-else class="badge text-bg-success">Active</span>
                  </td>
                  <td class="text-end text-nowrap">
                    <button class="btn btn-sm btn-outline-secondary me-1" @click="patchUser(u.id, { is_active: !u.is_active })">
                      <i class="bi me-1" :class="u.is_active ? 'bi-person-slash' : 'bi-person-check'"></i>{{ u.is_active ? 'Deactivate' : 'Activate' }}
                    </button>
                    <button class="btn btn-sm btn-outline-danger" @click="patchUser(u.id, { is_blacklisted: !u.is_blacklisted })">
                      <i class="bi bi-slash-circle me-1"></i>{{ u.is_blacklisted ? 'Unblacklist' : 'Blacklist' }}
                    </button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div v-else class="empty-state">
            <i class="bi bi-people"></i>
            <p class="mt-2 mb-0">No trekkers found. Registered trekkers will appear here.</p>
          </div>
        </div>
      </div>

      <div v-else-if="adminTab === 'bookings'">
        <div class="card mb-3">
          <div class="card-body">
            <div class="row g-2 align-items-end">
              <div class="col-12 col-md-3">
                <label class="form-label small" for="b-status">Status</label>
                <select id="b-status" v-model="bookingFilters.status" class="form-select">
                  <option value="">All statuses</option>
                  <option>Booked</option>
                  <option>Cancelled</option>
                  <option>Completed</option>
                </select>
              </div>
              <div class="col-12 col-md-7">
                <label class="form-label small" for="b-search">Search</label>
                <div class="input-group">
                  <span class="input-group-text"><i class="bi bi-search"></i></span>
                  <input id="b-search" v-model="bookingFilters.q" class="form-control" placeholder="User name, email, or trek name">
                </div>
              </div>
              <div class="col-12 col-md-2">
                <button class="btn btn-success w-100" @click="loadAdminBookings">
                  <i class="bi bi-funnel me-1"></i> Filter
                </button>
              </div>
            </div>
          </div>
        </div>
        <div class="card overflow-hidden">
          <div v-if="bookings.length" class="table-responsive">
            <table class="table table-hover align-middle">
              <thead>
                <tr>
                  <th>#</th><th>Trekker</th><th>Trek</th><th>Status</th><th>Payment</th><th>Booked on</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="b in bookings" :key="b.id">
                  <td class="text-muted">{{ b.id }}</td>
                  <td>
                    <div class="fw-semibold">{{ b.user_name }}</div>
                    <div class="small text-muted">{{ b.user_email }}</div>
                  </td>
                  <td>{{ b.trek_name }}</td>
                  <td><span class="badge" :class="statusBadgeClass(b.status)">{{ b.status }}</span></td>
                  <td><span class="badge" :class="statusBadgeClass(b.payment_status)">{{ b.payment_status }}</span></td>
                  <td class="small text-nowrap">{{ (b.booking_date || '').slice(0, 10) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <div v-else class="empty-state">
            <i class="bi bi-ticket-perforated"></i>
            <p class="mt-2 mb-0">No bookings match these filters.</p>
          </div>
        </div>
      </div>
    </div>

    <div v-else-if="page === 'staff'" class="container py-4">
      <div class="mb-4">
        <h1 class="h3 mb-1"><i class="bi bi-person-badge me-2 text-success"></i>Staff dashboard</h1>
        <p v-if="me" class="text-muted mb-0">Welcome, <strong>{{ me.name }}</strong> · {{ me.email }}</p>
      </div>

      <div v-if="staffError" class="alert alert-danger py-2">
        <i class="bi bi-exclamation-triangle me-1"></i> {{ staffError }}
      </div>
      <div v-if="staffInfo" class="alert alert-success py-2">
        <i class="bi bi-check-circle me-1"></i> {{ staffInfo }}
      </div>

      <div v-if="!selectedStaffTrek">
        <div class="row g-3 mb-4">
          <div class="col-12 col-sm-4">
            <div class="card h-100"><div class="card-body d-flex align-items-center gap-3">
              <div class="stat-icon"><i class="bi bi-map"></i></div>
              <div><div class="stat-number">{{ staffTreks.length }}</div><div class="small text-muted">Assigned treks</div></div>
            </div></div>
          </div>
          <div class="col-12 col-sm-4">
            <div class="card h-100"><div class="card-body d-flex align-items-center gap-3">
              <div class="stat-icon stat-icon-accent"><i class="bi bi-door-open"></i></div>
              <div><div class="stat-number">{{ staffTreks.filter(t => t.status === 'Open').length }}</div><div class="small text-muted">Open now</div></div>
            </div></div>
          </div>
          <div class="col-12 col-sm-4">
            <div class="card h-100"><div class="card-body d-flex align-items-center gap-3">
              <div class="stat-icon"><i class="bi bi-flag"></i></div>
              <div><div class="stat-number">{{ staffTreks.filter(t => t.status === 'Completed').length }}</div><div class="small text-muted">Completed</div></div>
            </div></div>
          </div>
        </div>

        <div class="card overflow-hidden">
          <div class="card-header d-flex justify-content-between align-items-center">
            <span><i class="bi bi-list-task me-2"></i>Assigned treks</span>
            <button class="btn btn-sm btn-outline-success" @click="loadStaffDashboard">
              <i class="bi bi-arrow-clockwise me-1"></i> Refresh
            </button>
          </div>
          <div v-if="staffLoading" class="text-center py-5">
            <div class="spinner-border text-success" role="status"></div>
            <p class="text-muted mt-2 mb-0">Loading assigned treks...</p>
          </div>
          <div v-else-if="staffTreks.length" class="table-responsive">
            <table class="table table-hover align-middle">
              <thead>
                <tr>
                  <th>Trek</th><th>Difficulty</th><th>Dates</th><th>Status</th><th>Slots left</th><th>Booked</th><th class="text-end">Action</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="t in staffTreks" :key="t.id">
                  <td>
                    <div class="fw-semibold">{{ t.name }}</div>
                    <div class="small text-muted"><i class="bi bi-geo-alt me-1"></i>{{ t.location }} · #{{ t.id }}</div>
                  </td>
                  <td><span class="badge" :class="'badge-' + t.difficulty.toLowerCase()">{{ t.difficulty }}</span></td>
                  <td class="small text-nowrap">{{ t.start_date || '-' }} → {{ t.end_date || '-' }}</td>
                  <td><span class="badge" :class="statusBadgeClass(t.status)">{{ t.status }}</span></td>
                  <td>{{ t.available_slots }}</td>
                  <td><i class="bi bi-people me-1 text-muted"></i>{{ t.registered_count }}</td>
                  <td class="text-end">
                    <button class="btn btn-sm btn-outline-primary" @click="openStaffTrek(t)">
                      <i class="bi bi-pencil-square me-1"></i> Manage
                    </button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div v-else class="empty-state">
            <i class="bi bi-signpost-split"></i>
            <p class="mt-2 mb-0">No treks assigned to you yet. An admin will assign treks here.</p>
          </div>
        </div>
      </div>

      <div v-else>
        <button class="btn btn-sm btn-outline-secondary mb-3" @click="backToStaffList">
          <i class="bi bi-arrow-left me-1"></i> Back to list
        </button>
        <div class="d-flex flex-wrap align-items-center gap-2 mb-3">
          <h2 class="h4 mb-0">{{ selectedStaffTrek.name }}</h2>
          <span class="badge" :class="'badge-' + selectedStaffTrek.difficulty.toLowerCase()">{{ selectedStaffTrek.difficulty }}</span>
          <span class="badge" :class="statusBadgeClass(selectedStaffTrek.status)">{{ selectedStaffTrek.status }}</span>
        </div>
        <p class="text-muted"><i class="bi bi-geo-alt me-1"></i>{{ selectedStaffTrek.location }}</p>

        <div class="row g-3">
          <div class="col-12 col-lg-4">
            <div class="card">
              <div class="card-header"><i class="bi bi-sliders me-2"></i>Update trek</div>
              <div class="card-body">
                <form @submit.prevent="saveStaffTrek">
                  <div class="mb-3">
                    <label class="form-label" for="s-slots">Available slots</label>
                    <div class="input-group">
                      <span class="input-group-text"><i class="bi bi-people"></i></span>
                      <input id="s-slots" v-model.number="staffTrekEdit.available_slots" type="number" min="0" class="form-control" required>
                    </div>
                  </div>
                  <div class="mb-4">
                    <label class="form-label" for="s-status">Status</label>
                    <select id="s-status" v-model="staffTrekEdit.status" class="form-select" required>
                      <option>Open</option>
                      <option>Closed</option>
                      <option>Ongoing</option>
                      <option>Completed</option>
                    </select>
                  </div>
                  <button class="btn btn-success w-100" type="submit">
                    <i class="bi bi-check-lg me-1"></i> Save trek
                  </button>
                </form>
              </div>
            </div>
          </div>
          <div class="col-12 col-lg-8">
            <div class="card overflow-hidden">
              <div class="card-header d-flex justify-content-between align-items-center">
                <span><i class="bi bi-people me-2"></i>Participants</span>
                <span class="badge badge-soft">{{ staffParticipants.length }}</span>
              </div>
              <div v-if="staffParticipants.length" class="table-responsive">
                <table class="table table-hover align-middle">
                  <thead>
                    <tr><th>Trekker</th><th>Status</th><th>Payment</th><th class="text-end">Mark as</th></tr>
                  </thead>
                  <tbody>
                    <tr v-for="p in staffParticipants" :key="p.booking_id">
                      <td>
                        <div class="fw-semibold">{{ p.user_name }}</div>
                        <div class="small text-muted">{{ p.user_email }}</div>
                      </td>
                      <td><span class="badge" :class="statusBadgeClass(p.status)">{{ p.status }}</span></td>
                      <td><span class="badge" :class="statusBadgeClass(p.payment_status)">{{ p.payment_status }}</span></td>
                      <td class="text-end text-nowrap">
                        <button class="btn btn-sm btn-success me-1" @click="updateParticipantStatus(p.booking_id, 'Completed')">
                          <i class="bi bi-check-circle me-1"></i>Complete
                        </button>
                        <button class="btn btn-sm btn-outline-secondary me-1" @click="updateParticipantStatus(p.booking_id, 'Booked')">
                          <i class="bi bi-arrow-counterclockwise me-1"></i>Booked
                        </button>
                        <button class="btn btn-sm btn-outline-danger" @click="updateParticipantStatus(p.booking_id, 'Cancelled')">
                          <i class="bi bi-x-circle me-1"></i>Cancel
                        </button>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <div v-else class="empty-state">
                <i class="bi bi-people"></i>
                <p class="mt-2 mb-0">No participants yet. Bookings for this trek will appear here.</p>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div v-else-if="page === 'user'" class="container py-4">
      <div class="mb-4">
        <h1 class="h3 mb-1"><i class="bi bi-backpack me-2 text-success"></i>My dashboard</h1>
        <p v-if="me" class="text-muted mb-0">Welcome, <strong>{{ me.name }}</strong> · {{ me.email }}</p>
      </div>

      <div class="row g-3 mb-4">
        <div class="col-12 col-sm-4">
          <div class="card h-100"><div class="card-body d-flex align-items-center gap-3">
            <div class="stat-icon"><i class="bi bi-map"></i></div>
            <div><div class="stat-number">{{ openTreks.length }}</div><div class="small text-muted">Open treks</div></div>
          </div></div>
        </div>
        <div class="col-12 col-sm-4">
          <div class="card h-100"><div class="card-body d-flex align-items-center gap-3">
            <div class="stat-icon stat-icon-accent"><i class="bi bi-ticket-perforated"></i></div>
            <div><div class="stat-number">{{ bookedCount }}</div><div class="small text-muted">Active bookings</div></div>
          </div></div>
        </div>
        <div class="col-12 col-sm-4">
          <div class="card h-100"><div class="card-body d-flex align-items-center gap-3">
            <div class="stat-icon"><i class="bi bi-clock-history"></i></div>
            <div><div class="stat-number">{{ historyBookings.length }}</div><div class="small text-muted">Past trips</div></div>
          </div></div>
        </div>
      </div>

      <div v-if="userError" class="alert alert-danger py-2">
        <i class="bi bi-exclamation-triangle me-1"></i> {{ userError }}
      </div>
      <div v-if="userInfo" class="alert alert-success py-2">
        <i class="bi bi-check-circle me-1"></i> {{ userInfo }}
      </div>

      <ul class="nav nav-tabs nav-tabs-scroll mb-3">
        <li class="nav-item">
          <button class="nav-link" :class="{ active: userTab === 'treks' }" @click="userTab = 'treks'"><i class="bi bi-compass me-1"></i>Available treks</button>
        </li>
        <li class="nav-item">
          <button class="nav-link" :class="{ active: userTab === 'bookings' }" @click="userTab = 'bookings'"><i class="bi bi-ticket-perforated me-1"></i>My bookings</button>
        </li>
        <li class="nav-item">
          <button class="nav-link" :class="{ active: userTab === 'history' }" @click="userTab = 'history'"><i class="bi bi-clock-history me-1"></i>History</button>
        </li>
        <li class="nav-item">
          <button class="nav-link" :class="{ active: userTab === 'profile' }" @click="userTab = 'profile'"><i class="bi bi-person me-1"></i>Profile</button>
        </li>
      </ul>

      <div v-if="userTab === 'treks'">
        <div class="card mb-4">
          <div class="card-body">
            <div class="row g-2 align-items-end">
              <div class="col-12 col-md-3">
                <label class="form-label small" for="f-difficulty">Difficulty</label>
                <select id="f-difficulty" v-model="trekFilters.difficulty" class="form-select">
                  <option value="">Any difficulty</option>
                  <option>Easy</option>
                  <option>Moderate</option>
                  <option>Hard</option>
                </select>
              </div>
              <div class="col-12 col-md-3">
                <label class="form-label small" for="f-location">Location</label>
                <div class="input-group">
                  <span class="input-group-text"><i class="bi bi-geo-alt"></i></span>
                  <input id="f-location" v-model="trekFilters.location" class="form-control" placeholder="e.g. Manali">
                </div>
              </div>
              <div class="col-6 col-md-2">
                <label class="form-label small" for="f-days">Min days</label>
                <input id="f-days" v-model="trekFilters.duration_days" type="number" min="1" class="form-control" placeholder="Any">
              </div>
              <div class="col-6 col-md-3">
                <label class="form-label small" for="f-search">Search</label>
                <div class="input-group">
                  <span class="input-group-text"><i class="bi bi-search"></i></span>
                  <input id="f-search" v-model="trekFilters.q" class="form-control" placeholder="Name or place">
                </div>
              </div>
              <div class="col-12 col-md-1">
                <button class="btn btn-success w-100" @click="loadOpenTreks">
                  <i class="bi bi-funnel"></i> Go
                </button>
              </div>
            </div>
          </div>
        </div>

        <div v-if="userLoading" class="text-center py-5">
          <div class="spinner-border text-success" role="status"></div>
          <p class="text-muted mt-2 mb-0">Loading treks...</p>
        </div>
        <template v-else>
          <div class="row g-3">
            <div class="col-12 col-md-6 col-lg-4" v-for="t in openTreks" :key="t.id">
              <div class="card h-100">
                <div class="card-body">
                  <div class="d-flex justify-content-between align-items-start gap-2 mb-2">
                    <h3 class="h6 mb-0">{{ t.name }}</h3>
                    <span class="badge" :class="'badge-' + t.difficulty.toLowerCase()">{{ t.difficulty }}</span>
                  </div>
                  <span class="badge mb-2" :class="statusBadgeClass(t.status)">{{ t.status }}</span>
                  <p v-if="t.description" class="small text-muted text-truncate mb-2">{{ t.description }}</p>
                  <ul class="list-unstyled small text-muted mb-0">
                    <li><i class="bi bi-geo-alt me-1"></i>{{ t.location }}</li>
                    <li v-if="t.start_date"><i class="bi bi-calendar3 me-1"></i>{{ t.start_date }}<span v-if="t.end_date"> → {{ t.end_date }}</span></li>
                    <li><i class="bi bi-clock me-1"></i>{{ t.duration_days }} days</li>
                  </ul>
                </div>
                <div class="card-footer d-flex justify-content-between align-items-center">
                  <span class="small" :class="t.available_slots < 1 ? 'text-danger' : 'text-muted'">
                    <i class="bi bi-people me-1"></i>{{ t.available_slots }} slots left
                  </span>
                  <button
                    class="btn btn-sm btn-success"
                    :disabled="t.available_slots < 1 || busyBookId === t.id"
                    @click="bookTrek(t.id)"
                  >
                    <span v-if="busyBookId === t.id" class="spinner-border spinner-border-sm me-1" role="status" aria-hidden="true"></span>
                    <i v-else class="bi bi-plus-circle me-1"></i>{{ busyBookId === t.id ? 'Booking...' : (t.available_slots < 1 ? 'Full' : 'Book') }}
                  </button>
                </div>
              </div>
            </div>
          </div>
          <div v-if="!openTreks.length" class="card">
            <div class="empty-state">
              <i class="bi bi-compass"></i>
              <p class="mt-2 mb-0">No open treks match your filters. Try clearing a filter.</p>
            </div>
          </div>
        </template>
      </div>

      <div v-else-if="userTab === 'bookings'">
        <div class="card overflow-hidden">
          <div v-if="activeBookings.length" class="table-responsive">
            <table class="table table-hover align-middle">
              <thead>
                <tr>
                  <th>Trek</th><th>Trek status</th><th>Booking</th><th>Payment</th><th>Booked on</th><th class="text-end">Actions</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="b in activeBookings" :key="b.id">
                  <td>
                    <div class="fw-semibold">{{ b.trek_name }}</div>
                    <div class="small text-muted"><i class="bi bi-geo-alt me-1"></i>{{ b.trek_location }}</div>
                  </td>
                  <td><span class="badge" :class="statusBadgeClass(b.trek_status)">{{ b.trek_status }}</span></td>
                  <td><span class="badge text-bg-success">Booked</span></td>
                  <td>
                    <span class="badge" :class="statusBadgeClass(b.payment_status)">{{ b.payment_status }}</span>
                    <div class="small text-muted">{{ formatInr(b.fee) }}</div>
                  </td>
                  <td class="small text-nowrap">{{ (b.booking_date || '').slice(0, 10) }}</td>
                  <td class="text-end text-nowrap">
                    <button
                      v-if="b.payment_status !== 'Paid'"
                      class="btn btn-sm btn-warning me-1"
                      @click="openPay(b)"
                    ><i class="bi bi-credit-card me-1"></i>Pay now</button>
                    <span v-if="!b.can_cancel" class="small text-muted">Trek started</span>
                    <button
                      v-else
                      class="btn btn-sm btn-outline-danger"
                      :disabled="busyCancelId === b.id"
                      @click="cancelMyBooking(b.id)"
                    >
                      <span v-if="busyCancelId === b.id" class="spinner-border spinner-border-sm me-1" role="status" aria-hidden="true"></span>
                      <i v-else class="bi bi-x-circle me-1"></i>{{ busyCancelId === b.id ? 'Cancelling...' : 'Cancel' }}
                    </button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div v-else class="empty-state">
            <i class="bi bi-ticket-perforated"></i>
            <p class="mt-2 mb-3">No bookings yet. Browse treks to plan your next adventure.</p>
            <button class="btn btn-success btn-sm" @click="userTab = 'treks'">
              <i class="bi bi-compass me-1"></i> Browse treks
            </button>
          </div>
        </div>
      </div>

      <div v-else-if="userTab === 'history'">
        <div class="d-flex flex-wrap align-items-center gap-2 mb-3">
          <button class="btn btn-sm btn-success" @click="startHistoryExport">
            <i class="bi bi-filetype-csv me-1"></i> Export CSV
          </button>
          <button
            class="btn btn-sm btn-outline-success"
            :disabled="!(exportJob && exportJob.download_ready)"
            @click="downloadHistoryExport"
          ><i class="bi bi-download me-1"></i> Download</button>
          <span class="badge badge-soft" v-if="exportJob">Export: {{ exportJob.status }}</span>
        </div>
        <div class="card overflow-hidden">
          <div v-if="historyBookings.length" class="table-responsive">
            <table class="table table-hover align-middle">
              <thead>
                <tr>
                  <th>Trek</th><th>Dates</th><th>Staff</th><th>Trek status</th><th>Booking</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="b in historyBookings" :key="b.id">
                  <td>
                    <div class="fw-semibold">{{ b.trek_name }}</div>
                    <div class="small text-muted">{{ b.trek_location }} · {{ b.duration_days }} days</div>
                    <span class="badge mt-1" :class="'badge-' + (b.difficulty || '').toLowerCase()">{{ b.difficulty }}</span>
                  </td>
                  <td class="small text-nowrap">
                    <div><i class="bi bi-calendar3 me-1"></i>{{ b.start_date || '-' }} → {{ b.end_date || '-' }}</div>
                    <div class="text-muted">Booked {{ (b.booking_date || '').slice(0, 10) }}</div>
                  </td>
                  <td>{{ b.assigned_staff_name || '-' }}</td>
                  <td><span class="badge" :class="statusBadgeClass(b.trek_status)">{{ b.trek_status }}</span></td>
                  <td class="text-nowrap">
                    <span class="badge" :class="statusBadgeClass(b.status)">{{ b.status }}</span>
                    <span class="badge ms-1" :class="statusBadgeClass(b.payment_status)">{{ b.payment_status }}</span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div v-else class="empty-state">
            <i class="bi bi-clock-history"></i>
            <p class="mt-2 mb-0">No past treks yet. Completed and cancelled trips will show up here.</p>
          </div>
        </div>
      </div>

      <div v-else-if="userTab === 'profile'">
        <div class="row">
          <div class="col-12 col-md-8 col-lg-6">
            <div class="card">
              <div class="card-header"><i class="bi bi-person-gear me-2"></i>Edit profile</div>
              <div class="card-body">
                <form @submit.prevent="saveUserProfile">
                  <div class="mb-3">
                    <label class="form-label" for="p-name">Name</label>
                    <div class="input-group">
                      <span class="input-group-text"><i class="bi bi-person"></i></span>
                      <input id="p-name" v-model="profileForm.name" class="form-control" required>
                    </div>
                  </div>
                  <div class="mb-3">
                    <label class="form-label" for="p-phone">Phone</label>
                    <div class="input-group">
                      <span class="input-group-text"><i class="bi bi-telephone"></i></span>
                      <input id="p-phone" v-model="profileForm.phone" type="tel" autocomplete="tel" class="form-control" placeholder="Optional">
                    </div>
                  </div>
                  <div class="mb-4">
                    <label class="form-label" for="p-password">New password</label>
                    <div class="input-group">
                      <span class="input-group-text"><i class="bi bi-lock"></i></span>
                      <input id="p-password" v-model="profileForm.password" type="password" autocomplete="new-password" class="form-control" minlength="6" placeholder="Leave blank to keep current">
                    </div>
                  </div>
                  <button class="btn btn-success" type="submit" :disabled="saving">
                    <span v-if="saving" class="spinner-border spinner-border-sm me-1" role="status" aria-hidden="true"></span>
                    <i v-else class="bi bi-check-lg me-1"></i>{{ saving ? 'Saving...' : 'Save profile' }}
                  </button>
                </form>
              </div>
            </div>
          </div>
        </div>
      </div>

      <template v-if="payTarget">
        <div class="modal d-block" tabindex="-1" @click.self="closePay">
          <div class="modal-dialog modal-dialog-centered">
            <div class="modal-content">
              <div class="modal-header">
                <h2 class="modal-title h5"><i class="bi bi-credit-card me-2 text-success"></i>Pay for {{ payTarget.trek_name }}</h2>
                <button type="button" class="btn-close" @click="closePay"></button>
              </div>
              <div class="modal-body">
                <div class="alert alert-warning py-2 small">
                  <i class="bi bi-info-circle me-1"></i> Payment simulation — no real money is charged.
                </div>
                <div class="d-flex justify-content-between align-items-center mb-3">
                  <span class="text-muted">Amount ({{ payTarget.duration_days }} days)</span>
                  <span class="stat-number">{{ formatInr(payTarget.fee) }}</span>
                </div>
                <div class="mb-3">
                  <label class="form-label" for="pay-card">Card number</label>
                  <div class="input-group">
                    <span class="input-group-text"><i class="bi bi-credit-card-2-front"></i></span>
                    <input id="pay-card" class="form-control" value="4111 1111 1111 1111" readonly>
                  </div>
                </div>
                <div class="row g-2">
                  <div class="col-6">
                    <label class="form-label" for="pay-exp">Expiry</label>
                    <input id="pay-exp" class="form-control" value="12/30" readonly>
                  </div>
                  <div class="col-6">
                    <label class="form-label" for="pay-cvv">CVV</label>
                    <input id="pay-cvv" class="form-control" value="123" readonly>
                  </div>
                </div>
              </div>
              <div class="modal-footer">
                <button class="btn btn-outline-secondary" @click="closePay" :disabled="paying">Cancel</button>
                <button class="btn btn-success" @click="confirmPay" :disabled="paying">
                  <span v-if="paying" class="spinner-border spinner-border-sm me-1" role="status" aria-hidden="true"></span>
                  <i v-else class="bi bi-lock me-1"></i>{{ paying ? 'Processing...' : 'Pay ' + formatInr(payTarget.fee) }}
                </button>
              </div>
            </div>
          </div>
        </div>
        <div class="modal-backdrop fade show"></div>
      </template>
    </div>
  `,
}).mount("#app");
