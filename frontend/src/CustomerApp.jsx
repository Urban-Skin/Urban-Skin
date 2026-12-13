import React, { Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState } from "react";
import AppLink from "./AppLink.jsx";
import HomePage from "./HomePage.jsx";
import Icon from "./Icon.jsx";
import { InspectPage, InspectionReviewPage, ProjectDetailPage, ProjectsPage } from "./Projects.jsx";
import { createApi } from "./customerApi.js";
import { french } from "./customerText.js";

const DeveloperPage = lazy(() => import("./DeveloperPage.jsx"));
const TechnicalDashboard = lazy(() => import("./TechnicalDashboard.jsx"));
const DEV_MODE = import.meta.env.VITE_DEV_MODE === "true";
const SESSION_KEY = "urban-skin.session";
const guestApi = createApi();

function readPreference(storage, key) {
  try {
    return window[storage].getItem(key);
  } catch {
    return null;
  }
}

function writePreference(storage, key, value) {
  try {
    if (value === null) window[storage].removeItem(key);
    else window[storage].setItem(key, value);
  } catch {
    // Account and preference changes still work in this page without browser storage.
  }
}

function readLocation() {
  const { pathname, search, hash } = window.location;
  return { pathname, search, hash, state: window.history.state };
}

function matchRoute(pathname) {
  const path = pathname.replace(/\/+$/, "") || "/";
  switch (path) {
    case "/": return { name: "home" };
    case "/login": return { name: "login" };
    case "/register": return { name: "register" };
    case "/demo": return { name: "technicalDemo" };
    case "/projects": return { name: "projects", protected: true };
    case "/developer": return { name: "developer", protected: true, developer: true };
    case "/developer/demo": return { name: "legacyDemo" };
    default: break;
  }
  const review = path.match(/^\/projects\/([^/]+)\/inspections\/([^/]+)$/);
  if (review) {
    return { name: "review", projectId: review[1], inspectionId: review[2], protected: true };
  }
  const project = path.match(/^\/projects\/([^/]+)$/);
  if (project) return { name: "project", projectId: project[1], protected: true };
  const inspect = path.match(/^\/inspect\/([^/]+)$/);
  if (inspect) return { name: "inspect", projectId: inspect[1], protected: true };
  return { name: "notFound" };
}

function authDestination(search) {
  const next = new URLSearchParams(search).get("next");
  if (next?.startsWith("/") && !next.startsWith("//") && !next.includes("\\")) {
    const target = new URL(next, window.location.origin);
    if (target.origin === window.location.origin && matchRoute(target.pathname).protected) {
      return target.pathname + target.search + target.hash;
    }
  }
  return "/projects";
}

function Brand({ navigate }) {
  return (
    <AppLink className="us-brand" to="/" navigate={navigate} aria-label="Urban Skin home">
      <Icon name="brand" size={23} className="us-brand-mark" />
      <span>urban.skin</span>
    </AppLink>
  );
}

function WorkspaceNav({ route, location, navigate, t }) {
  const inspectionActive = ["inspect", "review"].includes(route.name) || location.hash === "#inspection-history";
  return (
    <aside className="us-workspace-rail">
      <nav aria-label="Workspace navigation">
        <AppLink to="/projects" navigate={navigate} aria-current={!inspectionActive ? "page" : undefined}>
          <Icon name="folder" />{t("projects", "Projects")}
        </AppLink>
        {route.projectId && (
          <AppLink to={`/projects/${route.projectId}#inspection-history`} navigate={navigate} aria-current={inspectionActive ? "location" : undefined}>
            <Icon name="clipboard" />Inspections
          </AppLink>
        )}
        <AppLink to="/demo" navigate={navigate}>
          <Icon name="camera" />{t("technicalDemo", "Inspection demo")}
        </AppLink>
      </nav>
    </aside>
  );
}

function Header({ workspace, route, location, session, navigate, theme, setTheme, locale, setLocale, signOut, t }) {
  const { pathname } = location;
  const { user, checking } = session;
  const onProject = pathname.startsWith("/projects") || pathname.startsWith("/inspect/");

  return (
    <header className={`customer-header${workspace ? " us-header-workspace" : ""}`}>
      <div className="us-container us-header-inner">
        <Brand navigate={navigate} />
        {!workspace && !route.developer && <nav className="us-nav" aria-label={t("navigation", "Main navigation")}>
          <AppLink to="/" navigate={navigate} aria-current={pathname === "/" && !location.hash ? "page" : undefined}>{t("home", "Home")}</AppLink>
          <AppLink to="/#examples" navigate={navigate} aria-current={location.hash === "#examples" ? "location" : undefined}>{t("examples", "Examples")}</AppLink>
          {user && <AppLink to="/projects" navigate={navigate} aria-current={onProject ? "page" : undefined}>{t("projects", "My projects")}</AppLink>}
          <AppLink to="/demo" navigate={navigate} aria-current={route.name === "technicalDemo" ? "page" : undefined}>{t("technicalDemo", "Inspection demo")}</AppLink>
        </nav>}
        <div className="us-header-actions">
          <label className="us-theme">
            <span className="us-sr-only">{t("theme", "Display theme")}</span>
            <select value={theme} onChange={(event) => setTheme(event.target.value)}>
              <option value="system">{t("system", "System")}</option>
              <option value="light">{t("light", "Light")}</option>
              <option value="dark">{t("dark", "Dark")}</option>
            </select>
          </label>
          <button
            type="button"
            className="us-language"
            onClick={() => setLocale(locale === "fr" ? "en" : "fr")}
            aria-label={t("switchLanguage", "Switch to French")}
            title={t("switchLanguage", "Switch to French")}
          >
            {locale === "fr" ? "EN" : "FR"}
          </button>
          {user ? (
            <details className="us-account">
              <summary aria-label="Account"><Icon name="user" size={17} /> <span>{user.name || "Account"}</span></summary>
              <div className="us-account-panel">
                <button type="button" className="us-button us-button-secondary us-button-small" onClick={signOut}>
                  {t("signOut", "Sign out")}
                </button>
              </div>
            </details>
          ) : !checking && (
            <AppLink className="us-button us-button-secondary us-button-small" to="/login" navigate={navigate}>
              {t("signIn", "Sign in")}
            </AppLink>
          )}
        </div>
      </div>
    </header>
  );
}

function AuthForm({ register, search, onAuth, navigate, t }) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const request = useRef(null);
  const alternative = register ? "/login" : "/register";
  const heading = register ? t("register", "Create an account") : t("signIn", "Sign in");

  useEffect(() => () => request.current?.abort(), []);

  async function submit(event) {
    event.preventDefault();
    if (pending) return;
    const values = new FormData(event.currentTarget);
    const name = String(values.get("name") ?? "").trim();
    const email = String(values.get("email") ?? "").trim().toLowerCase();
    const password = String(values.get("password") ?? "");

    if (register && !name) {
      setError(t("missingName", "Enter your name."));
      return;
    }
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
      setError(t("invalidEmail", "Enter a valid email address."));
      return;
    }
    if (register ? password.length < 8 : !password) {
      setError(register ? t("shortPassword", "Use a password with at least 8 characters.") : t("missingPassword", "Enter your password."));
      return;
    }

    setError("");
    setPending(true);
    const controller = new AbortController();
    request.current = controller;
    try {
      const json = register ? { name, email, password } : { email, password };
      const session = await guestApi(register ? "/auth/register" : "/auth/login", { method: "POST", json, signal: controller.signal });
      if (!controller.signal.aborted) onAuth(session, authDestination(search));
    } catch (requestError) {
      if (!controller.signal.aborted) {
        setError(requestError.message);
        setPending(false);
      }
    } finally {
      request.current = null;
    }
  }

  return (
    <section className="us-auth-layout us-container" aria-labelledby="auth-title">
      <div className="us-auth-card">
        <h1 id="auth-title">{heading}</h1>
        <p>{register ? t("registerIntro", "Create a private space to organise your inspections.") : t("signInIntro", "Open your projects and inspection history.")}</p>
        <form className="us-auth-form" onSubmit={submit} noValidate>
          {register && (
            <label className="us-field">
              <span>{t("name", "Name")}</span>
              <input name="name" type="text" autoComplete="name" maxLength={100} required disabled={pending} />
            </label>
          )}
          <label className="us-field">
            <span>{t("email", "Email address")}</span>
            <input name="email" type="email" autoComplete="email" maxLength={254} required disabled={pending} />
          </label>
          <label className="us-field">
            <span>{t("password", "Password")}</span>
            <input
              name="password"
              type="password"
              autoComplete={register ? "new-password" : "current-password"}
              minLength={register ? 8 : 1}
              maxLength={128}
              aria-describedby={register ? "password-help" : undefined}
              required
              disabled={pending}
            />
            {register && <small id="password-help">{t("passwordHelp", "At least 8 characters.")}</small>}
          </label>
          {error && <p className="us-error" role="alert">{error}</p>}
          <button type="submit" className="us-button us-button-primary" disabled={pending}>
            {pending ? (register ? t("registering", "Creating account…") : t("signingIn", "Signing in…")) : heading}
          </button>
        </form>
        <p className="us-auth-switch">
          {register ? t("hasAccount", "Already have an account?") : t("noAccount", "New to Urban Skin?")}{" "}
          <AppLink to={alternative + search} navigate={navigate}>
            {register ? t("signIn", "Sign in") : t("register", "Create an account")}
          </AppLink>
        </p>
      </div>
    </section>
  );
}

function Redirect({ to, navigate }) {
  useEffect(() => navigate(to, { replace: true }), [navigate, to]);
  return null;
}

function LoadingPage({ label }) {
  return (
    <div className="us-container us-state us-loading" role="status" aria-busy="true">
      <span className="us-sr-only">{label}</span>
      <div /><div /><div />
    </div>
  );
}

function StatePage({ title, description, action }) {
  return (
    <section className="us-container us-state">
      <h1>{title}</h1><p>{description}</p>{action}
    </section>
  );
}

export default function CustomerApp() {
  const [location, setLocation] = useState(readLocation);
  const [session, setSession] = useState(() => {
    const token = readPreference("sessionStorage", SESSION_KEY);
    return { token, user: null, checking: Boolean(token), error: "" };
  });
  const [locale, setLanguage] = useState(() => readPreference("localStorage", "urban-skin.language") === "fr" ? "fr" : "en");
  const [themeChoice, setThemeChoice] = useState({});
  const [notice, setNotice] = useState("");
  const main = useRef(null);
  const activeToken = useRef(session.token);
  const initialLocation = useRef(location);
  const route = matchRoute(location.pathname);
  const prefKey = `urban-skin.theme.${session.user?.id ?? "guest"}`;
  const theme = themeChoice[prefKey] ?? readPreference("localStorage", prefKey) ?? "system";
  const canDevelop = DEV_MODE || session.user?.role === "admin";
  const t = useCallback((key, fallback) => locale === "fr" ? french[key] ?? fallback : fallback, [locale]);

  const navigate = useCallback((to, { state = null, replace = false } = {}) => {
    const target = new URL(to, window.location.origin);
    if (target.origin !== window.location.origin) return;
    const path = target.pathname + target.search + target.hash;
    if (replace) window.history.replaceState(state, "", path);
    else window.history.pushState(state, "", path);
    setLocation(readLocation());
  }, []);

  useEffect(() => {
    function syncLocation() {
      setLocation(readLocation());
    }
    window.addEventListener("popstate", syncLocation);
    window.addEventListener("hashchange", syncLocation);
    return () => {
      window.removeEventListener("popstate", syncLocation);
      window.removeEventListener("hashchange", syncLocation);
    };
  }, []);

  useEffect(() => {
    if (location === initialLocation.current && !location.hash) return;
    if (location.hash) {
      document.getElementById(location.hash.slice(1))?.scrollIntoView();
      return;
    }
    window.scrollTo(0, 0);
    main.current?.focus({ preventScroll: true });
  }, [location]);

  const setAccount = useCallback((token, user) => {
    activeToken.current = token;
    writePreference("sessionStorage", SESSION_KEY, token);
    setSession({ token, user, checking: false, error: "" });
  }, []);

  const api = useMemo(() => createApi(session.token, () => {
    if (activeToken.current === session.token) {
      setAccount(null, null);
      setNotice("expired");
    }
  }), [session.token, setAccount]);

  useEffect(() => {
    if (!session.token || !session.checking) return;
    const controller = new AbortController();
    api("/auth/me", { signal: controller.signal })
      .then((user) => {
        if (!controller.signal.aborted && activeToken.current === session.token) {
          setAccount(session.token, user);
        }
      })
      .catch((error) => {
        if (!controller.signal.aborted && activeToken.current === session.token) {
          setSession({ token: session.token, user: null, checking: false, error: error.message });
        }
      });
    return () => controller.abort();
  }, [api, session.token, session.checking, setAccount]);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    document.documentElement.lang = locale;
  }, [locale, theme]);

  useEffect(() => {
    if (!notice) return;
    const timer = window.setTimeout(() => setNotice(""), 5500);
    return () => window.clearTimeout(timer);
  }, [notice]);

  useEffect(() => {
    const title = {
      home: "Urban Skin",
      login: t("signIn", "Sign in"),
      register: t("register", "Create an account"),
      projects: t("projects", "My projects"),
      project: t("projects", "My projects"),
      developer: t("developer", "Developer"),
      technicalDemo: t("technicalDemo", "Inspection demo"),
      notFound: t("notFound", "Page not found"),
    }[route.name];
    document.title = !title || route.name === "home" ? "Urban Skin" : `${title} | Urban Skin`;
  }, [route.name, t]);

  function setTheme(value) {
    writePreference("localStorage", prefKey, value);
    setThemeChoice((current) => ({ ...current, [prefKey]: value }));
  }

  function setLocale(value) {
    writePreference("localStorage", "urban-skin.language", value);
    setLanguage(value);
  }

  function signOut() {
    setAccount(null, null);
    setNotice("signedOut");
    navigate("/", { replace: true });
  }

  function signIn({ access_token, user }, next) {
    setAccount(access_token, user);
    setNotice("signedIn");
    navigate(next, { replace: true });
  }

  function renderRoute() {
    const needsAccount = route.protected && !(route.developer && DEV_MODE);
    if (needsAccount && session.checking) {
      return <LoadingPage label={t("loadingSession", "Checking your session…")} />;
    }
    if (needsAccount && session.error) {
      return (
        <StatePage
          title={t("sessionError", "Your session is temporarily unavailable.")}
          description={session.error}
          action={(
            <button
              className="us-button us-button-primary"
              type="button"
              onClick={() => setSession({ ...session, checking: true, error: "" })}
            >
              {t("retry", "Try again")}
            </button>
          )}
        />
      );
    }
    if (needsAccount && !session.user) {
      return <Redirect to={`/login?next=${encodeURIComponent(location.pathname + location.search + location.hash)}`} navigate={navigate} />;
    }
    if (route.developer && !canDevelop) {
      return (
        <StatePage
          title={t("restricted", "Restricted page")}
          description={t("restrictedHelp", "Your account does not have access to this page.")}
          action={<AppLink to="/projects" navigate={navigate} className="us-button us-button-primary">{t("projects", "My projects")}</AppLink>}
        />
      );
    }

    const props = { api, navigate, projectId: route.projectId, inspectionId: route.inspectionId, locationState: location.state, locationHash: location.hash, t, locale };
    switch (route.name) {
      case "home": return <HomePage user={session.user} navigate={navigate} t={t} />;
      case "login":
      case "register":
        if (session.user) return <Redirect to={authDestination(location.search)} navigate={navigate} />;
        return <AuthForm key={route.name} register={route.name === "register"} search={location.search} onAuth={signIn} navigate={navigate} t={t} />;
      case "projects": return <ProjectsPage {...props} />;
      case "project": return <ProjectDetailPage key={route.projectId} {...props} />;
      case "inspect": return <InspectPage key={route.projectId} {...props} />;
      case "review": return <InspectionReviewPage key={route.inspectionId} {...props} />;
      case "developer": return <DeveloperPage api={api} />;
      case "technicalDemo": return <div className="technical-dashboard"><TechnicalDashboard t={t} /></div>;
      case "legacyDemo": return <Redirect to={`/demo${location.search}${location.hash}`} navigate={navigate} />;
      default:
        return (
          <StatePage
            title={t("notFound", "Page not found")}
            description={t("notFoundHelp", "This address does not match a page.")}
            action={<AppLink to="/" navigate={navigate} className="us-button us-button-primary">{t("backHome", "Back to home")}</AppLink>}
          />
        );
    }
  }

  const workspace = Boolean(route.protected && !route.developer && session.user);

  return (
    <div className={`customer-app${workspace ? " customer-workspace" : ""}`}>
      <a className="us-skip-link" href="#main-content">{t("skip", "Skip to content")}</a>
      <Header {...{ workspace, route, location, session, navigate, theme, setTheme, locale, setLocale, signOut, t }} />
      <div className="customer-content">
        {workspace && <WorkspaceNav {...{ route, location, navigate, t }} />}
        <main className="customer-main" id="main-content" tabIndex={-1} ref={main}>
          <Suspense fallback={<LoadingPage label={t("loadingPage", "Loading page…")} />}>
            {renderRoute()}
          </Suspense>
        </main>
      </div>
      {!workspace && <footer className="customer-footer">
        <div className="us-container us-footer-inner">
          <Brand navigate={navigate} />
          <span>{t("footer", "Visual infrastructure inspection")}</span>
        </div>
      </footer>}
      <div className="us-notice-region" aria-live="polite">
        {notice && (
          <div className="us-notice">
            <span>{t(notice, {
              expired: "Your session expired. Sign in again to continue.",
              signedIn: "You're signed in.",
              signedOut: "You're signed out.",
            }[notice])}</span>
            <button type="button" onClick={() => setNotice("")} aria-label={t("dismiss", "Dismiss notification")}>×</button>
          </div>
        )}
      </div>
    </div>
  );
}
