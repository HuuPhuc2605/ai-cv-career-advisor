package com.aicv.workflow.config;
import com.aicv.workflow.security.*;
import com.aicv.workflow.service.WorkflowStateService;
import lombok.RequiredArgsConstructor;
import org.springframework.messaging.*;
import org.springframework.messaging.support.ChannelInterceptor;
import org.springframework.messaging.simp.stomp.*;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.stereotype.Component;
@Component @RequiredArgsConstructor
public class WebSocketAuthorization implements ChannelInterceptor {
 private final JwtTokenProvider tokens; private final WorkflowStateService workflows; private final AccountAccess accounts;
 @Override public Message<?> preSend(Message<?> message,MessageChannel channel){
  var h=org.springframework.messaging.support.MessageHeaderAccessor.getAccessor(message,StompHeaderAccessor.class);
  if(h==null)return message;
  if(h.getCommand()==StompCommand.CONNECT){
   String auth=h.getFirstNativeHeader("Authorization");
   var p=auth!=null && auth.startsWith("Bearer ")?tokens.validateAndExtract(auth.substring(7)):null;
   if(p==null)throw new AccessDeniedException("Token required");
   p=accounts.check(p);
   if(p==null)throw new AccessDeniedException("Account blocked");
   h.setUser(new UsernamePasswordAuthenticationToken(p,null,p.getAuthorities()));
  }else if(h.getCommand()==StompCommand.SUBSCRIBE){
   if(!(h.getUser() instanceof UsernamePasswordAuthenticationToken a) || !(a.getPrincipal() instanceof UserPrincipal p))throw new AccessDeniedException("Token required");
   p=accounts.check(p);
   if(p==null)throw new AccessDeniedException("Account blocked");
   String d=h.getDestination();boolean allowed=false;
   if(d!=null && d.startsWith("/topic/users/"))allowed=d.equals("/topic/users/"+p.getUserId());
   else if(d!=null && d.startsWith("/topic/workflows/"))allowed=p.isAdmin() || workflows.getWorkflow(d.substring("/topic/workflows/".length())).getUserId().equals(p.getUserId());
   else if("/topic/admin/alerts".equals(d))allowed=p.isAdmin();
   if(!allowed)throw new AccessDeniedException("Subscription denied");
  }else if(h.getCommand()==StompCommand.SEND)throw new AccessDeniedException("Client publishing disabled");
  return message;
 }
}
