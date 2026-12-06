import com.sun.jdi.*;
import com.sun.jdi.connect.*;
import com.sun.jdi.event.*;
import com.sun.jdi.request.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

// Test-only host debugger, attached to the unmodified debuggable target in a disposable guest.
public class CaptureRuntimeConfig {
  static final String CLS="io.nekohasekai.sfa.bg.BoxService";
  static final String METHOD="startWithinBudget_0E7RQCE$lambda$0";
  static final String SIG="([Lkotlin/Result;Lio/nekohasekai/sfa/bg/BoxService;Lio/nekohasekai/libbox/CommandServer;Ljava/lang/String;Lio/nekohasekai/libbox/OverrideOptions;)V";
  static Set<String> seen=new HashSet<>();
  static int armed=0, captures=0;
  static void install(VirtualMachine vm, ReferenceType cls) throws Exception {
    if (!cls.isPrepared()) return;
    String identity=cls.name()+":"+cls.classLoader(); if (!seen.add(identity)) return;
    List<Method> methods=cls.methodsByName(METHOD,SIG);
    if (methods.size()!=1) throw new IllegalStateException("exact method unavailable; count="+methods.size());
    Location location=methods.get(0).location(); if(location==null) throw new IllegalStateException("no executable location");
    BreakpointRequest b=vm.eventRequestManager().createBreakpointRequest(location);
    b.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD); b.enable(); armed++;
    System.out.println("armed "+location); System.out.flush();
  }
  public static void main(String[] args) throws Exception {
    if(args.length!=2) throw new IllegalArgumentException("port evidence-directory");
    Path out=Paths.get(args[1]); Files.createDirectories(out);
    AttachingConnector connector=Bootstrap.virtualMachineManager().attachingConnectors().stream().filter(c->c.name().equals("com.sun.jdi.SocketAttach")).findFirst().orElseThrow();
    Map<String,Connector.Argument> a=connector.defaultArguments(); a.get("hostname").setValue("127.0.0.1"); a.get("port").setValue(args[0]); a.get("timeout").setValue("20000");
    VirtualMachine vm=connector.attach(a);
    try {
      vm.suspend();
      try {
        ClassPrepareRequest c=vm.eventRequestManager().createClassPrepareRequest(); c.addClassFilter(CLS); c.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD); c.enable();
        for(ReferenceType cls:vm.classesByName(CLS)) install(vm,cls);
        Files.writeString(out.resolve("jdwp-ready.txt"),"attached; armed="+armed+"; pending class prepare if zero\n");
      } finally { vm.resume(); }
      long end=System.currentTimeMillis()+600000;
      while(System.currentTimeMillis()<end) {
        EventSet events=vm.eventQueue().remove(5000); if(events==null) continue;
        try {
          for(Event event:events) {
            if(event instanceof ClassPrepareEvent e) install(vm,e.referenceType());
            if(event instanceof BreakpointEvent e) {
              List<Value> values=e.thread().frame(0).getArgumentValues();
              if(values.size()!=5 || !(values.get(3) instanceof StringReference)) throw new IllegalStateException("unexpected method arguments: "+values.size());
              String content=((StringReference)values.get(3)).value();
              if(content.length()>1000000) throw new IllegalStateException("unexpectedly large fixture config");
              Path target=out.resolve(String.format("runtime-kernel-attempt-%02d.json",++captures));
              Files.writeString(target,content,StandardCharsets.UTF_8,StandardOpenOption.CREATE_NEW);
              System.out.println("captured "+target+" len="+content.length()+" method="+e.location()); System.out.flush();
            }
            if(event instanceof VMDisconnectEvent || event instanceof VMDeathEvent) return;
          }
        } finally { events.resume(); }
      }
    } finally { try { vm.dispose(); } catch (Exception ignored) {} }
  }
}
