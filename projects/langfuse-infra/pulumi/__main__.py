import os

import pulumi
import pulumi_gcp as gcp

LANGFUSE_PGQL_PASSWORD = os.environ.get("LANGFUSE_PGQL_PASSWORD")
LANGFUSE_PGQL_ROOT_PASSWORD = os.environ.get("LANGFUSE_PGQL_ROOT_PASSWORD")


def main() -> None:
    gcp_config = pulumi.Config("gcp")
    input_config = pulumi.Config("input")
    label_config = pulumi.Config("label")

    resource = input_config.require_object("resource")

    # PROVISION SERVICE ACCOUNT & GRANT ROLES
    service_account = resource["service_account"]
    account_alias = service_account["account_id"].replace("-", "_")
    created_service_account = gcp.serviceaccount.Account(
        resource_name=f"account_{account_alias}",
        account_id=service_account["account_id"],
        display_name=service_account["display_name"],
        description=service_account["description"],
        project=gcp_config.require("project"),
    )
    for role in service_account["roles"]:
        role_alias = role["id"].split("/")[-1].replace(".", "_")
        _ = gcp.projects.IAMMember(
            resource_name=f"iammember_{account_alias}_{role_alias}",
            member=created_service_account.member,
            project=gcp_config.require("project"),
            role=role["id"],
            condition=role.get("condition"),
        )

    # PROVISION VPC NETWORK
    network = resource["network"]
    network_alias = network["name"].replace("-", "_")

    created_network = gcp.compute.Network(
        resource_name=f"network_{network_alias}",
        name=network["name"],
        auto_create_subnetworks=network["auto_create_subnetworks"],
        project=gcp_config.require("project"),
    )

    # PROVISION SUBNETWORK
    subnetwork = resource["subnetwork"]
    subnetwork_alias = subnetwork["name"].replace("-", "_")

    _ = gcp.compute.Subnetwork(
        resource_name=f"subnetwork_{subnetwork_alias}",
        name=subnetwork["name"],
        network=created_network.id,
        region=subnetwork["region"],
        ip_cidr_range=subnetwork["ip_cidr_range"],
    )

    # PROVISION GLOBAL EXTERNAL ADDRESS - INGRESS
    external_address = resource["external_address"]
    global_address_alias = external_address["name"].replace("-", "_")
    created_external_address = gcp.compute.GlobalAddress(
        resource_name=f"globaladdress_{global_address_alias}",
        name=external_address["name"],
        address_type=external_address["address_type"],
        ip_version=external_address["ip_version"],
        labels={
            "component": label_config.require("component"),
            "epic": label_config.require("epic"),
            "owner": label_config.require("owner"),
        },
    )
    # EXPORT REQUIRED OUTPUTS
    pulumi.export("langfuse_static_ip", created_external_address.address)

    # PROVISION GLOBAL INTERNAL ADDRESS - VPC PEERING
    internal_address = resource["internal_address"]
    global_address_alias = internal_address["name"].replace("-", "_")
    created_internal_address = gcp.compute.GlobalAddress(
        resource_name=f"globaladdress_{global_address_alias}",
        name=internal_address["name"],
        purpose=internal_address["purpose"],
        address_type=internal_address["address_type"],
        prefix_length=internal_address["prefix_length"],
        network=created_network.id,
        labels={
            "component": label_config.require("component"),
            "epic": label_config.require("epic"),
            "owner": label_config.require("owner"),
        },
    )

    # PROVISION VPC PEERING CONNECTION
    vpc_peering = resource["vpc_peering"]

    created_vpc_peering = gcp.servicenetworking.Connection(
        resource_name="connection_langfuse_vpc_peering",
        network=created_network.id,
        service=vpc_peering["service"],
        reserved_peering_ranges=[created_internal_address.name],
    )

    # PROVISION FIREWALL RULES FOR INTERNAL COMMUNICATION
    firewall_rules = resource["firewall_rules"]
    firewall_rules_alias = firewall_rules["name"].replace("-", "_")

    _ = gcp.compute.Firewall(
        resource_name=f"firewall_{firewall_rules_alias}",
        name=firewall_rules["name"],
        network=created_network.id,
        allows=firewall_rules["allows"],
        source_ranges=firewall_rules["source_ranges"],
    )

    # PROVISION CLOUD STORAGE
    cloud_storage = resource["cloud_storage"]
    for location in cloud_storage["locations"]:
        bucket_alias = cloud_storage["name"].replace("-", "_")
        _ = gcp.storage.Bucket(
            resource_name=f"bucket_{bucket_alias}_{location}",
            lifecycle_rules=cloud_storage["lifecycle_rule"],
            location=location,
            name=cloud_storage["name"],
            project=gcp_config.require("project"),
            public_access_prevention=cloud_storage["public_access_prevention"],
            storage_class=cloud_storage["storage_class"],
            uniform_bucket_level_access=cloud_storage["uniform_bucket_level_access"],
            force_destroy=cloud_storage["force_destroy"],
            labels={
                "component": label_config.require("component"),
                "epic": label_config.require("epic"),
                "owner": label_config.require("owner"),
            },
        )

    # PROVISION SQL INSTANCE
    sql_instance = resource["sql_instance"]
    sql_instance_alias = sql_instance["name"].replace("-", "_")

    created_sql_instance = gcp.sql.DatabaseInstance(
        resource_name=f"databaseinstance_{sql_instance_alias}",
        name=sql_instance["name"],
        database_version=sql_instance["database_version"],
        region=sql_instance["region"],
        settings=gcp.sql.DatabaseInstanceSettingsArgs(
            tier=sql_instance["tier"],
            activation_policy=sql_instance["activation_policy"],
            database_flags=sql_instance["database_flags"],
            edition=sql_instance["edition"],
            ip_configuration=gcp.sql.DatabaseInstanceSettingsIpConfigurationArgs(
                ipv4_enabled=sql_instance["ip_configuration"]["ipv4_enabled"],
                private_network=created_network.self_link,
                enable_private_path_for_google_cloud_services=sql_instance[
                    "ip_configuration"
                ]["enable_private_path_for_google_cloud_services"],
            ),
            password_validation_policy=gcp.sql.DatabaseInstanceSettingsPasswordValidationPolicyArgs(
                enable_password_policy=sql_instance["password_validation_policy"][
                    "enable_password_policy"
                ]
            ),
            backup_configuration=gcp.sql.DatabaseInstanceSettingsBackupConfigurationArgs(
                enabled=sql_instance["backup_configuration"]["enabled"],
                point_in_time_recovery_enabled=sql_instance["backup_configuration"][
                    "point_in_time_recovery_enabled"
                ],
                transaction_log_retention_days=sql_instance["backup_configuration"][
                    "transaction_log_retention_days"
                ],
            ),
            user_labels={
                "component": label_config.require("component"),
                "epic": label_config.require("epic"),
                "owner": label_config.require("owner"),
            },
        ),
        root_password=LANGFUSE_PGQL_ROOT_PASSWORD,
        project=gcp_config.require("project"),
        opts=pulumi.ResourceOptions(depends_on=[created_vpc_peering]),
    )

    # PROVISION SQL USER INSTANCE
    sql_user = resource["sql_user"]
    sql_user_alias = sql_user["name"].replace("-", "_")

    _ = gcp.sql.User(
        resource_name=f"user_{sql_user_alias}_db_user",
        name=sql_user["name"],
        instance=created_sql_instance.name,
        password=LANGFUSE_PGQL_PASSWORD,
        project=gcp_config.require("project"),
    )


main()
