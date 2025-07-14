import google.auth
import google.auth.exceptions
from google.auth.credentials import AnonymousCredentials
from google.cloud import storage


class GCSClient:
    def __init__(self, bucket_name: str):
        self.client = self.create_client()
        self.bucket = self.client.bucket(bucket_name)

    def create_client(self):
        try:
            google.auth.default()
            return storage.Client()
        except google.auth.exceptions.DefaultCredentialsError:
            return storage.Client(
                project="data-local-warehouse",
                credentials=AnonymousCredentials(),
            )

    def read_file_from_gcs(self, file_path: str) -> str:
        blob = self.bucket.blob(file_path)

        return blob.download_as_text()

    def list_gcs_files(self, prefix: str = "") -> list[str]:
        blobs = self.bucket.list_blobs(prefix=prefix)

        return [
            blob.name
            for blob in blobs
            if blob.name.endswith(".html") or blob.name.endswith(".md")
        ]
