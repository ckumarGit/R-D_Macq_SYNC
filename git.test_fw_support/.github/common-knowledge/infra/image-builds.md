# Image builds (cgmde.everest-dockerfiles CI)

How CI builds images and where existing images get packages. Pipeline: helm-apps `argo-events/templates/sensor/sensor-bitbucket.yml`, step `build-image`.

## Build engine

- CI builds with Kaniko, not Docker. `RUN` steps run in Kaniko's own filesystem. An in-place Alpine release upgrade (repositories 3.21 → 3.23, `apk upgrade --available`) fails on `alpine-baselayout` with `failed to commit var/run: Is a directory`, and the Argo step then hangs. Change the base image instead.
  Evidence: marquez-web build `bitbucket-workflow-20261021t022011zvt2zj`, 2026-10-21.
  Applies to: evn CI
  Verified: 2026-10-21
- CI passes `--build-arg http_proxy` and `https_proxy` (cluster proxy) to every build, so `RUN` steps reach public hosts through the proxy.
  Evidence: `sensor-bitbucket.yml` kaniko command, helm-apps `origin/non` `1555f535`.
  Applies to: evn CI
  Verified: 2026-10-21
- CI retries a failed build only when the log matches `TOOMANYREQUESTS|unexpected EOF|exit status (2|4|9|18)|ECONNRESET|ReadTimeoutError|No matching distribution`. Anything else, for example npm `E504 Gateway Time-out`, fails after one attempt.
  Evidence: `sensor-bitbucket.yml` retry loop; marquez-web build `bitbucket-workflow-20261021t043947zbrxsl` failed once on E504, 2026-10-21.
  Applies to: evn CI
  Verified: 2026-10-21

## Package sources used by existing images

- Base images: `public.ecr.aws` or Artifactory docker ports (`:9956`, `:9996`, `:9886`). Kaniko has Artifactory logins for `:9948`, `:9956`, `:9996`, `:9999`.
- pip: Artifactory `.../artifactory/api/pypi/public-pypi/simple` (`config-manager`, `ma`, `manual-adjustments`).
- Maven: Artifactory `libs-release` and `maven-central-cache`.
- npm: no image sets a registry, so npm uses public `registry.npmjs.org` through the proxy (`ma`, `manual-adjustments`, `superset`, `marquez-web`). `superset/Dockerfile` adds `fetch-retries 5`, `fetch-retry-mintimeout 20000`, `fetch-retry-maxtimeout 120000`.
- CI build steps reach `dl-cdn.alpinelinux.org` and `registry.npmjs.org`. CI passes the proxy as build args (from config; traffic through the proxy not observed).
  Evidence: marquez-web build log 2026-10-21 (20 apk installs from the `node:22-alpine3.23` default repositories, npm registry fetches); ECR pushes after full public `npm install` of manual-adjustments 0.0.27 (2026-10-19), superset 0.0.16 (2026-10-16), ma 0.0.5 (2026-10-02), from the jumpbox.
  Applies to: evn CI
  Verified: 2026-10-21
- No written rule allowing or banning public downloads was found. The only hint is a pipeline comment that public Kaniko images "were frowned upon".
  Evidence: `git grep` of everest-dockerfiles `origin/master` `a851bf51` and `sensor-bitbucket.yml`, 2026-10-21.
  Applies to: everest-dockerfiles
  Verified: 2026-10-21

## Artifactory npm

- Virtual repo `public-npm` (`https://artifactory.devtools.syd.c1.macquarie.com/artifactory/api/npm/public-npm/`) serves public npm packages through the socket registry firewall (`npm-dist-bfs-socket`, `npm-remote-bfs-socket`). No image uses it yet. Reachable from the agent container; reach from CI pods is not verified.
  Evidence: `api/repositories/public-npm` and the `@mui/icons-material-5.14.3.tgz` download from the agent container, 2026-10-21; sha512 matched the marquez-web 0.51.1 `package-lock.json` integrity.
  Applies to: Artifactory
  Verified: 2026-10-21
