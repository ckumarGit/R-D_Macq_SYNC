# Testing a new image in evn

Quick read: test a new image in a pod from the jumpbox before you bump its tag in helm-apps. Pick the section that matches the image.

## Shell test pod (any image)

- Start a pod on the new tag, open a shell in it, and run the image's own checks.
  Evidence: user script `create-test-pod.sh`, used for `marquez-web:0.0.2` (2026-10-21 05:29Z) and for `automation-image:0.0.107` (user, 2026-10-22: "tested using the testpod and logging in").
  Applies to: evn, namespace `auth`, any image with `sh`
  Verified: 2026-10-22

```bash
# bash create-test-pod.sh [pod-name] [image]
pod_name="${1:-testpod}"; image="$2"; namespace=auth
kubectl apply -f - <<EOF
apiVersion: v1
kind: Pod
metadata:
  name: ${pod_name}
  namespace: ${namespace}
spec:
  restartPolicy: Never
  containers:
  - name: ${pod_name}
    image: "${image}"
    command: ['sh', '-c', 'trap "exit 0" TERM INT; while :; do sleep 3600 & wait \$!; done']
EOF
kubectl -n "$namespace" wait --for=condition=Ready "pod/$pod_name" --timeout=5m
kubectl -n "$namespace" exec -it "$pod_name" -- sh -c 'command -v bash >/dev/null && exec bash || exec sh'
# when done: kubectl -n auth delete pod <pod-name>
```

## Web app pod joined to the live Service (browser test, no laptop setup)

- To open a new web image in the browser, start a pod with the live Service's selector label and a port with the Service's `targetPort` name. The Service then sends part of the live URL's traffic to the new pod. Other users hit it too, so delete the pod as soon as you are done.
  Evidence: marquez-web 0.0.3, 2026-10-22 00:09-00:12Z: `kubectl -n auth get endpoints marquez-web-service` showed 2 addresses; 17 of 32 `curl -sI` requests to the live URL returned the new `last-modified`; the user loaded the UI in the browser and checked `last-modified` in devtools.
  Applies to: evn, `marquez-web` (Service `marquez-web-service`, selector `app: marquez-web`, `targetPort: http`)
  Verified: 2026-10-22

```bash
NEW=842602630922.dkr.ecr.ap-southeast-2.amazonaws.com/quasar.dataeks.evn.ecr/marquez-web:<tag>
cat <<EOF | kubectl apply -f -
apiVersion: v1
kind: Pod
metadata:
  name: marquez-web-test
  namespace: auth
  labels:
    app: marquez-web
spec:
  restartPolicy: Never
  containers:
    - name: marquez-web
      image: $NEW
      ports:
        - name: http
          containerPort: 3000
      readinessProbe:
        httpGet: {path: /healthcheck, port: http}
        initialDelaySeconds: 15
        periodSeconds: 10
      env:
        - {name: MARQUEZ_HOST, value: marquez-api-service}
        - {name: MARQUEZ_PORT, value: "5000"}
        - {name: WEB_PORT, value: "3000"}
EOF
kubectl -n auth wait --for=condition=Ready pod/marquez-web-test --timeout=180s
kubectl -n auth get endpoints marquez-web-service   # expect 2 addresses
for i in 1 2 3 4 5 6 7 8; do curl -sI https://marquez.evn.dataeks.syd.quasar.non.s1.macquarie.com/ | grep -i last-modified; done
kubectl -n auth delete pod marquez-web-test         # undo
```

- Tell the old and new pod apart by the `last-modified` header of `/`: it is the build time of the image's `index.html`. In the browser: devtools > Network > hard refresh (Ctrl+Shift+R) > first request `/`. Refresh again until you land on the new pod.
  Evidence: 2026-10-22: old pod (`0.0.2`) `Fri, 26 Jun 2026 07:42:20 GMT`, new pod (`0.0.3`) `Wed, 21 Oct 2026 06:04:53 GMT`; user checked it in devtools.
  Applies to: evn, `marquez-web`
  Verified: 2026-10-22
- `kubectl run --port=3000` creates a port with no name, so a Service with `targetPort: http` does not route to that pod. Write the pod YAML with a named port instead (from config; routing to the unnamed port was not tried).
  Evidence: `marquez/templates/service-web.yaml:16` (`targetPort: http`); `kubectl run` pod from 2026-10-21 23:58Z was replaced before it was joined.
  Applies to: evn, any Service with a named `targetPort`
  Verified: 2026-10-22

## Checks inside an Alpine test pod

- `apk info -v <pkg>` hung in a `kubectl run` test pod. `apk --no-network info` returned at once with `WARNING: opening from cache ... APKINDEX.tar.gz: No such file or directory`. The pod had no proxy env set by the command (from config); that this is the cause is not proven. Read installed packages offline instead.
  Evidence: marquez-web 0.0.3 test pod, 2026-10-21 23:58Z (hang after `/etc/alpine-release`) and 2026-10-22 00:00Z (`--no-network` output).
  Applies to: evn, Alpine images (apk)
  Verified: 2026-10-22

```bash
P="kubectl -n auth exec <pod> --"
$P sh -c 'timeout 10 apk --no-network info -v <pkg>'
$P sh -c 'grep -A1 "^P:<pkg>$" /lib/apk/db/installed'   # next line V: is the version; no output = not installed
```

## marquez (evn) addresses

- Web UI: `https://marquez.evn.dataeks.syd.quasar.non.s1.macquarie.com`. API: `https://marquez-api.evn.dataeks.syd.quasar.non.s1.macquarie.com`; it has no route at `/` (`{"code":404,"message":"No route matched: /"}`), use `/api/v1/namespaces`. Both are internal load balancers.
  Evidence: host pattern `marquez/templates/ingress-web.yaml:27` and `ingress-api.yaml:28`; `curl` from the agent container 2026-10-21 23:51Z: web `200` (`<title>Marquez</title>`), API `/` `404`, API `/api/v1/namespaces` `200`.
  Applies to: evn (chart deploys only on branch `evn`, `templates/marquez.yaml:1`)
  Verified: 2026-10-21
