import asyncio
from urllib.parse import urlparse, unquote
import boto3


class FileSourceError(ValueError):
    pass


class FileSizeError(ValueError):
    pass


class ObjectStorageClient:
    """Accept only configured S3 objects, never arbitrary HTTP URLs."""
    def __init__(self, bucket: str, endpoint=None, access_key=None, secret_key=None,
                 region="us-east-1", max_bytes=10 * 1024 * 1024, allowed_buckets=None):
        self.bucket = bucket
        self.region = region
        self.max_bytes = max_bytes
        self.allowed_buckets = {bucket, *(allowed_buckets or [])}
        self.client = boto3.client("s3", endpoint_url=endpoint,
            aws_access_key_id=access_key, aws_secret_access_key=secret_key, region_name=region)

    def resolve(self, reference: str) -> tuple[str, str]:
        parsed = urlparse(reference)
        if parsed.scheme == "s3":
            bucket, key = parsed.netloc, parsed.path.lstrip("/")
        elif parsed.scheme == "https" and not (parsed.username or parsed.password
                or parsed.query or parsed.fragment or parsed.port):
            # Translate trusted S3 metadata URLs into SDK references; never fetch HTTP.
            hosts = {f"{item}.s3.{self.region}.amazonaws.com": item
                     for item in self.allowed_buckets}
            hosts.update({f"{item}.s3.amazonaws.com": item for item in self.allowed_buckets})
            bucket = hosts.get(parsed.hostname)
            if bucket is None:
                raise FileSourceError("Object source is not allowed")
            key = unquote(parsed.path.lstrip("/"))
        elif not parsed.scheme and not parsed.netloc:
            bucket, key = self.bucket, reference.lstrip("/")
        else:
            raise FileSourceError("Only configured S3 references are accepted")
        if bucket not in self.allowed_buckets or not key or ".." in key.split("/"):
            raise FileSourceError("Object source is not allowed")
        return bucket, key

    async def download(self, reference: str) -> bytes:
        return await asyncio.to_thread(self._download, *self.resolve(reference))

    def _download(self, bucket: str, key: str) -> bytes:
        response = self.client.get_object(Bucket=bucket, Key=key)
        body = response["Body"]
        try:
            if response.get("ContentLength", 0) > self.max_bytes:
                raise FileSizeError("Document exceeds size limit")
            content = body.read(self.max_bytes + 1)
            if len(content) > self.max_bytes:
                raise FileSizeError("Document exceeds size limit")
            return content
        finally:
            body.close()

    def upload(self, content: bytes, object_key: str, content_type: str) -> str:
        if len(content) > self.max_bytes:
            raise FileSizeError("Document exceeds size limit")
        self.client.put_object(Bucket=self.bucket, Key=object_key, Body=content,
                              ContentType=content_type)
        return f"s3://{self.bucket}/{object_key}"

    def delete(self, reference: str) -> None:
        bucket, key = self.resolve(reference)
        self.client.delete_object(Bucket=bucket, Key=key)
