const { createApp, ref, computed, onMounted, watch } = Vue;

const TOKEN_KEY = "tma_token";
const ROLE_KEY = "tma_role";
const NAME_KEY = "tma_name";

function roleHome(role) {
  if (role === "admin") return "admin";
  if (role === "staff") return "staff";
  return "user";
}

createApp({
  setup() {
    const page = ref("login");
    const error = ref("");
    const info = ref("");
    const loading = ref(false);

    const token = ref(localStorage.getItem(TOKEN_KEY) || "");
    const role = ref(localStorage.getItem(ROLE_KEY) || "");
    const name = ref(localStorage.getItem(NAME_KEY) || "");
    const me = ref(null);

    const loginForm = ref({ email: "", password: "" });
    const registerForm = ref({ name: "", email: "", password: "" });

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
      go("login");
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
      loading.value = true;
      error.value = "";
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
      loading.value = true;
      error.value = "";
      const { res, body } = await api("/api/auth/register", {
        method: "POST",
        body: JSON.stringify(registerForm.value),
      });
      if (!res.ok) {
        loading.value = false;
        error.value = (body && body.error) || "Register failed";
        return;
      }
      // Auto-login after register so trekker lands on dashboard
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

    function applyHash() {
      const hash = (window.location.hash || "#login").replace("#", "");
      if (hash === "register") {
        if (token.value) {
          go(roleHome(role.value));
          return;
        }
        page.value = "register";
        return;
      }
      if (hash === "login") {
        if (token.value) {
          go(roleHome(role.value));
          return;
        }
        page.value = "login";
        return;
      }
      if (hash === "admin" || hash === "staff" || hash === "user") {
        if (!guardPage(hash)) return;
        page.value = hash;
        loadMe();
        return;
      }
      go(token.value ? roleHome(role.value) : "login");
    }

    onMounted(() => {
      applyHash();
      window.addEventListener("hashchange", applyHash);
    });

    watch(page, (p) => {
      if (p === "admin" || p === "staff" || p === "user") {
        loadMe();
      }
    });

    return {
      page,
      error,
      info,
      loading,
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
    };
  },
  template: `
    <nav class="navbar navbar-expand navbar-dark bg-success">
      <div class="container">
        <span class="navbar-brand mb-0 h1">TMA</span>
        <div v-if="isLoggedIn" class="d-flex align-items-center gap-3 text-white">
          <span class="small">{{ name }} ({{ role }})</span>
          <button class="btn btn-sm btn-outline-light" @click="logout">Logout</button>
        </div>
      </div>
    </nav>

    <div v-if="page === 'login'" class="container py-5">
      <div class="row justify-content-center">
        <div class="col-md-6 col-lg-5">
          <div class="card shadow-sm">
            <div class="card-body p-4">
              <h1 class="h3 text-success mb-1">TMA</h1>
              <p class="text-muted mb-4">Sign in to manage or book treks.</p>
              <div v-if="error" class="alert alert-danger py-2">{{ error }}</div>
              <div v-if="info" class="alert alert-success py-2">{{ info }}</div>
              <form @submit.prevent="doLogin">
                <div class="mb-3">
                  <label class="form-label">Email</label>
                  <input v-model="loginForm.email" type="email" class="form-control" required>
                </div>
                <div class="mb-3">
                  <label class="form-label">Password</label>
                  <input v-model="loginForm.password" type="password" class="form-control" required>
                </div>
                <button class="btn btn-success w-100" :disabled="loading">
                  {{ loading ? 'Signing in...' : 'Login' }}
                </button>
              </form>
              <p class="mt-3 mb-0 small text-muted">
                New trekker?
                <a href="#register" @click.prevent="go('register')">Register</a>
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div v-else-if="page === 'register'" class="container py-5">
      <div class="row justify-content-center">
        <div class="col-md-6 col-lg-5">
          <div class="card shadow-sm">
            <div class="card-body p-4">
              <h1 class="h3 text-success mb-1">TMA</h1>
              <p class="text-muted mb-4">Create a trekker account.</p>
              <div v-if="error" class="alert alert-danger py-2">{{ error }}</div>
              <form @submit.prevent="doRegister">
                <div class="mb-3">
                  <label class="form-label">Name</label>
                  <input v-model="registerForm.name" class="form-control" required>
                </div>
                <div class="mb-3">
                  <label class="form-label">Email</label>
                  <input v-model="registerForm.email" type="email" class="form-control" required>
                </div>
                <div class="mb-3">
                  <label class="form-label">Password</label>
                  <input v-model="registerForm.password" type="password" class="form-control" required>
                </div>
                <button class="btn btn-success w-100" :disabled="loading">
                  {{ loading ? 'Creating...' : 'Register' }}
                </button>
              </form>
              <p class="mt-3 mb-0 small text-muted">
                Already have an account?
                <a href="#login" @click.prevent="go('login')">Login</a>
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div v-else-if="page === 'admin'" class="container py-4">
      <div class="card shadow-sm">
        <div class="card-body">
          <h1 class="h3">Admin dashboard</h1>
          <p class="text-muted">Manage staff, treks, and users (coming in later milestones).</p>
          <p v-if="me">Signed in as <strong>{{ me.name }}</strong> &lt;{{ me.email }}&gt;</p>
          <p v-else class="text-muted">Loading profile...</p>
        </div>
      </div>
    </div>

    <div v-else-if="page === 'staff'" class="container py-4">
      <div class="card shadow-sm">
        <div class="card-body">
          <h1 class="h3">Staff dashboard</h1>
          <p class="text-muted">Trek operations will appear here later.</p>
          <p v-if="me">Signed in as <strong>{{ me.name }}</strong> &lt;{{ me.email }}&gt;</p>
          <p v-else class="text-muted">Loading profile...</p>
        </div>
      </div>
    </div>

    <div v-else-if="page === 'user'" class="container py-4">
      <div class="card shadow-sm">
        <div class="card-body">
          <h1 class="h3">My dashboard</h1>
          <p class="text-muted">Your bookings will appear here later.</p>
          <p v-if="me">Signed in as <strong>{{ me.name }}</strong> &lt;{{ me.email }}&gt;</p>
          <p v-else class="text-muted">Loading profile...</p>
        </div>
      </div>
    </div>
  `,
}).mount("#app");
