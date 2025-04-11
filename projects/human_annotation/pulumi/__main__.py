import os
from pathlib import Path

import pulumi
import pulumi_docker as docker
import pulumi_gcp as gcp
from enumerator.core import GCPRegionAbbreviation, GCPRegionGarloc

parent_dir = os.fsdecode(Path(__file__).resolve().parents[1])
GCP_PROJECT_NUMBER = os.environ.get("GCP_PROJECT_NUMBER")


def main() -> None:
    gcp_config = pulumi.Config("gcp")
    input_config = pulumi.Config("input")
    label_config = pulumi.Config("label")

    resource = input_config.require_object("resource")
    VERSION = input_config.require("version")

    noauth = gcp.organizations.get_iam_policy(
        bindings=[
            {
                "role": "roles/run.invoker",
                "members": ["allUsers"],
            }
        ]
    )

    service_account = resource["service_account"]
    service_account_alias = service_account["account_id"].replace("-", "_")
    created_service_account = gcp.serviceaccount.Account(
        resource_name=f"account_{service_account_alias}",
        account_id=service_account["account_id"],
        display_name=service_account["display_name"],
        description=service_account["description"],
        project=gcp_config.require("project"),
    )
    for role in service_account["roles"]:
        role_alias = role.split("/")[-1].replace(".", "_")
        _ = gcp.projects.IAMMember(
            resource_name=f"iammember_{service_account_alias}_{role_alias}",
            member=created_service_account.member,
            project=gcp_config.require("project"),
            role=role,
        )

    # PROVISION ARTIFACT REGISTRY
    artifact_registry = resource["artifact_registry"]
    artifact_registry_mapping = {
        location: {} for location in artifact_registry["locations"]
    }
    for location in artifact_registry["locations"]:
        artifact_registry_alias = artifact_registry["repository_id"].replace("-", "_")
        created_repository = gcp.artifactregistry.Repository(
            resource_name=f"artifactregistry_{artifact_registry_alias}_{location}",
            cleanup_policy_dry_run=artifact_registry["cleanup_policy_dry_run"],
            cleanup_policies=artifact_registry["cleanup_policies"],
            description=artifact_registry["description"],
            format=artifact_registry["format"],
            labels={"component": label_config.require("component")},
            location=location,
            repository_id=artifact_registry["repository_id"],
        )
        artifact_registry_mapping[location] = created_repository

    # BUILD DOCKER CONTAINER
    docker_image = resource["docker_image"]
    docker_image_mapping = {location: {} for location in docker_image["locations"]}
    for location in docker_image["locations"]:
        created_image = docker.Image(
            resource_name=f"image_{docker_image['name']}_{location}",
            build=docker.DockerBuildArgs(
                context=f"{parent_dir}",
                dockerfile=f"{parent_dir}/{docker_image['source_path']}",
                platform="linux/amd64",
                args={
                    "REGION_SUFFIX": "_"
                    + GCPRegionAbbreviation.get_abbr(location).value
                },
            ),
            image_name=pulumi.Output.all(
                id=artifact_registry_mapping[location].repository_id,
                garloc=GCPRegionGarloc.get_garloc(location).value,
                project=gcp_config.require("project"),
                name=docker_image["name"],
            ).apply(
                lambda args: f"{args['garloc']}/{args['project']}/{args['id']}/{args['name']}:{VERSION}"
            ),
        )
        docker_image_mapping[location] = created_image

    # PROVISION CLOUD FUNCTIONS
    cloud_run_service = resource["cloud_run_service"]

    for location in cloud_run_service["locations"]:
        created_service = gcp.cloudrunv2.Service(
            resource_name=f"service_{cloud_run_service['name']}_{location}",
            name=f"{cloud_run_service['name']}",
            location=location,
            # deletion_protection=False,
            ingress="INGRESS_TRAFFIC_ALL",
            template={
                "containers": [
                    {
                        "image": docker_image_mapping[location].image_name,
                        "resources": {
                            "limits": {
                                "cpu": "1",
                                "memory": "2Gi",
                            },
                        },
                        "envs": [
                            {
                                "name": "ENVIRONMENT",
                                "value": input_config.require("environment"),
                            },
                            {
                                "name": "VERSION",
                                "value": VERSION,
                            },
                            {
                                "name": "GCP_PROJECT_ID",
                                "value": gcp_config.require("project"),
                            },
                            {
                                "name": "GCP_REGION",
                                "value": location,
                            },
                            {
                                "name": "GCP_REGION_SUFFIX",
                                "value": GCPRegionAbbreviation.get_suffix(location),
                            },
                            {"name": "EPIC", "value": "llm"},
                            {"name": "COMPONENT", "value": "llm_orchestrator"},
                            {
                                "name": "GOOGLE_CLIENT_ID",
                                "value_source": {
                                    "secret_key_ref": {
                                        "secret": "HUMAN_ANNOTATE_CLIENT_ID",
                                        "version": "latest",
                                    },
                                },
                            },
                            {
                                "name": "GOOGLE_CLIENT_SECRET",
                                "value_source": {
                                    "secret_key_ref": {
                                        "secret": "HUMAN_ANNOTATE_CLIENT_SECRET",
                                        "version": "latest",
                                    },
                                },
                            },
                        ],
                    }
                ],
                "scaling": {"max_instance_count": 10, "min_instance_count": 1},
                "session_affinity": True,
                "service_account": created_service_account.email,
                "timeout": "300s",
                "max_instance_request_concurrency": 80,
            },
        )

        _ = gcp.cloudrun.IamPolicy(
            "noauth",
            location=created_service.location,
            project=created_service.project,
            service=created_service.name,
            policy_data=noauth.policy_data,
        )


main()
