# GitHub Ruleset Validation

## Repository

- Repository: JuanRosalesContreras/devops-platform-lab
- Protected branch: main
- Ruleset: protect-main
- Ruleset ID: 28718244
- Enforcement: active at validation time.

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

## Test 1 - Direct push protection

- Test commit: 819d22d
- GitHub error: GH013
- Direct push: rejected
- Main before: 4abd26c
- Main after: 4abd26c

Result: PASS

## Test 2 - Failed CI protection

- Pull request: #11
- Test commit: 236c9ec
- Python Tests: failure
- Docker Build & Smoke Test: success
- Helm Validation and Package: success
- Mergeable: true
- Merge state: blocked

Result: PASS

### Evidence

- Pull request: https://github.com/JuanRosalesContreras/devops-platform-lab/pull/11
- Python Tests: https://github.com/JuanRosalesContreras/devops-platform-lab/actions/runs/47613779911/job/145969168102
- Docker Build: https://github.com/JuanRosalesContreras/devops-platform-lab/actions/runs/47613779911/job/145969168388
- Helm CI: https://github.com/JuanRosalesContreras/devops-platform-lab/actions/runs/47613779753/job/145969168001

## Test 3 - Successful CI after correction

The temporary failing test was removed.

Acceptance criteria:

- Python Tests: success.
- Docker Build & Smoke Test: success.
- Helm Validation and Package: success.
- Pull request eligible for merge.
- Branch protection remains active.

The final result must be verified in GitHub Actions
before merging the pull request.

## Operational standard

All changes targeting main must be submitted through
a pull request and satisfy the required checks.

Branch protection must not be disabled to bypass
failed automated validations.
