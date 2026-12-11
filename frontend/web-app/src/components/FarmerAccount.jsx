import { useState } from "react";
import { logIn, logOut, saveProfile, signUp } from "../services/authApi.js";
import "./FarmerAccount.css";

const emptyProfile = { name: "", email: "", password: "", village: "", farm_name: "" };

export default function FarmerAccount({ farmer, onSignedIn, onSignedOut, onProfileUpdated }) {
  const [open, setOpen] = useState(false);
  const [mode, setMode] = useState("login");
  const [form, setForm] = useState(emptyProfile);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  function show(nextMode) {
    setMode(nextMode);
    setError("");
    setForm(farmer ? { ...farmer, password: "" } : emptyProfile);
    setOpen(true);
  }

  async function submit(event) {
    event.preventDefault();
    setError(""); setSaving(true);
    try {
      if (mode === "login") onSignedIn(await logIn(form));
      else if (mode === "signup") onSignedIn(await signUp(form));
      else onProfileUpdated(await saveProfile(form));
      setOpen(false);
    } catch (err) { setError(err.message || "We could not save your account."); }
    finally { setSaving(false); }
  }

  async function signOut() { await logOut(); onSignedOut(); setOpen(false); }
  const update = (event) => setForm((current) => ({ ...current, [event.target.name]: event.target.value }));

  return <>
    {farmer ? <button className="farmer-chip" type="button" onClick={() => show("profile")}><span>{farmer.name.slice(0, 1).toUpperCase()}</span><b>{farmer.name}</b><small>Farmer profile</small></button>
      : <div className="auth-actions"><button className="login-button" type="button" onClick={() => show("login")}>Log in</button><button className="signup-button" type="button" onClick={() => show("signup")}>Sign up</button></div>}
    {open && <div className="account-backdrop" role="presentation" onMouseDown={() => setOpen(false)}><section className="account-dialog" role="dialog" aria-modal="true" aria-label="Farmer account" onMouseDown={(event) => event.stopPropagation()}>
      <button className="account-close" type="button" onClick={() => setOpen(false)} aria-label="Close">×</button>
      <div className="section-kicker">FARMER ACCOUNT</div><h2>{mode === "login" ? "Welcome back" : mode === "signup" ? "Create your farm account" : "Your farmer profile"}</h2>
      <p>{mode === "login" ? "Sign in to keep your AgriScanAI workspace personal." : mode === "signup" ? "Save your farm details for a more personal workspace." : "Keep the details associated with your farm current."}</p>
      <form onSubmit={submit} className="account-form">
        {mode !== "login" && <label>Full name<input name="name" value={form.name || ""} onChange={update} minLength="2" required /></label>}
        <label>Email address<input name="email" type="email" value={form.email || ""} onChange={update} required disabled={mode === "profile"} /></label>
        {mode !== "profile" && <label>Password<input name="password" type="password" value={form.password || ""} onChange={update} minLength="8" required placeholder={mode === "signup" ? "At least 8 characters" : "Your password"} /></label>}
        {mode !== "login" && <div className="account-grid"><label>Village / area<input name="village" value={form.village || ""} onChange={update} /></label><label>Farm name<input name="farm_name" value={form.farm_name || ""} onChange={update} /></label></div>}
        {error && <div className="account-error">{error}</div>}
        <button className="account-submit" disabled={saving}>{saving ? "Please wait…" : mode === "login" ? "Log in" : mode === "signup" ? "Create account" : "Save profile"}</button>
      </form>
      {mode === "login" && <button className="account-link" type="button" onClick={() => show("signup")}>New to AgriScanAI? Create an account</button>}
      {mode === "signup" && <button className="account-link" type="button" onClick={() => show("login")}>Already have an account? Log in</button>}
      {mode === "profile" && <button className="account-link danger" type="button" onClick={signOut}>Log out</button>}
    </section></div>}
  </>;
}
