"""Setting item definitions for the admin console (Config).

When adding a key, also update ``system_settings_defaults.py`` and ``settings.py``
(see CLAUDE.md "Settings management").

Keys of each item:

- ``key`` / ``category`` / ``value_type``: required.
- ``label``: default English label. Display text is translated in the frontend
  (via ``config.field.<KEY>`` in the dictionary; this label is used if absent).
- ``secret``: the value is not returned to the UI (masked as ``********``).
- ``choices``: for items with options. Pairs of value and display label.
- ``restart_scopes``: set on settings **read only at startup**. On save, the admin console shows
  "restart required" and lets you request a restart from there
  (:mod:`shared.kernel.restart`). If empty, the setting applies on save.
"""

from __future__ import annotations

from shared.kernel.restart import RestartScope

# Settings read only at startup (evaluated once in the application factory)
_RESTART_WEB: tuple[str, ...] = (RestartScope.WEB.value,)

SYSTEM_SETTING_DEFINITIONS: list[dict[str, object]] = [
    # --- Authentication ---
    {
        # ⚠ **This is the upper bound on "time until a suspension takes effect"** (ADR-0076 §5).
        #   Verification doesn't hit the DB, so a suspended user is rejected at the next refresh.
        #   The longer it is, the later suspensions and permission revocations take effect.
        "key": "ACCESS_TOKEN_EXPIRES_SECONDS",
        "category": "auth",
        "label": "Access token lifetime (seconds)",
        "value_type": "integer",
    },
    {
        "key": "REFRESH_TOKEN_EXPIRES_SECONDS",
        "category": "auth",
        "label": "Refresh token lifetime (seconds)",
        "value_type": "integer",
    },
    {
        # Rotation continues even when false. A change takes effect from the next refresh (ADR-0101)
        "key": "REFRESH_TOKEN_SLIDING_ENABLED",
        "category": "auth",
        "label": "Extend the refresh token lifetime on each refresh",
        "value_type": "boolean",
    },
    {
        "key": "SESSION_COOKIE_SECURE",
        "category": "auth",
        "label": "Secure cookie (HTTPS only)",
        "value_type": "boolean",
    },
    {
        "key": "PASSWORD_RESET_TOKEN_TTL_SECONDS",
        "category": "auth",
        "label": "Password reset token TTL (seconds)",
        "value_type": "integer",
    },
    {
        "key": "RECENT_SIGN_IN_SECONDS",
        "category": "auth",
        "label": "Seconds after sign-in that passkey and email changes are allowed",
        "value_type": "integer",
    },
    {
        "key": "LOGIN_MAX_FAILURES",
        "category": "auth",
        "label": "Login failures allowed per window (0 = unlimited)",
        "value_type": "integer",
    },
    {
        "key": "LOGIN_FAILURE_WINDOW_SECONDS",
        "category": "auth",
        "label": "Login failure window (seconds)",
        "value_type": "integer",
    },
    {
        "key": "LOGIN_LOCK_SECONDS",
        "category": "auth",
        "label": "Login lock duration after too many failures (seconds)",
        "value_type": "integer",
    },
    # --- Two-factor authentication (TOTP) ---
    {
        "key": "TOTP_ISSUER",
        "category": "two_factor",
        "label": "Issuer shown in authenticator apps",
        "value_type": "string",
    },
    {
        "key": "TOTP_VALID_WINDOW",
        "category": "two_factor",
        "label": "Accepted time-step drift",
        "value_type": "integer",
    },
    # --- Passkeys (WebAuthn) ---
    {"key": "WEBAUTHN_RP_ID", "category": "passkey", "label": "Relying party ID (domain)", "value_type": "string"},
    {"key": "WEBAUTHN_RP_NAME", "category": "passkey", "label": "Relying party name", "value_type": "string"},
    {"key": "WEBAUTHN_ORIGIN", "category": "passkey", "label": "Expected browser origin", "value_type": "string"},
    {
        "key": "WEBAUTHN_CHALLENGE_TTL_SECONDS",
        "category": "passkey",
        "label": "Challenge lifetime (seconds)",
        "value_type": "integer",
    },
    # --- General ---
    {"key": "APP_BASE_URL", "category": "general", "label": "Application base URL", "value_type": "string"},
    {"key": "LANGUAGES", "category": "general", "label": "Selectable languages", "value_type": "list"},
    {
        "key": "DEFAULT_LOCALE",
        "category": "general",
        "label": "Default locale",
        "value_type": "string",
        "choices": [["en", "English"], ["ja", "日本語"]],
    },
    {
        "key": "DEFAULT_THEME",
        "category": "general",
        "label": "Default theme",
        "value_type": "string",
        "choices": [["system", "Follow the OS"], ["light", "Light"], ["dark", "Dark"]],
    },
    {
        "key": "CORS_ALLOWED_ORIGINS",
        "category": "general",
        "label": "CORS allowed origins",
        "value_type": "list",
        "restart_scopes": _RESTART_WEB,
    },
    {
        "key": "TRUSTED_PROXY_HOPS",
        "category": "general",
        "label": "Trusted reverse proxy hops",
        "value_type": "integer",
    },
    # --- Mail ---
    {"key": "MAIL_ENABLED", "category": "mail", "label": "Enable mail sending", "value_type": "boolean"},
    {"key": "MAIL_SERVER", "category": "mail", "label": "SMTP server", "value_type": "string"},
    {"key": "MAIL_PORT", "category": "mail", "label": "SMTP port", "value_type": "integer"},
    {"key": "MAIL_USE_TLS", "category": "mail", "label": "Use STARTTLS", "value_type": "boolean"},
    {"key": "MAIL_USE_SSL", "category": "mail", "label": "Use SSL", "value_type": "boolean"},
    {"key": "MAIL_USERNAME", "category": "mail", "label": "SMTP username", "value_type": "string"},
    {"key": "MAIL_PASSWORD", "category": "mail", "label": "SMTP password", "value_type": "string", "secret": True},
    {"key": "MAIL_DEFAULT_SENDER", "category": "mail", "label": "Default sender address", "value_type": "string"},
    # --- Logging ---
    {
        "key": "LOG_LEVEL",
        "category": "logging",
        "label": "Log level",
        "value_type": "string",
        "choices": [["DEBUG", "DEBUG"], ["INFO", "INFO"], ["WARNING", "WARNING"], ["ERROR", "ERROR"]],
        "restart_scopes": _RESTART_WEB,
    },
    {
        "key": "LOG_TO_DATABASE",
        "category": "logging",
        "label": "Write logs to database",
        "value_type": "boolean",
        "restart_scopes": _RESTART_WEB,
    },
    {
        # Applied on save (the handler reads it for every record), so no
        # restart_scopes.
        "key": "LOG_DB_MIN_LEVEL",
        "category": "logging",
        "label": "Minimum level written to the database",
        "value_type": "string",
        "choices": [
            ["DEBUG", "DEBUG"],
            ["INFO", "INFO"],
            ["WARNING", "WARNING"],
            ["ERROR", "ERROR"],
            ["CRITICAL", "CRITICAL"],
        ],
    },
    {
        # Re-read on every purge, so no restart_scopes (ADR-0075 §3).
        "key": "LOG_RETENTION_DAYS",
        "category": "logging",
        "label": "Keep application logs for (days, 0 = forever)",
        "value_type": "integer",
    },
    {
        "key": "AUDIT_LOG_RETENTION_DAYS",
        "category": "logging",
        "label": "Keep audit logs for (days, 0 = forever)",
        "value_type": "integer",
    },
    {
        # Re-read on every purge, so no restart_scopes (ADR-0109).
        "key": "DIAGNOSTICS_RETENTION_DAYS",
        "category": "logging",
        "label": "Keep diagnostic reports from the apps for (days, 0 = forever)",
        "value_type": "integer",
    },
    # --- Notifications (ADR-0081 §3) ---
    # Read on every send, so no restart_scopes.
    {
        "key": "WEB_PUSH_VAPID_PRIVATE_KEY_FILE",
        "category": "notification",
        "label": "Web Push VAPID private key file (PEM)",
        "value_type": "string",
    },
    {
        "key": "WEB_PUSH_SUBJECT",
        "category": "notification",
        "label": "Web Push contact (mailto:)",
        "value_type": "string",
    },
    {
        # ADR-0081 §5. Read on every send, so no restart_scopes.
        "key": "FCM_SERVICE_ACCOUNT_FILE",
        "category": "notification",
        "label": "Firebase service account key file (JSON) for app notifications",
        "value_type": "string",
    },
    # --- Latest mobile app version (ADR-0081 §4) ---
    # The answer is re-read every 5 minutes, so no restart_scopes.
    {
        "key": "APP_RELEASE_S3_ENDPOINT_URL",
        "category": "app_release",
        "label": "Release storage endpoint",
        "value_type": "string",
    },
    {
        "key": "APP_RELEASE_S3_REGION",
        "category": "app_release",
        "label": "Release storage region",
        "value_type": "string",
    },
    {"key": "APP_RELEASE_S3_BUCKET", "category": "app_release", "label": "Release bucket", "value_type": "string"},
    {
        "key": "APP_RELEASE_S3_OBJECT_KEY",
        "category": "app_release",
        "label": "Latest release manifest (latest.json)",
        "value_type": "string",
    },
    {
        "key": "APP_RELEASE_S3_ACCESS_KEY_ID",
        "category": "app_release",
        "label": "Release storage access key ID (read-only key)",
        "value_type": "string",
    },
    {
        "key": "APP_RELEASE_S3_SECRET_ACCESS_KEY_FILE",
        "category": "app_release",
        "label": "Release storage secret key file",
        "value_type": "string",
    },
    {
        "key": "APP_RELEASE_DOWNLOAD_URL",
        "category": "app_release",
        "label": "Download page URL",
        "value_type": "string",
    },
    # --- SSO (federation with an external IdP; ADR-0077 §1 / ADR-0076 §3) ---
    # The endpoint and client auth method are not read only at startup; they take effect
    # from the next authorization request, so no restart is needed.
    {"key": "OIDC_ENABLED", "category": "sso", "label": "Enable SSO", "value_type": "boolean"},
    {
        "key": "OIDC_DISPLAY_NAME",
        "category": "sso",
        "label": "Sign-in button label",
        "value_type": "string",
    },
    # The federation target (issuer and client ID) is held per tenant in tenants (ADR-0079 §4).
    # These two are initial values for creating the default tenant; the issuer is also the
    # counterpart of the periodic reconciliation (ADR-0077 §7).
    {
        "key": "OIDC_ISSUER",
        "category": "sso",
        "label": "Issuer URL of the reconciled tenant (each tenant has its own)",
        "value_type": "string",
    },
    {
        "key": "OIDC_CLIENT_ID",
        "category": "sso",
        "label": "Client ID used when the default tenant was created",
        "value_type": "string",
    },
    {
        "key": "OIDC_CLIENT_SECRET",
        "category": "sso",
        "label": "Client secret (client_secret_basic only)",
        "value_type": "string",
        "secret": True,
    },
    {
        "key": "OIDC_CLIENT_AUTH_METHOD",
        "category": "sso",
        "label": "Token endpoint authentication",
        "value_type": "string",
        "choices": [
            ["client_secret_basic", "client_secret_basic"],
            ["private_key_jwt", "private_key_jwt"],
        ],
    },
    {
        "key": "OIDC_PRIVATE_KEY_FILE",
        "category": "sso",
        "label": "Private key file (private_key_jwt only)",
        "value_type": "string",
    },
    {
        "key": "OIDC_PRIVATE_KEY_KID",
        "category": "sso",
        "label": "Private key ID (kid)",
        "value_type": "string",
    },
    {
        "key": "MACHINE_CLIENT_ID",
        "category": "sso",
        "label": "Service account client ID (empty = do not reconcile with the identity provider)",
        "value_type": "string",
    },
    {"key": "OIDC_SCOPES", "category": "sso", "label": "Requested scopes", "value_type": "list"},
    {"key": "OIDC_REDIRECT_URI", "category": "sso", "label": "Redirect URI", "value_type": "string"},
    {
        "key": "OIDC_RP_LOGOUT_ENABLED",
        "category": "sso",
        "label": "Sign out of the identity provider too (affects other apps)",
        "value_type": "boolean",
    },
    {
        "key": "OIDC_POST_LOGOUT_REDIRECT_URI",
        "category": "sso",
        "label": "Post-logout redirect URI",
        "value_type": "string",
    },
    {
        "key": "OIDC_ACR_VALUES",
        "category": "sso",
        "label": "Required authentication context (acr_values, empty = do not request)",
        "value_type": "list",
    },
    {"key": "OIDC_EMAIL_CLAIM", "category": "sso", "label": "Email claim", "value_type": "string"},
    {
        "key": "OIDC_USERNAME_CLAIM",
        "category": "sso",
        "label": "Display name claim",
        "value_type": "string",
    },
    {
        "key": "OIDC_DEFAULT_ROLES",
        "category": "sso",
        "label": "Roles granted on first login",
        "value_type": "list",
    },
    {
        # ⚠ **Only the default roles are re-derived** (ADR-0077 §6). When true, roles added in
        #   the admin console **disappear on every login**.
        "key": "OIDC_ROLE_SYNC",
        "category": "sso",
        "label": "Re-apply the default roles on every login",
        "value_type": "boolean",
    },
    {
        "key": "OIDC_AUTO_PROVISION",
        "category": "sso",
        "label": "Create unknown users on first login",
        "value_type": "boolean",
    },
    {
        "key": "OIDC_LINK_BY_EMAIL",
        "category": "sso",
        "label": "Link to an existing account by verified email (check what the IdP means by verified)",
        "value_type": "boolean",
    },
    {
        "key": "OIDC_ALLOWED_EMAIL_DOMAINS",
        "category": "sso",
        "label": "Accepted email domains (empty = any)",
        "value_type": "list",
    },
    {
        "key": "OIDC_LOGIN_TRANSACTION_TTL_SECONDS",
        "category": "sso",
        "label": "Authorization round trip TTL (seconds)",
        "value_type": "integer",
    },
    {
        "key": "OIDC_LOGIN_TICKET_TTL_SECONDS",
        "category": "sso",
        "label": "Hand-off ticket TTL (seconds)",
        "value_type": "integer",
    },
    {
        "key": "LOCAL_LOGIN_ENABLED",
        "category": "auth",
        "label": "Allow password and passkey sign-in",
        "value_type": "boolean",
    },
    {
        "key": "LOCAL_TWO_FACTOR_REQUIRED",
        "category": "auth",
        "label": "Require two-factor authentication for password sign-in",
        "value_type": "boolean",
    },
]

SYSTEM_SETTING_DEFINITIONS_BY_KEY: dict[str, dict[str, object]] = {
    str(definition["key"]): definition for definition in SYSTEM_SETTING_DEFINITIONS
}

__all__ = ["SYSTEM_SETTING_DEFINITIONS", "SYSTEM_SETTING_DEFINITIONS_BY_KEY"]
