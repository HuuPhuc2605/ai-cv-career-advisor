package com.aicv.workflow.security;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.security.oauth2.jwt.*;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.core.*;
import org.springframework.stereotype.Component;
import java.util.*;
@Component
public class JwtTokenProvider {
 private final JwtDecoder decoder; private final Set<String> admins;
 public JwtTokenProvider(@Value("${jwt.jwks-url}") String jwks, @Value("${jwt.issuer}") String issuer,
   @Value("${app.workflow.admin-ids:}") String adminIds) {
  var n = NimbusJwtDecoder.withJwkSetUri(jwks).jwsAlgorithms(a -> {a.add(SignatureAlgorithm.ES256);a.add(SignatureAlgorithm.RS256);}).build();
  n.setJwtValidator(new DelegatingOAuth2TokenValidator<>(JwtValidators.createDefaultWithIssuer(issuer), jwt ->
   jwt.getAudience().contains("authenticated") && jwt.getExpiresAt()!=null && "authenticated".equals(jwt.getClaimAsString("role"))
    ? OAuth2TokenValidatorResult.success() : OAuth2TokenValidatorResult.failure(new OAuth2Error("invalid_token"))));
  decoder=n;admins=new HashSet<>(Arrays.stream(adminIds.split(",")).map(String::trim).filter(s -> !s.isEmpty()).toList());
 }
 public UserPrincipal validateAndExtract(String token) {
  try {var j=decoder.decode(token);String id=UUID.fromString(j.getSubject()).toString();
   return UserPrincipal.create(id,j.getClaimAsString("email"),admins.contains(id)?"ADMIN":"USER");
  } catch(JwtException | IllegalArgumentException e) {return null;}
 }
}
