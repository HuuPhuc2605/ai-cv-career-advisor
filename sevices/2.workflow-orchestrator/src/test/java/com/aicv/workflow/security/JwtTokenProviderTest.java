package com.aicv.workflow.security;
import com.nimbusds.jose.*;
import com.nimbusds.jose.crypto.RSASSASigner;
import com.nimbusds.jose.jwk.gen.RSAKeyGenerator;
import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jwt.*;
import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.Test;
import java.net.InetSocketAddress;
import java.time.Instant;
import java.util.*;
import static org.junit.jupiter.api.Assertions.*;
class JwtTokenProviderTest {
 @Test void verifiesSignedJwksIssuerAudienceAndServerAdminAllowlist()throws Exception{
  var key=new RSAKeyGenerator(2048).keyID("test").generate();
  var server=HttpServer.create(new InetSocketAddress("127.0.0.1",0),0);
  server.createContext("/jwks",e->{byte[] b=new JWKSet(key.toPublicJWK()).toString().getBytes();e.getResponseHeaders().set("Content-Type","application/json");e.sendResponseHeaders(200,b.length);e.getResponseBody().write(b);e.close();});server.start();
  try{
   String id=UUID.randomUUID().toString(),issuer="https://project.supabase.co/auth/v1";
   var verifier=new JwtTokenProvider("http://127.0.0.1:"+server.getAddress().getPort()+"/jwks",issuer,id);
   var claims=new JWTClaimsSet.Builder().subject(id).issuer(issuer).audience("authenticated").claim("role","authenticated").expirationTime(Date.from(Instant.now().plusSeconds(60))).build();
   var token=new SignedJWT(new JWSHeader.Builder(JWSAlgorithm.RS256).keyID("test").build(),claims);token.sign(new RSASSASigner(key));
   assertTrue(verifier.validateAndExtract(token.serialize()).isAdmin());
   var bad=new SignedJWT(new JWSHeader.Builder(JWSAlgorithm.RS256).keyID("test").build(),new JWTClaimsSet.Builder(claims).audience("other").build());bad.sign(new RSASSASigner(key));
   assertNull(verifier.validateAndExtract(bad.serialize()));assertNull(verifier.validateAndExtract("invalid"));
  }finally{server.stop(0);}
 }
}
