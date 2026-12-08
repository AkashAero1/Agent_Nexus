# IT Security Policy

Nexora Ltd. Version 3.0. Owner: Information Security.

## 1. Passwords and Authentication

Passwords must be at least 14 characters long. Multi-factor authentication (MFA) is mandatory for email, the VPN, source control and all production systems. Passwords must never be shared or reused across services; use the company password manager.

## 2. Devices

Company laptops must have full-disk encryption enabled, automatic updates turned on and the screen lock set to activate after 5 minutes of inactivity. Personal devices may only access email through the managed mobile app.

## 3. Data Classification

- Public: may be shared freely.
- Internal: for employees only, the default for company documents.
- Confidential: customer data, financial results before publication, and personnel records. Must be encrypted at rest and in transit.
- Restricted: credentials and cryptographic keys. Stored only in the secrets vault.

## 4. Incident Reporting

Suspected security incidents, including lost devices and phishing emails that were clicked, must be reported to security@nexora.example within 1 hour of discovery. Do not attempt to investigate on your own.

## 5. Access Reviews

Managers review their team's system access every quarter. Access is removed within 24 hours when an employee leaves the company.

## 6. Use of AI Tools

Confidential or restricted data must not be pasted into external AI tools. The internal assistant, Agent Nexus, is approved for internal and confidential data because it runs on company infrastructure and logs every action for audit.
