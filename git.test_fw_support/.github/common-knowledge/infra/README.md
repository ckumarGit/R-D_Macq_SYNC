# Infra

Verified facts about clusters, cloud accounts and roles, the jumpbox, log shipping and platform services, for Claude and GPT. Every entry has `Evidence:`, `Applies to:` and `Verified:`. Re-check an entry before relying on it for a new decision.

- [access.md](access.md) - who or what can reach what, and what is denied, one section per role
- [aws-cli.md](aws-cli.md) - workstation AWS CLI fixes, e.g. S3 copy TLS failure behind the corporate proxy
- [image-builds.md](image-builds.md) - Kaniko CI build limits, retry patterns, and where existing images get base images, pip, Maven and npm packages
- [redshift-select-access.md](redshift-select-access.md) - run SELECT queries on evn, evt and evp through `local-superset.py` (password, guard against DDL, what ckuma2 can read)
- [logging.md](logging.md) - where pod and cluster logs go and how long they stay visible
- [ops-api.md](ops-api.md) - ops-api pod-image webhook behaviour and the report that counts its decisions
- [image-testing.md](image-testing.md) - test a new image in an evn pod before the helm-apps tag bump: shell test pod, browser test through the live Service, offline apk checks, marquez URLs
