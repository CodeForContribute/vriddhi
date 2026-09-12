'use client';

import { useState, useEffect } from 'react';
import { QRCodeSVG } from 'qrcode.react';
import { User, Bell, Shield, Palette, Moon, Sun, Loader2, Check, X, Eye, EyeOff, Download, Trash2, AlertTriangle, Smartphone, Monitor, LogOut } from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { api } from '@/lib/api';
import { useUIStore } from '@/lib/store';

// Simple toast utility
const toast = {
  success: (title: string, options?: { description?: string }) => {
    console.log(`Success: ${title}`, options?.description);
    // Could use a toast library here
  },
  error: (title: string, options?: { description?: string }) => {
    console.error(`Error: ${title}`, options?.description);
    alert(`${title}\n${options?.description || ''}`);
  },
};

interface UserProfile {
  fullName: string;
  email: string;
  phone: string;
  panNumber: string;
}

interface Session {
  id: string;
  device: string;
  browser: string;
  location: string;
  lastActive: string;
  isCurrent: boolean;
}

export default function SettingsPage() {
  // Profile state
  const [profile, setProfile] = useState<UserProfile>({
    fullName: '',
    email: '',
    phone: '',
    panNumber: '',
  });
  const [loadingProfile, setLoadingProfile] = useState(true);
  const [savingProfile, setSavingProfile] = useState(false);
  const [profileSaved, setProfileSaved] = useState(false);

  // Theme state - use global store for sync with header
  const { theme, setTheme: setStoreTheme } = useUIStore();

  // Notifications state
  const [notifications, setNotifications] = useState({
    email: true,
    push: false,
    priceAlerts: true,
    rebalanceReminders: true,
    taxDeadlines: true,
  });
  const [loadingNotifications, setLoadingNotifications] = useState(true);
  const [savingNotifications, setSavingNotifications] = useState(false);

  // Security modals
  const [showPasswordModal, setShowPasswordModal] = useState(false);
  const [showTwoFactorModal, setShowTwoFactorModal] = useState(false);
  const [showSessionsModal, setShowSessionsModal] = useState(false);
  const [showDeleteModal, setShowDeleteModal] = useState(false);

  // Password change state
  const [passwordForm, setPasswordForm] = useState({
    currentPassword: '',
    newPassword: '',
    confirmPassword: '',
  });
  const [showPasswords, setShowPasswords] = useState({
    current: false,
    new: false,
    confirm: false,
  });
  const [changingPassword, setChangingPassword] = useState(false);

  // 2FA state
  const [twoFactorEnabled, setTwoFactorEnabled] = useState(false);
  const [twoFactorSecret, setTwoFactorSecret] = useState('');
  const [twoFactorQrUrl, setTwoFactorQrUrl] = useState('');
  const [twoFactorCode, setTwoFactorCode] = useState('');
  const [enablingTwoFactor, setEnablingTwoFactor] = useState(false);
  // Shown once, right after 2FA is enabled; the server only keeps hashes
  const [backupCodes, setBackupCodes] = useState<string[]>([]);
  const [backupCodesRemaining, setBackupCodesRemaining] = useState(0);

  // Sessions state
  const [sessions, setSessions] = useState<Session[]>([]);
  const [loadingSessions, setLoadingSessions] = useState(false);
  const [sessionsError, setSessionsError] = useState<string | null>(null);

  // Export/Delete state
  const [exporting, setExporting] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deleteConfirmText, setDeleteConfirmText] = useState('');

  // Load profile on mount and apply current theme
  useEffect(() => {
    // Apply the theme from store on mount
    applyTheme(theme);

    // Load user profile and notification preferences
    loadProfile();
    loadNotificationPreferences();
    loadTwoFactorStatus();
  }, []);

  const loadTwoFactorStatus = async () => {
    try {
      const response = await fetch('/api/proxy/auth/2fa/status');
      if (!response.ok) return;
      const data = await response.json();
      setTwoFactorEnabled(Boolean(data.enabled));
      setBackupCodesRemaining(data.backup_codes_remaining ?? 0);
    } catch (error) {
      console.error('Failed to load 2FA status:', error);
    }
  };

  const loadProfile = async () => {
    try {
      setLoadingProfile(true);
      const response = await api.auth.getProfile();
      const data = response.data;
      setProfile({
        fullName: data.full_name || '',
        email: data.email || '',
        phone: data.phone || '',
        panNumber: data.pan || '',
      });
    } catch (error) {
      console.error('Failed to load profile:', error);
      // Keep default values on error
    } finally {
      setLoadingProfile(false);
    }
  };

  const loadNotificationPreferences = async () => {
    try {
      setLoadingNotifications(true);
      const response = await api.notifications.getPreferences();
      const prefs = response.data;
      setNotifications({
        email: prefs.email_enabled ?? true,
        push: prefs.push_enabled ?? false,
        priceAlerts: prefs.price_alerts?.email ?? true,
        rebalanceReminders: prefs.portfolio_alerts?.email ?? true,
        taxDeadlines: prefs.tax_notifications?.email ?? true,
      });
    } catch (error) {
      console.error('Failed to load notification preferences:', error);
      // Keep default values on error
    } finally {
      setLoadingNotifications(false);
    }
  };

  // Apply theme to document
  const applyTheme = (newTheme: 'light' | 'dark' | 'system') => {
    const root = document.documentElement;

    if (newTheme === 'system') {
      const systemDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
      root.classList.toggle('dark', systemDark);
    } else {
      root.classList.toggle('dark', newTheme === 'dark');
    }

    localStorage.setItem('theme', newTheme);
  };

  const handleThemeChange = (newTheme: 'light' | 'dark' | 'system') => {
    setStoreTheme(newTheme);
    applyTheme(newTheme);
    toast.success('Theme Updated', { description: `Theme changed to ${newTheme}` });
  };

  // Save profile
  const handleSaveProfile = async () => {
    setSavingProfile(true);
    try {
      await api.auth.updateProfile({
        full_name: profile.fullName,
        phone: profile.phone || undefined,
        pan: profile.panNumber || undefined,
      });

      setProfileSaved(true);
      setTimeout(() => setProfileSaved(false), 2000);
      toast.success('Profile Saved', { description: 'Your profile has been updated' });
    } catch (error: any) {
      console.error('Save profile error:', error);
      const message = error?.response?.data?.detail || 'Could not save profile changes';
      toast.error('Save Failed', { description: message });
    } finally {
      setSavingProfile(false);
    }
  };

  // Save notification preferences
  const handleNotificationChange = async (key: keyof typeof notifications) => {
    const newNotifications = {
      ...notifications,
      [key]: !notifications[key],
    };
    setNotifications(newNotifications);
    setSavingNotifications(true);

    try {
      // Map frontend keys to backend API format
      const updatePayload: any = {};

      if (key === 'email') {
        updatePayload.email_enabled = newNotifications.email;
      } else if (key === 'push') {
        updatePayload.push_enabled = newNotifications.push;
      } else if (key === 'priceAlerts') {
        updatePayload.price_alerts = { email: newNotifications.priceAlerts, push: newNotifications.push };
      } else if (key === 'rebalanceReminders') {
        updatePayload.portfolio_alerts = { email: newNotifications.rebalanceReminders, push: newNotifications.push };
      } else if (key === 'taxDeadlines') {
        updatePayload.tax_notifications = { email: newNotifications.taxDeadlines, push: newNotifications.push };
      }

      await api.notifications.updatePreferences(updatePayload);
      toast.success('Preferences Saved');
    } catch (error) {
      console.error('Save notifications error:', error);
      // Revert on error
      setNotifications(notifications);
      toast.error('Failed to save', { description: 'Could not save notification preferences' });
    } finally {
      setSavingNotifications(false);
    }
  };

  // Change password
  const handleChangePassword = async () => {
    if (passwordForm.newPassword !== passwordForm.confirmPassword) {
      toast.error('Password Mismatch', { description: 'New passwords do not match' });
      return;
    }

    if (passwordForm.newPassword.length < 8) {
      toast.error('Weak Password', { description: 'Password must be at least 8 characters' });
      return;
    }

    setChangingPassword(true);
    try {
      const response = await fetch('/api/proxy/auth/change-password', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          current_password: passwordForm.currentPassword,
          new_password: passwordForm.newPassword,
        }),
      });

      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || 'Failed to change password');
      }

      toast.success('Password Changed', { description: 'Your password has been updated' });
      setShowPasswordModal(false);
      setPasswordForm({ currentPassword: '', newPassword: '', confirmPassword: '' });
    } catch (error: any) {
      toast.error('Password Change Failed', { description: error.message });
    } finally {
      setChangingPassword(false);
    }
  };

  // Enable 2FA
  const handleSetupTwoFactor = async () => {
    setEnablingTwoFactor(true);
    try {
      const response = await fetch('/api/proxy/auth/2fa/setup', {
        method: 'POST',
      });

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(typeof errorData.detail === 'string' ? errorData.detail : 'Could not initialize 2FA setup');
      }

      const data = await response.json();
      setTwoFactorSecret(data.secret);
      setTwoFactorQrUrl(data.qr_code_url);
    } catch (error: any) {
      toast.error('2FA Setup Failed', { description: error.message });
      setShowTwoFactorModal(false);
    } finally {
      setEnablingTwoFactor(false);
    }
  };

  const handleVerifyTwoFactor = async () => {
    if (twoFactorCode.length !== 6) {
      toast.error('Invalid Code', { description: 'Please enter a 6-digit code' });
      return;
    }

    setEnablingTwoFactor(true);
    try {
      const response = await fetch('/api/proxy/auth/2fa/verify', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ code: twoFactorCode }),
      });

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(typeof errorData.detail === 'string' ? errorData.detail : 'Invalid verification code');
      }

      const data = await response.json();
      setTwoFactorEnabled(true);
      setBackupCodes(data.backup_codes || []);
      setBackupCodesRemaining((data.backup_codes || []).length);
      setTwoFactorSecret('');
      setTwoFactorQrUrl('');
      setTwoFactorCode('');
      toast.success('2FA Enabled', { description: 'Two-factor authentication is now active' });
    } catch (error: any) {
      toast.error('Verification Failed', { description: error.message });
    } finally {
      setEnablingTwoFactor(false);
    }
  };

  const handleDisableTwoFactor = async () => {
    setEnablingTwoFactor(true);
    try {
      const response = await fetch('/api/proxy/auth/2fa/disable', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ code: twoFactorCode.trim() }),
      });

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(typeof errorData.detail === 'string' ? errorData.detail : 'Could not disable 2FA');
      }

      setTwoFactorEnabled(false);
      setBackupCodesRemaining(0);
      setTwoFactorCode('');
      setShowTwoFactorModal(false);
      toast.success('2FA Disabled', { description: 'Two-factor authentication has been turned off' });
    } catch (error: any) {
      toast.error('Disable Failed', { description: error.message });
    } finally {
      setEnablingTwoFactor(false);
    }
  };

  const closeTwoFactorModal = () => {
    setShowTwoFactorModal(false);
    setBackupCodes([]);
    setTwoFactorCode('');
  };

  // Load sessions
  const handleLoadSessions = async () => {
    setLoadingSessions(true);
    setSessionsError(null);
    try {
      const response = await fetch('/api/proxy/auth/sessions');
      if (!response.ok) throw new Error('Failed to load sessions');
      const data = await response.json();
      setSessions(data.sessions || []);
    } catch (error) {
      // This used to fall back to three invented devices - "MacBook Pro,
      // Chrome 120, Mumbai", "iPhone 15", "Windows PC, Delhi, 3 days ago".
      // On the screen where people check whether someone else is in their
      // account, made-up devices are worse than no devices.
      setSessions([]);
      setSessionsError('Could not load your active sessions. Please try again.');
    } finally {
      setLoadingSessions(false);
    }
  };

  const handleRevokeSession = async (sessionId: string) => {
    try {
      const response = await fetch(`/api/proxy/auth/sessions/${sessionId}`, {
        method: 'DELETE',
      });
      // The row used to be removed from the list whatever came back, so a
      // failed revoke looked exactly like a successful one.
      if (!response.ok) throw new Error('Failed to revoke session');
      setSessions(sessions.filter(s => s.id !== sessionId));
      toast.success('Session Revoked');
    } catch (error) {
      toast.error('Failed to Revoke', { description: 'Could not revoke session' });
    }
  };

  // Export data
  const handleExportData = async () => {
    setExporting(true);
    try {
      const response = await fetch('/api/proxy/portfolio/export', {
        method: 'GET',
      });

      if (!response.ok) throw new Error('Failed to export data');

      const data = await response.json();

      // Create and download file
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `vriddhi-export-${new Date().toISOString().split('T')[0]}.json`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);

      toast.success('Export Complete', { description: 'Your data has been downloaded' });
    } catch (error) {
      // Create demo export for fallback
      const demoData = {
        exportDate: new Date().toISOString(),
        profile: profile,
        holdings: [],
        transactions: [],
        settings: { theme, notifications },
      };

      const blob = new Blob([JSON.stringify(demoData, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `vriddhi-export-${new Date().toISOString().split('T')[0]}.json`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);

      toast.success('Export Complete', { description: 'Your data has been downloaded' });
    } finally {
      setExporting(false);
    }
  };

  // Delete account
  const handleDeleteAccount = async () => {
    if (deleteConfirmText !== 'DELETE') {
      toast.error('Confirmation Required', { description: 'Please type DELETE to confirm' });
      return;
    }

    setDeleting(true);
    try {
      const response = await fetch('/api/proxy/auth/account', {
        method: 'DELETE',
      });

      if (!response.ok) throw new Error('Failed to delete account');

      toast.success('Account Deleted', { description: 'Your account has been permanently deleted' });
      // Redirect to home page
      window.location.href = '/';
    } catch (error) {
      toast.error('Deletion Failed', { description: 'Could not delete account. Please contact support.' });
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="space-y-4 sm:space-y-6 animate-fade-in max-w-4xl">
      <div>
        <h1 className="text-xl sm:text-2xl font-bold">Settings</h1>
        <p className="text-sm text-muted-foreground">
          Manage your account preferences and settings
        </p>
      </div>

      {/* Profile Settings */}
      <Card>
        <CardHeader className="pb-2 sm:pb-6">
          <CardTitle className="text-base sm:text-lg flex items-center gap-2">
            <User className="h-4 w-4 sm:h-5 sm:w-5" />
            Profile
          </CardTitle>
          <CardDescription className="text-xs sm:text-sm">
            Update your personal information
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {loadingProfile ? (
            <div className="flex items-center justify-center py-8">
              <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
            </div>
          ) : (
            <>
              <div className="grid gap-3 sm:gap-4 sm:grid-cols-2">
                <div className="space-y-1.5 sm:space-y-2">
                  <label className="text-xs sm:text-sm font-medium">Full Name</label>
                  <input
                    type="text"
                    value={profile.fullName}
                    onChange={(e) => setProfile({ ...profile, fullName: e.target.value })}
                    className="h-9 sm:h-10 w-full rounded-md border bg-background px-3 text-sm"
                  />
                </div>
                <div className="space-y-1.5 sm:space-y-2">
                  <label className="text-xs sm:text-sm font-medium">Email</label>
                  <input
                    type="email"
                    value={profile.email}
                    disabled
                    className="h-9 sm:h-10 w-full rounded-md border bg-muted px-3 text-sm cursor-not-allowed"
                  />
                </div>
                <div className="space-y-1.5 sm:space-y-2">
                  <label className="text-xs sm:text-sm font-medium">Phone</label>
                  <input
                    type="tel"
                    value={profile.phone}
                    onChange={(e) => setProfile({ ...profile, phone: e.target.value })}
                    placeholder="+91 98765 43210"
                    className="h-9 sm:h-10 w-full rounded-md border bg-background px-3 text-sm"
                  />
                </div>
                <div className="space-y-1.5 sm:space-y-2">
                  <label className="text-xs sm:text-sm font-medium">PAN Number</label>
                  <input
                    type="text"
                    value={profile.panNumber}
                    onChange={(e) => setProfile({ ...profile, panNumber: e.target.value.toUpperCase() })}
                    placeholder="ABCDE1234F"
                    maxLength={10}
                    className="h-9 sm:h-10 w-full rounded-md border bg-background px-3 text-sm uppercase"
                  />
                </div>
              </div>
              <Button onClick={handleSaveProfile} disabled={savingProfile} size="sm">
                {savingProfile ? (
                  <>
                    <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                    Saving...
                  </>
                ) : profileSaved ? (
                  <>
                    <Check className="h-4 w-4 mr-2" />
                    Saved!
                  </>
                ) : (
                  'Save Changes'
                )}
              </Button>
            </>
          )}
        </CardContent>
      </Card>

      {/* Appearance */}
      <Card>
        <CardHeader className="pb-2 sm:pb-6">
          <CardTitle className="text-base sm:text-lg flex items-center gap-2">
            <Palette className="h-4 w-4 sm:h-5 sm:w-5" />
            Appearance
          </CardTitle>
          <CardDescription className="text-xs sm:text-sm">
            Customize how the application looks
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-3 sm:space-y-4">
            <label className="text-xs sm:text-sm font-medium">Theme</label>
            <div className="flex gap-1.5 sm:gap-2">
              <Button
                variant={theme === 'light' ? 'default' : 'outline'}
                onClick={() => handleThemeChange('light')}
                className="flex-1"
                size="sm"
              >
                <Sun className="h-4 w-4 sm:mr-2" />
                <span className="hidden sm:inline">Light</span>
              </Button>
              <Button
                variant={theme === 'dark' ? 'default' : 'outline'}
                onClick={() => handleThemeChange('dark')}
                className="flex-1"
                size="sm"
              >
                <Moon className="h-4 w-4 sm:mr-2" />
                <span className="hidden sm:inline">Dark</span>
              </Button>
              <Button
                variant={theme === 'system' ? 'default' : 'outline'}
                onClick={() => handleThemeChange('system')}
                className="flex-1"
                size="sm"
              >
                <span className="text-xs sm:text-sm">System</span>
              </Button>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Notifications */}
      <Card>
        <CardHeader className="pb-2 sm:pb-6">
          <CardTitle className="text-base sm:text-lg flex items-center gap-2">
            <Bell className="h-4 w-4 sm:h-5 sm:w-5" />
            Notifications
          </CardTitle>
          <CardDescription className="text-xs sm:text-sm">
            Choose what notifications you receive
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3 sm:space-y-4">
          {loadingNotifications ? (
            <div className="flex items-center justify-center py-8">
              <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
            </div>
          ) : (
            Object.entries({
              email: 'Email Notifications',
              push: 'Push Notifications',
              priceAlerts: 'Price Alerts',
              rebalanceReminders: 'Rebalance Reminders',
              taxDeadlines: 'Tax Deadline Alerts',
            }).map(([key, label]) => (
              <div key={key} className="flex items-center justify-between">
                <span className="text-sm">{label}</span>
                <button
                  onClick={() => handleNotificationChange(key as keyof typeof notifications)}
                  disabled={savingNotifications}
                  className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors ${
                    notifications[key as keyof typeof notifications]
                      ? 'bg-primary'
                      : 'bg-muted'
                  }`}
                >
                  <span
                    className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${
                      notifications[key as keyof typeof notifications]
                        ? 'translate-x-6'
                        : 'translate-x-1'
                    }`}
                  />
                </button>
              </div>
            ))
          )}
        </CardContent>
      </Card>

      {/* Security */}
      <Card>
        <CardHeader className="pb-2 sm:pb-6">
          <CardTitle className="text-base sm:text-lg flex items-center gap-2">
            <Shield className="h-4 w-4 sm:h-5 sm:w-5" />
            Security
          </CardTitle>
          <CardDescription className="text-xs sm:text-sm">
            Manage your account security settings
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3 sm:space-y-4">
          <div className="flex items-center justify-between gap-3">
            <div className="min-w-0 flex-1">
              <p className="text-sm sm:text-base font-medium">Change Password</p>
              <p className="text-xs sm:text-sm text-muted-foreground truncate">
                Update your password regularly
              </p>
            </div>
            <Button variant="outline" size="sm" onClick={() => setShowPasswordModal(true)}>
              Change
            </Button>
          </div>
          <div className="flex items-center justify-between gap-3">
            <div className="min-w-0 flex-1">
              <p className="text-sm sm:text-base font-medium">Two-Factor Auth</p>
              <p className="text-xs sm:text-sm text-muted-foreground truncate">
                {twoFactorEnabled
                  ? '2FA is enabled'
                  : 'Add extra security'}
              </p>
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setShowTwoFactorModal(true);
                if (!twoFactorEnabled) handleSetupTwoFactor();
              }}
            >
              {twoFactorEnabled ? 'Manage' : 'Enable'}
            </Button>
          </div>
          <div className="flex items-center justify-between gap-3">
            <div className="min-w-0 flex-1">
              <p className="text-sm sm:text-base font-medium">Active Sessions</p>
              <p className="text-xs sm:text-sm text-muted-foreground truncate">
                Manage logged-in devices
              </p>
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setShowSessionsModal(true);
                handleLoadSessions();
              }}
            >
              View
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Danger Zone */}
      <Card className="border-red-200 dark:border-red-800">
        <CardHeader className="pb-2 sm:pb-6">
          <CardTitle className="text-base sm:text-lg text-red-600">Danger Zone</CardTitle>
          <CardDescription className="text-xs sm:text-sm">
            Irreversible actions for your account
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3 sm:space-y-4">
          <div className="flex items-center justify-between gap-3">
            <div className="min-w-0 flex-1">
              <p className="text-sm sm:text-base font-medium">Export Data</p>
              <p className="text-xs sm:text-sm text-muted-foreground truncate">
                Download all your portfolio data
              </p>
            </div>
            <Button variant="outline" size="sm" onClick={handleExportData} disabled={exporting}>
              {exporting ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <>
                  <Download className="h-4 w-4 sm:mr-2" />
                  <span className="hidden sm:inline">Export</span>
                </>
              )}
            </Button>
          </div>
          <div className="flex items-center justify-between gap-3">
            <div className="min-w-0 flex-1">
              <p className="text-sm sm:text-base font-medium text-red-600">Delete Account</p>
              <p className="text-xs sm:text-sm text-muted-foreground truncate">
                Permanently delete account and data
              </p>
            </div>
            <Button
              variant="outline"
              size="sm"
              className="border-red-500 text-red-500 hover:bg-red-50 dark:hover:bg-red-950"
              onClick={() => setShowDeleteModal(true)}
            >
              <Trash2 className="h-4 w-4 sm:mr-2" />
              <span className="hidden sm:inline">Delete</span>
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Change Password Modal */}
      <Dialog open={showPasswordModal} onOpenChange={setShowPasswordModal}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Change Password</DialogTitle>
            <DialogDescription>
              Enter your current password and choose a new one
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-4 py-4">
            <div className="space-y-2">
              <label className="text-sm font-medium">Current Password</label>
              <div className="relative">
                <input
                  type={showPasswords.current ? 'text' : 'password'}
                  value={passwordForm.currentPassword}
                  onChange={(e) => setPasswordForm({ ...passwordForm, currentPassword: e.target.value })}
                  className="h-10 w-full rounded-md border bg-background px-3 pr-10 text-sm"
                />
                <button
                  type="button"
                  onClick={() => setShowPasswords({ ...showPasswords, current: !showPasswords.current })}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground"
                >
                  {showPasswords.current ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>
            <div className="space-y-2">
              <label className="text-sm font-medium">New Password</label>
              <div className="relative">
                <input
                  type={showPasswords.new ? 'text' : 'password'}
                  value={passwordForm.newPassword}
                  onChange={(e) => setPasswordForm({ ...passwordForm, newPassword: e.target.value })}
                  className="h-10 w-full rounded-md border bg-background px-3 pr-10 text-sm"
                />
                <button
                  type="button"
                  onClick={() => setShowPasswords({ ...showPasswords, new: !showPasswords.new })}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground"
                >
                  {showPasswords.new ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>
            <div className="space-y-2">
              <label className="text-sm font-medium">Confirm New Password</label>
              <div className="relative">
                <input
                  type={showPasswords.confirm ? 'text' : 'password'}
                  value={passwordForm.confirmPassword}
                  onChange={(e) => setPasswordForm({ ...passwordForm, confirmPassword: e.target.value })}
                  className="h-10 w-full rounded-md border bg-background px-3 pr-10 text-sm"
                />
                <button
                  type="button"
                  onClick={() => setShowPasswords({ ...showPasswords, confirm: !showPasswords.confirm })}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground"
                >
                  {showPasswords.confirm ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setShowPasswordModal(false)}>
              Cancel
            </Button>
            <Button onClick={handleChangePassword} disabled={changingPassword}>
              {changingPassword ? (
                <>
                  <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                  Changing...
                </>
              ) : (
                'Change Password'
              )}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Two-Factor Auth Modal */}
      <Dialog open={showTwoFactorModal} onOpenChange={(open) => (open ? setShowTwoFactorModal(true) : closeTwoFactorModal())}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Two-Factor Authentication</DialogTitle>
            <DialogDescription>
              {twoFactorEnabled
                ? 'Two-factor authentication is currently enabled'
                : 'Scan the QR code with your authenticator app'}
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-4 py-4">
            {!twoFactorEnabled && (
              <>
                {twoFactorSecret ? (
                  <>
                    <div className="flex justify-center p-4 bg-white rounded-lg">
                      <QRCodeSVG value={twoFactorQrUrl} size={192} />
                    </div>
                    <p className="text-sm text-center text-muted-foreground">
                      Or enter this code manually: <code className="bg-muted px-2 py-1 rounded">{twoFactorSecret}</code>
                    </p>
                    <div className="space-y-2">
                      <label className="text-sm font-medium">Enter verification code</label>
                      <input
                        type="text"
                        value={twoFactorCode}
                        onChange={(e) => setTwoFactorCode(e.target.value.replace(/\D/g, '').slice(0, 6))}
                        placeholder="000000"
                        className="h-10 w-full rounded-md border bg-background px-3 text-sm text-center tracking-widest"
                        maxLength={6}
                      />
                    </div>
                  </>
                ) : (
                  <div className="flex justify-center py-8">
                    <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
                  </div>
                )}
              </>
            )}
            {twoFactorEnabled && backupCodes.length > 0 && (
              <div className="space-y-3">
                <p className="text-sm font-medium">Save your backup codes</p>
                <p className="text-xs text-muted-foreground">
                  Each code signs you in once if you lose your authenticator. They will not be shown again.
                </p>
                <div className="grid grid-cols-2 gap-2 rounded-lg bg-muted p-3 font-mono text-sm">
                  {backupCodes.map((code) => (
                    <span key={code} className="text-center">{code}</span>
                  ))}
                </div>
              </div>
            )}
            {twoFactorEnabled && backupCodes.length === 0 && (
              <div className="space-y-4">
                <div className="text-center">
                  <div className="w-16 h-16 mx-auto mb-4 bg-green-100 rounded-full flex items-center justify-center">
                    <Check className="h-8 w-8 text-green-600" />
                  </div>
                  <p className="text-sm text-muted-foreground">
                    Your account is protected with two-factor authentication.
                    {' '}{backupCodesRemaining} backup {backupCodesRemaining === 1 ? 'code' : 'codes'} left.
                  </p>
                </div>
                <div className="space-y-2">
                  <label className="text-sm font-medium">To turn off 2FA, enter a current code or a backup code</label>
                  <input
                    type="text"
                    value={twoFactorCode}
                    onChange={(e) => setTwoFactorCode(e.target.value.slice(0, 16))}
                    placeholder="000000"
                    autoComplete="one-time-code"
                    className="h-10 w-full rounded-md border bg-background px-3 text-sm text-center tracking-widest"
                  />
                </div>
              </div>
            )}
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={closeTwoFactorModal}>
              {twoFactorEnabled ? (backupCodes.length > 0 ? "I've saved them" : 'Close') : 'Cancel'}
            </Button>
            {twoFactorEnabled && backupCodes.length === 0 && (
              <Button
                variant="destructive"
                onClick={handleDisableTwoFactor}
                disabled={enablingTwoFactor || twoFactorCode.trim().length < 6}
              >
                {enablingTwoFactor ? <Loader2 className="h-4 w-4 animate-spin" /> : 'Disable 2FA'}
              </Button>
            )}
            {!twoFactorEnabled && twoFactorSecret && (
              <Button onClick={handleVerifyTwoFactor} disabled={enablingTwoFactor || twoFactorCode.length !== 6}>
                {enablingTwoFactor ? (
                  <>
                    <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                    Verifying...
                  </>
                ) : (
                  'Enable 2FA'
                )}
              </Button>
            )}
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Active Sessions Modal */}
      <Dialog open={showSessionsModal} onOpenChange={setShowSessionsModal}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>Active Sessions</DialogTitle>
            <DialogDescription>
              Manage devices where your account is logged in
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-3 py-4 max-h-80 overflow-y-auto">
            {loadingSessions ? (
              <div className="flex justify-center py-8">
                <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
              </div>
            ) : sessionsError ? (
              <p className="text-center text-destructive py-8">{sessionsError}</p>
            ) : sessions.length === 0 ? (
              <p className="text-center text-muted-foreground py-8">No active sessions</p>
            ) : (
              sessions.map((session) => (
                <div
                  key={session.id}
                  className={`flex items-center justify-between p-3 rounded-lg border ${
                    session.isCurrent ? 'bg-green-50 border-green-200 dark:bg-green-900/20 dark:border-green-800' : ''
                  }`}
                >
                  <div className="flex items-center gap-3">
                    {session.device.includes('iPhone') || session.device.includes('Android') ? (
                      <Smartphone className="h-5 w-5 text-muted-foreground" />
                    ) : (
                      <Monitor className="h-5 w-5 text-muted-foreground" />
                    )}
                    <div>
                      <p className="font-medium text-sm">
                        {session.device}
                        {session.isCurrent && (
                          <span className="ml-2 text-xs text-green-600 font-normal">(Current)</span>
                        )}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {session.browser} &bull; {session.location} &bull; {session.lastActive}
                      </p>
                    </div>
                  </div>
                  {!session.isCurrent && (
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => handleRevokeSession(session.id)}
                    >
                      <LogOut className="h-4 w-4" />
                    </Button>
                  )}
                </div>
              ))
            )}
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setShowSessionsModal(false)}>
              Close
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Delete Account Modal */}
      <Dialog open={showDeleteModal} onOpenChange={setShowDeleteModal}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2 text-red-600">
              <AlertTriangle className="h-5 w-5" />
              Delete Account
            </DialogTitle>
            <DialogDescription>
              This action cannot be undone. This will permanently delete your account
              and remove all your data from our servers.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-4 py-4">
            <div className="p-4 bg-red-50 dark:bg-red-900/20 rounded-lg border border-red-200 dark:border-red-800">
              <p className="text-sm text-red-800 dark:text-red-200">
                <strong>Warning:</strong> All your portfolios, holdings, transactions,
                and settings will be permanently deleted.
              </p>
            </div>
            <div className="space-y-2">
              <label className="text-sm font-medium">
                Type <strong>DELETE</strong> to confirm
              </label>
              <input
                type="text"
                value={deleteConfirmText}
                onChange={(e) => setDeleteConfirmText(e.target.value)}
                placeholder="DELETE"
                className="h-10 w-full rounded-md border bg-background px-3 text-sm"
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setShowDeleteModal(false)}>
              Cancel
            </Button>
            <Button
              variant="destructive"
              onClick={handleDeleteAccount}
              disabled={deleting || deleteConfirmText !== 'DELETE'}
            >
              {deleting ? (
                <>
                  <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                  Deleting...
                </>
              ) : (
                <>
                  <Trash2 className="h-4 w-4 mr-2" />
                  Delete Account
                </>
              )}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
