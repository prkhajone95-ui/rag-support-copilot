# Login and SSO Issues

## Can't Log In with Email/Password

1. Confirm you're using the email address your workspace invite was sent to — Loopline accounts are tied to a single email and there's no username option.
2. Use "Forgot Password" on the login page. Reset links expire after 1 hour.
3. If you don't receive the reset email within a few minutes, check spam and confirm your workspace hasn't restricted your account (ask your workspace Admin or Owner).

## SSO/SAML Login Failing (Enterprise only)

SSO is available on the Enterprise plan and is configured by your workspace Admin under Settings > Security > SSO. Common causes of SSO login failures:

- **Certificate expired**: SAML certificates issued by your identity provider (Okta, Azure AD, OneLogin, etc.) typically expire after 1-3 years. If SSO suddenly stops working for the whole workspace at once, this is the most common cause — your Admin will need to upload the renewed certificate.
- **Email mismatch**: the email in the SAML assertion from your identity provider must exactly match the email on your Loopline account. A mismatch (e.g. due to a recent email change) will cause a "no matching account" error.
- **Clock skew**: SAML assertions are time-sensitive. If your identity provider's server clock is more than 5 minutes off, assertions may be rejected as expired.

## Two-Factor Authentication Locked Out

If you've lost access to your 2FA device, use one of your backup codes (generated when you first enabled 2FA) to log in, then reconfigure 2FA from Settings > Security. If you don't have backup codes, your workspace Owner can disable 2FA on your account from the Members page — this requires Owner-level access for security reasons.

## Session Expired Repeatedly

Loopline sessions last 30 days by default. If you're being logged out more frequently than that, check whether your browser is set to clear cookies on exit, or whether a browser extension is blocking third-party cookies needed for the session to persist.
