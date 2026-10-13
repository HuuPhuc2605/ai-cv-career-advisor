package com.aicv.workflow.config;
import software.amazon.awssdk.auth.credentials.AwsCredentialsProvider;
import software.amazon.awssdk.auth.signer.Aws4Signer;
import software.amazon.awssdk.auth.signer.params.Aws4PresignerParams;
import software.amazon.awssdk.http.SdkHttpFullRequest;
import software.amazon.awssdk.http.SdkHttpMethod;
import software.amazon.awssdk.regions.Region;
import java.net.URI;
import java.time.Instant;

/** Short-lived token; never log or persist the signed URL. */
public class RedisIamTokenProvider {
    private final AwsCredentialsProvider credentials;
    private final String cache, user, region;
    public RedisIamTokenProvider(AwsCredentialsProvider credentials, String cache, String user, String region) {
        if (cache.isBlank() || user == null || user.isBlank()) throw new IllegalArgumentException("Redis IAM cache/user required");
        this.credentials = credentials; this.cache = cache; this.user = user; this.region = region;
    }
    public String token() {
        var request = SdkHttpFullRequest.builder().method(SdkHttpMethod.GET).uri(URI.create("http://" + cache + "/"))
                .appendRawQueryParameter("Action", "connect").appendRawQueryParameter("User", user)
                .appendRawQueryParameter("ResourceType", "ServerlessCache").build();
        return Aws4Signer.create().presign(request, Aws4PresignerParams.builder()
                .awsCredentials(credentials.resolveCredentials()).signingName("elasticache")
                .signingRegion(Region.of(region)).expirationTime(Instant.now().plusSeconds(900)).build())
                .getUri().toString().replaceFirst("^http://", "");
    }
}
