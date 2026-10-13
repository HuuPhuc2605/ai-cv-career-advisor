import valkey
from valkey.credentials import CredentialProvider
from developer_toolkit_elasticache import ElastiCacheIAMAuthTokenProvider

auth = ElastiCacheIAMAuthTokenProvider(
    serverless_cache_name="ai-cv-career-advisor-redis",
    user_id="default.iam-user",
    region="us-east-1",
)

class IAMCredentials(CredentialProvider):
    def get_credentials(self):
        return auth.user_id, auth.get_token()

client = valkey.ValkeyCluster(
    host="ai-cv-career-advisor-redis-mvxjfl.public.serverless.use1.cache.amazonaws.com",
    port=6379,
    ssl=True,
    credential_provider=IAMCredentials(),
    socket_connect_timeout=10,
    socket_timeout=10,
)

try:
    print("PING:", client.ping())
finally:
    client.close()