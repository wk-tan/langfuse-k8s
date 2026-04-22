"""Infrastructure provisioning for LLM Orchestrator Cloud Run services.

Provisions foundational infrastructure only:
- Service Accounts with IAM roles
- Artifact Registry repositories

Application deployment (Docker build and Cloud Run revisions) is handled
separately by GitHub Actions workflows using gcloud CLI + Kustomize.
"""

import pulumi
import pulumi_gcp as gcp
from helpers.naming import make_resource_name


def main() -> None:
    gcp_config = pulumi.Config("gcp")
    input_config = pulumi.Config("input")
    label_config = pulumi.Config("label")

    gcp_project = gcp_config.require("project")
    projects = input_config.require_object("projects")

    labels = {
        "component": label_config.require("component"),
        "epic": label_config.require("epic"),
        "version": input_config.require("version").replace(".", "-"),
    }

    for project in projects:
        # SERVICE ACCOUNT + IAM
        service_account_config = project["service_account"]
        service_account = gcp.serviceaccount.Account(
            resource_name=make_resource_name(
                "serviceaccount", service_account_config["account_id"]
            ),
            **service_account_config,
            project=gcp_project,
        )

        iam_config = project["service_account_iam"]
        for role in iam_config["roles"]:
            _ = gcp.projects.IAMMember(
                resource_name=make_resource_name("iam", iam_config["account_id"], role),
                member=service_account.member,
                project=gcp_project,
                role=role,
            )

        # ARTIFACT REGISTRY
        if "artifact_registry" in project:
            artifact_registry = project["artifact_registry"].copy()
            registry_locations = artifact_registry.pop("locations")

            for location in registry_locations:
                _ = gcp.artifactregistry.Repository(
                    resource_name=make_resource_name(
                        "registry", artifact_registry["repository_id"], location
                    ),
                    **artifact_registry,
                    labels=labels,
                    location=location,
                )


if __name__ == "__main__":
    main()
