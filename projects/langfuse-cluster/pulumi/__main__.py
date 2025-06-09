import os
from string import Template

import pulumi
import pulumi_gcp as gcp
import pulumi_kubernetes as k8s

GCP_PROJECT_NUMBER = os.environ.get("GCP_PROJECT_NUMBER")
AUTH_GOOGLE_CLIENT_ID = os.environ.get("AUTH_GOOGLE_CLIENT_ID")
AUTH_GOOGLE_CLIENT_SECRET = os.environ.get("AUTH_GOOGLE_CLIENT_SECRET")
LANGFUSE_SALT = os.environ.get("LANGFUSE_SALT")
LANGFUSE_NEXT_AUTH = os.environ.get("LANGFUSE_NEXT_AUTH")
LANGFUSE_REDIS_PASSWORD = os.environ.get("LANGFUSE_REDIS_PASSWORD")
LANGFUSE_CLICKHOUSE_PASSWORD = os.environ.get("LANGFUSE_CLICKHOUSE_PASSWORD")
LANGFUSE_PGQL_PASSWORD = os.environ.get("LANGFUSE_PGQL_PASSWORD")
LANGFUSE_ENCRYPTION_KEY = os.environ.get("LANGFUSE_ENCRYPTION_KEY")


def main() -> None:
    gcp_config = pulumi.Config("gcp")
    input_config = pulumi.Config("input")
    label_config = pulumi.Config("label")

    resource = input_config.require_object("resource")

    # To access the network, subnetwork and sql instance method outputs
    langfuse_network = gcp.compute.get_network(
        name=resource["network"]["name"],
        project=gcp_config.require("project"),
    )

    langfuse_subnetwork = gcp.compute.get_subnetwork(
        name=resource["subnetwork"]["name"],
        project=gcp_config.require("project"),
        region=resource["subnetwork"]["region"],
    )

    langfuse_postgresql = gcp.sql.get_database_instance(
        name=resource["sql_instance"]["name"],
        project=gcp_config.require("project"),
    )

    # PROVISION Kubernetes Cluster
    gke_cluster = resource["gke_cluster"]
    for location in gke_cluster["locations"]:
        cluster_alias = gke_cluster["name"].replace("-", "_")
        cluster = gcp.container.Cluster(
            resource_name=f"cluster_{cluster_alias}_{location}",
            name=gke_cluster["name"],
            deletion_protection=gke_cluster["deletion_protection"],
            location=location,
            initial_node_count=gke_cluster["initial_node_count"],
            node_config=gcp.container.ClusterNodeConfigArgs(
                machine_type=gke_cluster["machine_type"],
            ),
            resource_labels={
                "component": label_config.require("component"),
                "epic": label_config.require("epic"),
                "owner": label_config.require("owner"),
            },
            node_locations=gke_cluster["node_locations"],
            ip_allocation_policy=gcp.container.ClusterIpAllocationPolicyArgs(),
            network=langfuse_network.self_link,
            subnetwork=langfuse_subnetwork.self_link,
            secret_manager_config=gcp.container.ClusterSecretManagerConfigArgs(
                enabled=gke_cluster["secret_manager_config"]["enabled"],
            ),
            workload_identity_config=gcp.container.ClusterWorkloadIdentityConfigArgs(
                workload_pool=gke_cluster["workload_identity_config"]["workload_pool"],
            ),
            project=gcp_config.require("project"),
        )

        # BUILD KUBECONFIG
        kubeconfig = pulumi.Output.all(
            name=cluster.name,
            endpoint=cluster.endpoint,
            master_auth=cluster.master_auth,
        ).apply(
            lambda args: Template(open(gke_cluster["config_path"]).read()).substitute(
                name=f"{gcp_config.require('project')}_{location}_{args['name']}",
                endpoint=args["endpoint"],
                master_auth=args["master_auth"]["cluster_ca_certificate"],
            )
        )

        # CREATE KUBERNETES PROVIDER USING THE GENERATED KUBECONFIG
        k8s_provider = k8s.Provider(
            resource_name=f"k8s_provider_{location}",
            kubeconfig=kubeconfig,
            enable_server_side_apply=True,
        )

        # CREATE CLUSTER NAMESPACE
        namespace = k8s.core.v1.Namespace(
            resource_name=f"namespace_{cluster_alias}_{location}",
            metadata=k8s.meta.v1.ObjectMetaArgs(
                name=f"{gke_cluster['namespace']['name']}-{location}"
            ),
            opts=pulumi.ResourceOptions(provider=k8s_provider, depends_on=[cluster]),
        )

        # CREATE IAM POLICY BINDING TO SECRET
        secret_binding = gke_cluster["namespace"]["secret_binding"]
        project_number = pulumi.Output.from_input(GCP_PROJECT_NUMBER)

        _ = gcp.secretmanager.SecretIamBinding(
            resource_name=f"secretiambinding_langfuse_gcs_{location}",
            secret_id=secret_binding["name"],
            role=secret_binding["role"],
            members=pulumi.Output.all(
                project_number=project_number,
                project_id=gcp_config.require("project"),
                namespace_name=namespace.metadata.name,
                ksa_name=secret_binding["ksa_name"],
            ).apply(
                lambda args: [
                    f"principal://iam.googleapis.com/projects/{args['project_number']}"
                    f"/locations/global/workloadIdentityPools/{args['project_id']}.svc.id.goog"
                    f"/subject/ns/{args['namespace_name']}/sa/{args['ksa_name']}"
                ]
            ),
        )

        # CREATE CUSTOM RESOURCE FOR SECRET
        secret_provider_class = gke_cluster["namespace"]["secret_provider_class"]

        created_secret_provider_class = k8s.apiextensions.CustomResource(
            resource_name=f"customresource_langfuse-secretproviderclass_{location}",
            api_version=secret_provider_class["api_version"],
            kind=secret_provider_class["kind"],
            metadata=k8s.meta.v1.ObjectMetaArgs(
                name=secret_provider_class["metadata"]["name"],
                namespace=namespace.metadata.name,
            ),
            spec={
                "provider": secret_provider_class["spec"]["provider"],
                "parameters": {
                    "secrets": secret_provider_class["spec"]["parameters"]["secrets"]
                },
            },
            opts=pulumi.ResourceOptions(provider=k8s_provider, depends_on=[namespace]),
        )

        # CREATE MANAGED CERTTIFICATE
        managed_certificate = gke_cluster["namespace"]["managed_certificate"]

        _ = k8s.apiextensions.CustomResource(
            resource_name=f"customresource_langfuse-certificate_{location}",
            api_version=managed_certificate["api_version"],
            kind=managed_certificate["kind"],
            metadata=k8s.meta.v1.ObjectMetaArgs(
                name=managed_certificate["name"],
                namespace=namespace.metadata.name,
            ),
            spec={"domains": managed_certificate["domains"]},
            opts=pulumi.ResourceOptions(
                provider=k8s_provider,
                depends_on=[namespace],
                delete_before_replace=True,
            ),
        )

        # CREATE KUBERNETES SECRETS
        k8s_secrets = gke_cluster["namespace"]["k8s_secrets"]

        _ = k8s.core.v1.Secret(
            resource_name="langfuse-secrets",
            metadata=k8s.meta.v1.ObjectMetaArgs(
                name=k8s_secrets["name"],
                namespace=namespace.metadata.name,
            ),
            string_data={
                "langfuse_salt": str(LANGFUSE_SALT),
                "langfuse_next_auth": str(LANGFUSE_NEXT_AUTH),
                "langfuse_redis_password": str(LANGFUSE_REDIS_PASSWORD),
                "langfuse_clickhouse_password": str(LANGFUSE_CLICKHOUSE_PASSWORD),
                "langfuse_pgql_password": str(LANGFUSE_PGQL_PASSWORD),
                "langfuse_encryption_key": str(LANGFUSE_ENCRYPTION_KEY),
            },
            opts=pulumi.ResourceOptions(provider=k8s_provider),
        )

        # CREATE HELM CHART
        helm = gke_cluster["namespace"]["helm"]
        # for injecting the private_ip_address output property from sql instance
        helm["values"]["postgresql"]["host"] = langfuse_postgresql.private_ip_address
        # for injecting the google auth client id and secret into helm values from github actions
        helm["values"]["langfuse"]["additionalEnv"][0]["value"] = AUTH_GOOGLE_CLIENT_ID
        helm["values"]["langfuse"]["additionalEnv"][1]["value"] = (
            AUTH_GOOGLE_CLIENT_SECRET
        )

        _ = k8s.helm.v3.Release(
            resource_name=f"langfuse-{location}",
            args=k8s.helm.v3.ReleaseArgs(
                name=helm["name"],
                chart=helm["chart"],
                namespace=namespace.metadata.name,
                repository_opts=k8s.helm.v3.RepositoryOptsArgs(
                    repo=helm["repo"],
                ),
                values=helm["values"],
                timeout=900,
            ),
            opts=pulumi.ResourceOptions(
                provider=k8s_provider,
                depends_on=[created_secret_provider_class, namespace],
            ),
        )


main()
