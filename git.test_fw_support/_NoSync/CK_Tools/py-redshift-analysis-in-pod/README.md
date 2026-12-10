# py-redshift-analysis-in-pod

Run a read-only Redshift script **inside a pod**, with the same login the workflow uses.
Use it when you want the workflow's Redshift user (`redshift`) but do not want to run a whole workflow.

## What is here

| File | What it is |
|---|---|
| `rendered_everest-cls-mapping-tmp-view-report-wftmpl.yaml` | Example of the **workflow** (WF). It shows how the job runs: which image, which user (`redshift`), which secret holds the password (`redshift-user`). |
| `rendered_cls_mapping_tmp_view_report.yaml` | Example of the **ConfigMap** (CM). It holds the full report script that the WF runs. |
| `redshift_validated_late_binding_views.py` | A small script cut out of the CM script. It lists `_tmp` views per `_validated` schema, late-binding or not. Read-only. |
| `sanb-dev-pod.yaml` | A pod to run the script in. Same image as the WF, so the Python packages are already there. |
| `redshift_env_setup_commands.txt` | The commands that fetch the Redshift login from the cluster and print it as `export` lines. |
| `late-binding-list.log`, `notlate-binding-list.log` | Sample output of the script. |

## How to run it (evn)

1. **Create the pod** (on the EC2 host with kubectl):
   `kubectl apply -f sanb-dev-pod.yaml`
   Wait until `kubectl -n auth get pod sanb-dev` shows `Running`.
2. **Get the script into the pod.**
   `kubectl -n auth cp redshift_validated_late_binding_views.py sanb-dev:/tmp/`
   If `cp` fails, open the pod (step 3) and paste the file with `vim`; the pod installs it at start. I did not test `cp` here.
3. **Open the pod:**
   `kubectl -n auth exec -it sanb-dev -- bash`
4. **Set the login.** In `redshift_env_setup_commands.txt`, run *Section 1* on the EC2 host. It prints six `export ...` lines. Paste those lines into the pod shell.
5. **Run it in the pod:**
   `python3 /tmp/redshift_validated_late_binding_views.py`
6. **Clean up** (back on the EC2 host):
   `kubectl -n auth delete pod sanb-dev`

## Careful with the backslash `\`

The commands in `redshift_env_setup_commands.txt` print the password with extra backslashes in front of special characters, for example `ab!c` becomes `ab\!c`.

- That is fine when you **paste the `export` line into a shell**. The shell removes the backslashes and the variable holds the real password.
- It is **wrong if you copy the value into a file**: a `.ini`, `.env`, a config or a script. Nothing removes the backslashes there, so the login fails with `password authentication failed`.

To get the real password for a file, use this instead (it prints it as it is):
`kubectl -n auth get secret redshift-user -o jsonpath='{.data.password}' | base64 -d`
Paste it with no quotes, no backslashes, and no space or newline at the end.

## Good to know

- The printed `export` lines show the password in plain text, in the terminal and its history on both machines. Do not paste them into chat or tickets.
- The script only runs `SELECT` and `SHOW`. It cannot change anything in Redshift.
- This is for **evn**. The EC2 host and the pod are on the cluster, so follow the team rule for creating anything there, and delete the pod when you are done.
- If the script says `no pq wrapper` or `standard_conforming_strings`, the `sqlalchemy-redshift` package is missing. The pod image already has it; a plain laptop Python may not.
