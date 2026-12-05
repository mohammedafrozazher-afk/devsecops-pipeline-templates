# devsecops-pipeline-templates

A working CI/CD pipeline with security built in, not bolted on. Every push builds a small sample service and runs it through quality and security gates. Pushes to `main` then stop at a production approval before the (simulated) deploy.

The same pipeline is provided for **GitHub Actions** (running live in this repo) and **Jenkins** (`templates/Jenkinsfile`), plus pre-commit hooks that catch problems before code leaves a laptop.

## The gates

```mermaid
flowchart LR
  push[Push / PR] --> test[Lint + unit tests]
  push --> sast[SAST: Bandit]
  push --> secrets[Secret scan: gitleaks, full history]
  push --> deps[Dependency audit: pip-audit]
  test & sast & secrets & deps --> build[Build image]
  build --> smoke[Smoke test: runs as non-root, answers correctly]
  smoke --> vuln[Image scan: Trivy, fail on fixable CRITICAL]
  vuln --> iac[Dockerfile misconfig scan: Trivy]
  iac --> sbom[SBOM: SPDX artifact]
  sbom --> approve{{Approval: production environment}}
  approve --> deploy[Deploy]
```

| Gate | Tool | Fails the build when |
| --- | --- | --- |
| Lint | Ruff | style or obvious bug patterns |
| Unit tests | pytest | any test fails |
| Static analysis | Bandit | medium or high severity issue in the code |
| Secrets | gitleaks | a key, token or password anywhere in the git history |
| Dependencies | pip-audit | a pinned dependency has a known vulnerability |
| Smoke test | curl, docker inspect | the image does not start, answer correctly, or runs as root |
| Image vulnerabilities | Trivy | a CRITICAL vulnerability with a fix available |
| Dockerfile config | Trivy | HIGH or CRITICAL misconfiguration |
| SBOM | Syft (anchore/sbom-action) | (never fails; produces the software bill of materials) |
| Production | GitHub environment / Jenkins `input` | nobody approves |

HIGH image vulnerabilities are reported without failing. Every gate's threshold is a team decision; these are a sensible starting point.

## The sample service

`app/main.py` is a small currency-quote API (made-up rates) written to pass these gates: input validation, `Decimal` money, no Python version in the `Server` header, binds to `127.0.0.1` unless told otherwise, and runs as UID 10001 in a multi-stage, slim image with a health check.

```bash
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q
python -m app.main     # http://127.0.0.1:8080/quote?from=USD&to=CAD&amount=100
```

## Use it in your own repo

1. Copy `.github/workflows/devsecops.yml` (or `templates/Jenkinsfile`).
2. Replace the build, test and smoke-test commands with your service's.
3. In GitHub: **Settings → Environments → New environment → `production` → Required reviewers**. Without reviewers the deploy job runs without waiting.
4. Copy `templates/pre-commit-config.yaml` to `.pre-commit-config.yaml` and run `pre-commit install`.
5. Keep `.github/dependabot.yml` so pinned versions get update pull requests, which the pipeline then scans.

## Notes

- Scanner images and dev tools are pinned to exact versions so a new scanner release cannot break builds unexpectedly; Dependabot proposes updates.
- For extra supply-chain safety, pin third-party GitHub Actions to a full commit SHA instead of a tag.
- The deploy step is simulated: it shows where a registry push and a Kubernetes or ECS rollout would go.

## License

MIT
