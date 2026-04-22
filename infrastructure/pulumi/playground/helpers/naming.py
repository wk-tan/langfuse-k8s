"""Resource naming utilities for Pulumi infrastructure."""


def make_resource_name(resource_type: str, *identifiers: str) -> str:
    """Generate standardized Pulumi resource name.

    Examples:
        >>> make_resource_name("registry", "prompt-playground", "asia-southeast1")
        'registry_prompt_playground_asia_southeast1'
    """

    def normalize(s: str) -> str:
        return s.replace("-", "_").replace(".", "_").replace("/", "_")

    parts = [resource_type] + [normalize(identifier) for identifier in identifiers]
    return "_".join(parts)
