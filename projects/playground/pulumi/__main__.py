import os
from pathlib import Path
from typing import Any

import pulumi
import pulumi_docker as docker
import pulumi_gcp as gcp
from enumerator.core import GCPRegionAbbreviation, GCPRegionGarloc

PARENT_DIR = os.fsdecode(Path(__file__).resolve().parents[3])
GOOGLE_CLIENT_SECRET = os.environ["GOOGLE_CLIENT_SECRET"]
GOOGLE_CLIENT_ID = os.environ["GOOGLE_CLIENT_ID"]


def main() -> None:
    gcp_config = pulumi.Config("gcp")
    input_config = pulumi.Config("input")
    label_config = pulumi.Config("label")

    resource = input_config.require_object("resource")

    # PROVISION SERVICE ACCOUNT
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
    artifact_registry_mapping: dict[str, Any | gcp.artifactregistry.Repository] = {
        location: None for location in artifact_registry["locations"]
    }
    for location in artifact_registry["locations"]:
        artifact_registry_alias = artifact_registry["repository_id"].replace("-", "_")
        created_repository = gcp.artifactregistry.Repository(
            resource_name=f"artifactregistry_{artifact_registry_alias}_{location}",
            cleanup_policy_dry_run=artifact_registry["cleanup_policy_dry_run"],
            cleanup_policies=artifact_registry["cleanup_policies"],
            description=artifact_registry["description"],
            format=artifact_registry["format"],
            labels={
                "component": label_config.require("component"),
                "epic": label_config.require("epic"),
                "version": input_config.require("version").replace(".", "-"),
            },
            location=location,
            repository_id=artifact_registry["repository_id"],
        )
        artifact_registry_mapping.update({location: created_repository})

    # # BUILD DOCKER CONTAINER
    docker_image = resource["docker_image"]
    docker_image_mapping: dict[str, Any | docker.Image] = {
        location: None for location in docker_image["locations"]
    }
    for location in docker_image["locations"]:
        created_image = docker.Image(
            resource_name=f"image_{docker_image['name']}_{location}",
            build=docker.DockerBuildArgs(
                context=f"{PARENT_DIR}",
                dockerfile=f"{PARENT_DIR}/projects/playground/Dockerfile",
                platform="linux/amd64",
            ),
            image_name=pulumi.Output.all(
                id=artifact_registry_mapping[location].repository_id,
                garloc=GCPRegionGarloc.get_garloc(location).value,
                project=gcp_config.require("project"),
                name=docker_image["name"],
            ).apply(
                lambda args: f"{args['garloc']}/{args['project']}/{args['id']}/{args['name']}:{input_config.require('version')}"
            ),
        )
        docker_image_mapping.update({location: created_image})

    # # PROVISION CLOUD RUN SERVICE
    cloud_run_service = resource["cloud_run_service"]
    for location in cloud_run_service["locations"]:
        created_cloudrun = gcp.cloudrunv2.Service(
            resource_name=f"cloudrunv2_{cloud_run_service['name']}_{location}",
            name=cloud_run_service["name"],
            location=location,
            deletion_protection=False,
            ingress=cloud_run_service["ingress"],
            description=cloud_run_service["description"],
            labels={
                "component": label_config.require("component"),
                "epic": label_config.require("epic"),
                "version": input_config.require("version").replace(".", "-"),
            },
            scaling={
                "min_instance_count": 1,
            },
            template={
                "containers": [
                    {
                        "image": docker_image_mapping[location].image_name,
                        "envs": [
                            {
                                "name": "ENVIRONMENT",
                                "value": input_config.require("environment"),
                            },
                            {
                                "name": "VERSION",
                                "value": input_config.require("version"),
                            },
                            {
                                "name": "GCP_PROJECT_ID",
                                "value": gcp_config.require("project"),
                            },
                            {"name": "GCP_REGION", "value": location},
                            {
                                "name": "GCP_REGION_ABBREV",
                                "value": GCPRegionAbbreviation.get_abbr(location).value,
                            },
                            {
                                "name": "GCP_REGION_SUFFIX",
                                "value": GCPRegionAbbreviation.get_suffix(location),
                            },
                            {"name": "EPIC", "value": label_config.require("epic")},
                            {
                                "name": "COMPONENT",
                                "value": label_config.require("component"),
                            },
                            {
                                "name": "GOOGLE_CLIENT_ID",
                                "value": GOOGLE_CLIENT_ID,
                            },
                            {
                                "name": "GOOGLE_CLIENT_SECRET",
                                "value": GOOGLE_CLIENT_SECRET,
                            },
                            *cloud_run_service["template"]["containers"]["envs"],
                            *cloud_run_service["template"]["containers"]["secret"],
                        ],
                        "name": cloud_run_service["template"]["containers"]["name"],
                        "ports": cloud_run_service["template"]["containers"]["ports"],
                        "startup_probe": cloud_run_service["template"]["containers"][
                            "startup_probe"
                        ],
                        "liveness_probe": cloud_run_service["template"]["containers"][
                            "liveness_probe"
                        ],
                        "resources": cloud_run_service["template"]["containers"][
                            "resources"
                        ],
                    }
                ],
                "scaling": cloud_run_service["template"]["scaling"],
                "labels": {
                    "component": label_config.require("component"),
                    "epic": label_config.require("epic"),
                    "version": input_config.require("version").replace(".", "-"),
                },
                "service_account": created_service_account.email,
                "timeout": cloud_run_service["template"]["timeout"],
            },
        )

        noauth = gcp.organizations.get_iam_policy(
            bindings=[
                {
                    "role": "roles/run.invoker",
                    "members": ["allUsers"],
                }
            ]
        )

        _ = gcp.cloudrun.IamPolicy(
            resource_name=f"iampolicy_noauth_{cloud_run_service['name']}_{location}",
            location=created_cloudrun.location,
            project=created_cloudrun.project,
            service=created_cloudrun.name,
            policy_data=noauth.policy_data,
        )


main()
