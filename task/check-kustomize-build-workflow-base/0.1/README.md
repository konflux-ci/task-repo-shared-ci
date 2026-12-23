# check-kustomize-build-workflow-base task

Dummy task whose purpose is to:

1. Make it easier to test the behavior of the scripts and workflows in this repo
2. Provide an example of the repo layout that the workflows expect to operate on

## Workspaces
|name|description|optional|
|---|---|---|
|source|Workspace with the source code (at subpath /source)|false|

## Additional info

Testing task based on example hello task. It's purpose is to verify that the github
workflow "check-kustomize-build" and the associated scripts "verify-manifests.sh" and
"build-manifests.sh" work as expected.

It works together with task "check-kustomize-build-workflow-modified", which modifies this
task using kustomize. If the modified version task manifest (the yaml file) is not part of the PR,
the github workflow check fails.
