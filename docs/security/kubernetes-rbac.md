# Kubernetes RBAC - AI Diagnostics

## Objective

Implement least-privilege access for a future AI-powered
Kubernetes diagnostic agent.

The agent must collect operational evidence without
receiving administrative privileges.

## Environment

- Local Kubernetes kind multi-node cluster.
- Cluster context: kind-devops-lab-multi.
- Authorized namespace: helm-dev.
- Kubernetes RBAC authorization.

## Architecture

AI Diagnostics Agent
  -> ServiceAccount: ai-diagnostics
  -> RoleBinding: ai-diagnostics-reader
  -> Role: diagnostic-reader
  -> Namespace: helm-dev

## Kubernetes resources

| Resource | Name |
|---|---|
| ServiceAccount | ai-diagnostics |
| Role | diagnostic-reader |
| RoleBinding | ai-diagnostics-reader |
| Namespace | helm-dev |

## Authorized permissions

- Get, list and watch Pods.
- Get Pod logs.
- Get, list and watch Services.
- Get, list and watch Events.
- Get, list and watch Deployments.
- Get, list and watch ReplicaSets.

## Verified restrictions

- Reading Kubernetes Secrets.
- Creating or deleting Pods.
- Modifying Deployments.
- Executing commands inside Pods.
- Creating RBAC Roles.
- Creating ServiceAccount tokens.
- Listing cluster Nodes.
- Listing Pods in helm-qa.
- Listing Pods in helm-prod.
- Reading Pod logs in helm-prod.

These operations were verified as unauthorized.

## Security controls

- Dedicated ServiceAccount identity.
- Namespace-scoped Role and RoleBinding.
- No administrative credentials for the agent.
- Automatic ServiceAccount token mounting disabled.
- Short-lived tokens requested through TokenRequest.
- Independent temporary kubeconfig.
- Certificate authority verification.
- Temporary credential files removed after testing.
- No credentials committed to Git.

Removing a local kubeconfig does not immediately revoke
a previously issued token.

## Validation results

Validation performed on December 10, 2026.

- Server-side dry run: passed.
- Kubernetes resource creation: passed.
- Authorization checks using impersonation: 19/19.
- Real ServiceAccount authentication: passed.
- Authorized API operations: 6/6.
- Forbidden and restricted operations: 11/11.
- Existing application availability: maintained.

No Events were present during the real access test,
but the Events list request completed successfully.

## Deployment

The target namespace must already exist.

Apply the manifests using:

    kubectl --context kind-devops-lab-multi apply \
      -k kubernetes/rbac/ai-diagnostics

## AI integration

The future diagnostic agent will use this identity to
collect Kubernetes operational evidence.

The language model must not receive Kubernetes credentials.

Collected logs and resource data must be reviewed and
sanitized before being sent to an external model.

The agent will initially provide diagnostic recommendations
without modifying Kubernetes resources.

## Scope

This implementation is a local laboratory exercise.

No customer environments or production cloud resources
are connected to the AI agent.

The AI application itself has not yet been implemented.
