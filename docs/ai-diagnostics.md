# AI-Powered DevOps Diagnostics

## Overview

This laboratory implements a read-only Kubernetes
diagnostics agent using Python and the OpenAI Responses API.

The agent collects Kubernetes evidence through a restricted
ServiceAccount, sanitizes the information and requests a
structured diagnosis from a large language model.

This implementation is a proof of concept and is not
approved for production or customer environments.

## Architecture

    DevOps Engineer
           |
        agent.py
           |
           +---- llm.py
           |        |
           |     budget.py
           |        |
           |     Financial ledger
           |        |
           |     OpenAI API
           |
           +---- collector.py
                    |
                 Kubernetes RBAC
                    |
                 Kubernetes helm-dev
                    |
                 sanitizer.py
                    |
                 Sanitized evidence
                    |
                 JSON diagnosis
                    |
                 Human review

## Components

| Module | Responsibility |
|---|---|
| agent.py | Agent orchestration and CLI |
| llm.py | Controlled OpenAI API client |
| budget.py | Persistent local financial controls |
| collector.py | Read-only Kubernetes evidence collection |
| sanitizer.py | Allowlisted evidence transformation |
| evaluate.py | Fixed dataset evaluation |

## Kubernetes scope

- Cluster context: kind-devops-lab-multi
- Namespace: helm-dev
- Workload: devops-dev-api
- ServiceAccount: ai-diagnostics
- Role: diagnostic-reader

The laboratory uses a temporary ServiceAccount token
and an independent kubeconfig.

Administrative access is required locally to prepare
the temporary authentication configuration.
Evidence collection uses the restricted identity.

## Execution

Run the following commands from the repository root.

### Collect evidence without OpenAI

    .venv/bin/python -m ai_diagnostics.agent --collect-only

This is also the default execution mode:

    .venv/bin/python -m ai_diagnostics.agent

### Run AI diagnostics

    .venv/bin/python -m ai_diagnostics.agent --live

This mode requires an OpenAI API key.
Enter the key only at the hidden interactive prompt.

The live agent allows up to two API requests and
one authorized tool execution.

### Run model evaluations

    .venv/bin/python -m ai_diagnostics.evaluate

This command performs up to five paid API requests.

It must not be executed automatically by the
standard continuous integration pipeline.

## Security controls

- Kubernetes least-privilege RBAC.
- Restricted namespace and workload.
- Temporary ServiceAccount authentication.
- Independent kubeconfig.
- Explicit tool and argument validation.
- No execution of model-generated shell commands.
- No autonomous workload modifications.
- Sanitized pod, log and event evidence.
- No raw logs or manifests sent to the model.
- Structured JSON output validation.
- Human review required.

Temporary kubeconfig deletion does not immediately
revoke the underlying ServiceAccount token.

The sanitization layer reduces disclosure risks but
does not guarantee complete confidentiality or
protection against manipulated evidence.

## Financial controls

The laboratory uses the following local policy:

- Model: gpt-6-luna.
- Internal budget: USD 3.00.
- Reservation per API request: USD 0.001.
- Automatic retries: disabled.
- Built-in paid API tools: blocked.

The financial ledger is stored outside Git:

    ~/.local/state/devops-platform-lab/ai-budget.txt

The current implementation expects an existing ledger
from the laboratory setup.

The ledger must not be reset to bypass spending controls.

Local estimates do not replace provider billing records
and are not an absolute account-level spending limit.

## Automated tests

    .venv/bin/python -m pytest -W error -q

The standard test suite uses simulated API responses,
mocked Kubernetes collection and temporary financial
ledgers for AI unit tests.

No real OpenAI API key is required by these tests.

## Continuous integration

The existing CI workflow runs the Python test suite
and validates the application container and Helm chart.

Paid AI evaluations and live agent execution are
separate manual operations.

Remote CI verification is required before merging.

## Validated laboratory results

| Validation | Result |
|---|---|
| Python test suite | 83 passed |
| Kubernetes RBAC checks | 11 of 11 passed |
| Synthetic AI evaluation dataset | 5 of 5 correct |
| Healthy workload diagnosis | Correct |
| Experimental CrashLoopBackOff diagnosis | Correct |
| Experimental fault cleanup | Successful |
| Modular agent live execution | Successful |
| Autonomous remediation | None |

The evaluation dataset is intentionally small.
Its results do not establish production accuracy.

## Example diagnosis

    {
      "health": "healthy",
      "cause_code": "NONE",
      "evidence_refs": ["deployment", "pods"],
      "explanation": "No se observan fallos.",
      "recommendation": "Continuar con el monitoreo."
    }

## Limitations

- Local laboratory execution only.
- Single predefined workload.
- No autonomous remediation.
- No permanent agent deployment.
- No production approval.
- Local financial ledger is not distributed.
- Financial bootstrap is specific to the current lab.
- Limited evaluation dataset.
- Health classification does not establish
  end-to-end application availability.

## Future improvements

- Additional infrastructure collectors.
- Stronger evidence and policy validation.
- Expanded evaluation datasets.
- Centralized observability.
- Managed workload identity.
- Distributed financial controls.
- Secure containerized agent deployment.
- Retrieval-augmented generation.
- Specialized multi-agent workflows.
