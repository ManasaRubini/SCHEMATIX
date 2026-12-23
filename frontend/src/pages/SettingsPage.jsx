import { useEffect, useState } from "react";
import { Loader2, Moon, Sun, ShieldCheck } from "lucide-react";
import { authService } from "../services/authService";
import { projectService } from "../services/projectService";
import { useAuth, useTheme, useToast } from "../hooks/useAppContexts";
import { extractErrorMessage, formatDateTime } from "../utils/helpers";

export function SettingsPage() {
  const { user, setUser } = useAuth();
  const { theme, setTheme } = useTheme();
  const toast = useToast();

  const [fullName, setFullName] = useState(user?.full_name || "");
  const [savingProfile, setSavingProfile] = useState(false);

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [savingPassword, setSavingPassword] = useState(false);

  const [health, setHealth] = useState(null);

  useEffect(() => {
    setFullName(user?.full_name || "");
  }, [user]);

  useEffect(() => {
    let active = true;
    projectService
      .getHealth()
      .then((data) => {
        if (active) setHealth(data);
      })
      .catch(() => {
        if (active) setHealth(null);
      });
    return () => {
      active = false;
    };
  }, []);

  async function handleSaveProfile(e) {
    e.preventDefault();
    if (fullName.trim().length < 2) {
      toast.error("Full name must be at least 2 characters.");
      return;
    }
    setSavingProfile(true);
    try {
      const updated = await authService.updateProfile({ full_name: fullName.trim() });
      setUser(updated);
      toast.success("Profile updated successfully.", "Saved");
    } catch (err) {
      toast.error(extractErrorMessage(err, "Failed to update profile."));
    } finally {
      setSavingProfile(false);
    }
  }

  async function handleChangePassword(e) {
    e.preventDefault();
    if (!currentPassword) {
      toast.error("Please enter your current password.");
      return;
    }
    if (newPassword.length < 8) {
      toast.error("New password must be at least 8 characters.");
      return;
    }
    if (newPassword !== confirmPassword) {
      toast.error("New passwords do not match.");
      return;
    }
    setSavingPassword(true);
    try {
      await authService.updateProfile({
        current_password: currentPassword,
        new_password: newPassword,
      });
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      toast.success("Password updated successfully.", "Security Updated");
    } catch (err) {
      toast.error(extractErrorMessage(err, "Failed to update password."));
    } finally {
      setSavingPassword(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Settings
        </h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Manage your profile, password, appearance, and view live system status.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="space-y-6 lg:col-span-7">
          {/* Profile */}
          <form onSubmit={handleSaveProfile} className="surface-card space-y-4 p-6">
            <div>
              <h2 className="text-base font-semibold text-slate-900 dark:text-white">
                Profile Information
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Account created {formatDateTime(user?.created_at)}
              </p>
            </div>

            <div>
              <label htmlFor="profile-email" className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-300">
                Email address
              </label>
              <input
                id="profile-email"
                type="email"
                value={user?.email || ""}
                disabled
                className="input-field cursor-not-allowed opacity-70"
              />
            </div>

            <div>
              <label htmlFor="profile-name" className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-300">
                Full name
              </label>
              <input
                id="profile-name"
                type="text"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="input-field"
                disabled={savingProfile}
              />
            </div>

            <div className="pt-1">
              <button type="submit" className="btn-primary" disabled={savingProfile}>
                {savingProfile && <Loader2 className="h-4 w-4 animate-spin" />}
                Save Profile
              </button>
            </div>
          </form>

          {/* Password */}
          <form onSubmit={handleChangePassword} className="surface-card space-y-4 p-6">
            <div>
              <h2 className="text-base font-semibold text-slate-900 dark:text-white">
                Change Password
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Passwords are stored securely using Argon2id hashing.
              </p>
            </div>

            <div>
              <label htmlFor="pw-current" className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-300">
                Current password
              </label>
              <input
                id="pw-current"
                type="password"
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                className="input-field"
                disabled={savingPassword}
              />
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="pw-new" className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-300">
                  New password
                </label>
                <input
                  id="pw-new"
                  type="password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="Min 8 characters"
                  className="input-field"
                  disabled={savingPassword}
                />
              </div>
              <div>
                <label htmlFor="pw-confirm" className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-300">
                  Confirm new password
                </label>
                <input
                  id="pw-confirm"
                  type="password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  className="input-field"
                  disabled={savingPassword}
                />
              </div>
            </div>

            <div className="pt-1">
              <button type="submit" className="btn-secondary" disabled={savingPassword}>
                {savingPassword && <Loader2 className="h-4 w-4 animate-spin" />}
                Update Password
              </button>
            </div>
          </form>
        </div>

        <div className="space-y-6 lg:col-span-5">
          {/* Theme */}
          <div className="surface-card p-6">
            <h2 className="text-base font-semibold text-slate-900 dark:text-white">Appearance</h2>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
              Choose your preferred workspace theme.
            </p>
            <div className="mt-4 grid grid-cols-2 gap-3">
              <button
                type="button"
                onClick={() => setTheme("light")}
                className={`flex items-center justify-center gap-2 rounded-lg border px-4 py-3 text-sm font-medium transition-colors ${
                  theme === "light"
                    ? "border-brand-600 bg-brand-50 text-brand-700 dark:bg-brand-950/60 dark:text-brand-300"
                    : "border-slate-200 text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                }`}
              >
                <Sun className="h-4 w-4" />
                Light
              </button>
              <button
                type="button"
                onClick={() => setTheme("dark")}
                className={`flex items-center justify-center gap-2 rounded-lg border px-4 py-3 text-sm font-medium transition-colors ${
                  theme === "dark"
                    ? "border-brand-600 bg-brand-50 text-brand-700 dark:bg-brand-950/60 dark:text-brand-300"
                    : "border-slate-200 text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                }`}
              >
                <Moon className="h-4 w-4" />
                Dark
              </button>
            </div>
          </div>

          {/* System Health */}
          <div className="surface-card p-6">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-5 w-5 text-brand-600 dark:text-brand-400" />
              <h2 className="text-base font-semibold text-slate-900 dark:text-white">
                Backend Status
              </h2>
            </div>
            {health ? (
              <dl className="mt-4 space-y-2.5 text-sm">
                <div className="flex justify-between">
                  <dt className="text-slate-500 dark:text-slate-400">API Status</dt>
                  <dd className="font-medium capitalize text-emerald-600 dark:text-emerald-400">
                    {health.status}
                  </dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-slate-500 dark:text-slate-400">Database</dt>
                  <dd className="font-medium capitalize text-slate-900 dark:text-white">
                    {health.database} ({health.dialect})
                  </dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-slate-500 dark:text-slate-400">pgvector Extension</dt>
                  <dd className="font-medium text-slate-900 dark:text-white">
                    {health.pgvector_enabled ? "Enabled" : "Not enabled (Phase 5)"}
                  </dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-slate-500 dark:text-slate-400">Build Phase</dt>
                  <dd className="font-medium text-slate-900 dark:text-white">{health.phase}</dd>
                </div>
              </dl>
            ) : (
              <p className="mt-3 text-sm text-slate-500 dark:text-slate-400">
                Unable to fetch live backend health status.
              </p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
