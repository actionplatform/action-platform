<p align="center">
  <img src="https://raw.githubusercontent.com/actionplatform/action-platform/master/docs/assets/icon.svg" alt="Action Platform" width="120">
</p>

<p align="center">
  <strong>One command to release and deploy an app.</strong>
</p>

<p align="center">
  <a href="https://pypi.org/project/action-platform/"><img alt="CLI" src="https://img.shields.io/pypi/v/action-platform?style=flat-square&logo=pypi&logoColor=white&label=cli&color=2ea44f"></a>
  <a href="https://hub.docker.com/r/actionplatformio/action-platform-web"><img alt="Web image" src="https://img.shields.io/docker/v/actionplatformio/action-platform-web?sort=semver&style=flat-square&logo=docker&logoColor=white&label=web&color=2496ed"></a>
  <a href="https://hub.docker.com/r/actionplatformio/action-platform-api"><img alt="API image" src="https://img.shields.io/docker/v/actionplatformio/action-platform-api?sort=semver&style=flat-square&logo=docker&logoColor=white&label=api&color=2496ed"></a>
</p>

---

Every new service costs the same week: lint config, CI, versioning, deploy pipeline, IAM. **Action Platform** is a tool that does it for you: it generates the project, then versions, releases and deploys it, in your git host and your cloud account. Run it from the CLI, or from a web app or an MCP server you host yourself.

## Self-host

```bash
curl -fsSL https://raw.githubusercontent.com/actionplatform/action-platform/master/deploy/install.sh | sudo sh
```

Add a domain and an email for TLS: `... | sudo sh -s -- platform.example.com you@example.com`. It installs Docker if needed, generates the secrets, starts Postgres, API and web, and prints the URL and the setup token. On Dokploy, see [Self-hosting](docs/start_self_hosting.md).

## CLI

```bash
pipx install action-platform

action-platform init web python fastapi --name "orders" --cloud aws/lambda
```

Thirty seconds later: a FastAPI service with tests, lint, CI, a SAM template, a least-privilege IAM policy and a GitHub repo already pushed. On Windows, run it as `py -m action_platform`.

## Documentation

Read it at [actionplatform.io/docs](https://actionplatform.io/docs/) or in [`docs/`](docs/README.md). Start with the [CLI](docs/use_cli.md), the [web app](docs/use_web.md), the [MCP server](docs/use_mcp.md) and [`platform.toml`](docs/concept_manifest.md).

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md) first: git-flow branches, Conventional Commits, one pull request per change.

## License

Apache 2.0.
