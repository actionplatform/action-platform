# Report checks from a CI you run yourself

The platform gates a merge on the checks the code host shows for the pull request: `pull_requests_merge` waits for them, and `pipelines_checks` reads the same list for a branch, a commit or a pull request. A CI that runs on your own machine or server (a self-hosted PHP CI, Jenkins, any script) joins that gate by posting **commit statuses** to the code host. Nothing else on the platform has to change.

## How a check is read

For a GitHub repository the platform reads the status rollup of the pull request's head commit. Check runs (what GitHub Actions posts) and commit statuses (what any other tool posts) are both in it. Each entry has a name and a state:

| State the CI posts | What the platform shows |
|---|---|
| `pending` | waiting |
| `success` | passed |
| `failure` or `error` | failed |

A pull request is ready to merge when every check that exists is `success`. A check that is missing is not waited for, so make the CI post `pending` as soon as it starts: the merge then waits for the result.

## Post a status

Authenticate with a token that may write commit statuses on the repository, and post one status per check name (`context`) for the commit under test:

```
POST /repos/<owner>/<repo>/statuses/<sha>
{"state": "pending", "context": "ci/tests", "description": "running", "target_url": "https://ci.example.com/builds/42"}
```

Post it again with `success` or `failure` when the build ends. `target_url` is the link people follow from the pull request to the build log. Use one stable `context` per job (`ci/tests`, `ci/lint`) so a re-run replaces the previous answer.

## Connect the CI to the app

`set_app_ci` points an app at the job that already builds it, and `add_ci_host` registers a Jenkins server the platform may read. A CI that only posts statuses needs neither: the statuses reach the platform through the code host. Use them when you also want `pipelines_link`, `pipelines_runs` and `pipelines_logs` to read the CI itself.

## Check it works

1. Open a pull request and let the CI post `pending`, then `success`.
2. Call `pipelines_checks` with the pull request: each context appears with its state.
3. Call `pull_requests_merge` with `dry_run` on: it reports the checks it is waiting for, or that it can merge.

Only GitHub's status rollup is described here. For another code host, check how its commit statuses reach `pipelines_checks` before relying on this.
