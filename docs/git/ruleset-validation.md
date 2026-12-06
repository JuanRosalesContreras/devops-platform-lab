# GitHub Ruleset Validation

## Repository

- Repository: JuanRosalesContreras/devops-platform-lab
- Protected branch: main
- Ruleset: protect-main
- Ruleset ID: 28718244
- Enforcement: active

## Branch protection

- Restrict branch deletion.
- Block force pushes.
- Require pull requests.
- Require successful status checks.
- Require branches to be up to date.
- Require conversation resolution.
- No bypass actors.

## Required status checks

- Python Tests
- Docker Build & Smoke Test
- Helm Validation and Package

## Direct push validation

- Test commit: 819d22d
- GitHub error: GH013
- Direct push: rejected
- Main before: 4abd26c
- Main after: 4abd26c

Result: PASS

## Required CI checks validation

- Failed CI blocking: pending validation.
- Successful CI allowing merge: pending validation.
