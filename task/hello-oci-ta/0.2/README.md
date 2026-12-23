# hello-oci-ta task

Dummy task whose purpose is to:

1. Make it easier to test the behavior of the scripts and workflows in this repo
2. Provide an example of the repo layout that the workflows expect to operate on
3. This 0.2 version also provides an example of a task migration by adding a required 'pipelinerun-name' param.

## Parameters
|name|description|default value|required|
|---|---|---|---|
|SOURCE_ARTIFACT|The Trusted Artifact URI pointing to the artifact with the application source code.||true|
|ociArtifactExpiresAfter|Expiration date for the trusted artifacts created in the OCI repository. An empty string means the artifacts do not expire.|""|false|
|ociStorage|The OCI repository where the Trusted Artifacts are stored.||true|
|pipelinerun-name|The name of the PipelineRun||true|

## Results
|name|description|
|---|---|
|SOURCE_ARTIFACT|The Trusted Artifact URI pointing to the artifact with the application source code.|

## Workspaces
|name|description|optional|
|---|---|---|
|auth|Workspace with some kind of authentication credentials. Optional.|true|

## Additional info

The purpose of the 0.2 version of this task is to test [`.github/workflows/check-task-migration.yaml`](.github/workflows/check-task-migration.yaml)
workflow and the associated [`hack/validate-migration.sh`](hack/validate-migration.sh) script.

To test:
1. uncomment the code in [`task/hello/0.2/migrations/0.2.sh`](task/hello/0.2/migrations/0.2.sh).
This should cause the failure [`hack/validate-migration.sh`](hack/validate-migration.sh), in the ShellCheck phase.

2. Remove the [`task/hello/0.2/MIGRATION.md`](task/hello/0.2/MIGRATION.md) file. This should cause a following failure in the "Check MIGRATION.md" stage of the [`.github/workflows/check-task-migration.yaml`](.github/workflows/check-task-migration.yaml) workflow:
```
Missing file task/hello/0.2/MIGRATION.md
```
