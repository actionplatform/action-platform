# Deploy a hosted compose

`deploy/dokploy/deploy.py` updates a Dokploy compose service to the images and the compose file of an api release, then deploys it and waits for the result.

It reads the service from the Dokploy API, pins `AP_IMAGE_API`, `AP_IMAGE_WORKER` and `AP_IMAGE_WEB` in its environment to the given versions, and takes the compose file from the `docker-compose.dokploy.yml` asset of the `api/vX.Y.Z` release. A service built from git or GitHub is pointed at the release tag instead. Without `--apply` it only prints the plan: image changes, the compose diff, services added or removed.

```sh
DOKPLOY_API_KEY=... python3 deploy/dokploy/deploy.py \
  --host "$DOKPLOY_HOST" --compose-id "$COMPOSE_ID" \
  --api 0.128.1 --web 0.102.0 --apply
```

| Flag | Meaning |
|---|---|
| `--host` | Dokploy panel host, without scheme |
| `--compose-id` | Compose service to update |
| `--api`, `--web` | Versions to pin; default to the ones pinned now |
| `--key-env` | Variable holding the API key, default `DOKPLOY_API_KEY` |
| `--env-file` | File read for the key when the variable is unset, default `~/.env` |
| `--stop-first` | Stop the services before the update; required when the compose renames or drops services |
| `--apply` | Update and deploy; without it only the plan is shown |

The script refuses to apply when a domain routes to a service the new compose does not define, and when services would be dropped without `--stop-first`.

## Several targets

`deploy/deploy-compose.sh` runs the script for each target in parallel and prints the last line of each log:

```sh
deploy/deploy-compose.sh 0.128.1 0.102.0 \
  "$HOST_A,$COMPOSE_A" \
  "$HOST_B,$COMPOSE_B,DOKPLOY_API_KEY_B"
```

A target is `HOST,COMPOSE_ID[,KEY_ENV]`. The exit status is non-zero when any target fails. `DOKPLOY_ENV_FILE` overrides the file the keys are read from.
