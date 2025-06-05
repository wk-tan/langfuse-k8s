from enum import Enum


class GCPRegionAbbreviation(Enum):
    asia_southeast1 = "sg"
    europe_west3 = "de"

    @classmethod
    def get_abbr(cls, region):
        region_mapping = {
            "asia-southeast1": cls.asia_southeast1,
            "europe-west3": cls.europe_west3,
        }
        return region_mapping[region]

    @classmethod
    def get_suffix(cls, region):
        return f"_{cls.get_abbr(region).value}"


class GCPRegionGarloc(Enum):
    asia_southeast1 = "asia-southeast1-docker.pkg.dev"
    europe_west3 = "europe-west3-docker.pkg.dev"

    @classmethod
    def get_garloc(cls, region):
        region_mapping = {
            "asia-southeast1": cls.asia_southeast1,
            "europe-west3": cls.europe_west3,
        }
        return region_mapping[region]
