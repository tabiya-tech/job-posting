# Security Policy

The Job Posting Service team and community take security bugs in this project seriously. We appreciate your efforts to disclose your findings in a coordinated way, and will make every effort to acknowledge your contributions.

## Reporting a Vulnerability

**Please don't report security vulnerabilities through public GitHub issues, pull requests, or discussions.**

Email [hi@tabiya.org](mailto:hi@tabiya.org) instead, with a subject line starting with `Security:`.

Include as much of the following as you can:

- **What is affected:** the part of the Job Posting Service (for example the HTTP API, authentication/API key handling, rate limiting, the worker or pipeline stages, MongoDB persistence, or the Docker setup) and the commit you tested.
- **The type of issue:** for example authentication bypass, cross-source data exposure, injection, or privilege escalation.
- **How to reproduce it:** steps or a proof of concept.
- **The impact:** what an attacker could do with it.
- **A suggested fix**, if you have one.

Don't include real personal data or live API keys in your report. If you came across any, describe what kind of data it was rather than sending it.

## What to Expect

- We'll confirm we've received your report within **3 business days**.
- We'll send you a first assessment within **10 business days**, and keep you updated while we work on a fix.
- We'll tell you when the issue is fixed and agree on a disclosure date with you. Please don't disclose the issue publicly before then.
- We'd like to credit you when we disclose the issue. Tell us if you'd rather stay anonymous.

## Scope

**In scope:** the code and configuration in this repository, including the HTTP API, worker, pipeline stages, authentication and rate limiting, scripts, and the Docker setup.

**Out of scope:**

- **Deployments run by other operators.** Each operator runs its own Job Posting Service deployment. If the problem is in an operator's own configuration, contact that operator. If it's in the code here, report it to us.
- **External services** such as hosted MongoDB providers, or separate classifier and reranker services (report issues in those services to their respective repositories or providers).
- **Known vulnerabilities in dependencies.** Report those to the dependency's maintainers. If the Job Posting Service uses a dependency in a way that makes it exploitable, do report that to us.
- Denial-of-service attacks, social engineering, and physical attacks.

## Testing Guidelines

- Test against your own instance. The [Getting Started guide](docs/getting-started/README.md) shows how to run one locally. Don't test against deployments you don't operate.
- Don't access, change, or delete other people's data. If you get access to sensitive data by accident, stop, don't keep it, and tell us in your report.
- Don't run load tests or automated scans against live services.

## Supported Versions

The Job Posting Service doesn't publish versioned releases yet. We fix security issues on the `main` branch. If you run your own deployment, keep it up to date with `main` to get security fixes.
