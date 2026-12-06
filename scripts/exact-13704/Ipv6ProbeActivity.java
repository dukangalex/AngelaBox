package org.wabi.httpsprobe;
import android.app.Activity;import android.os.Bundle;import android.widget.TextView;import java.net.*;import java.io.*;import java.nio.charset.StandardCharsets;
public class Ipv6ProbeActivity extends Activity {
 public void onCreate(Bundle state){super.onCreate(state);final TextView view=new TextView(this);view.setText("WABI_IPV6_PENDING");setContentView(view);final String stage=getIntent().getStringExtra("stage");new Thread(new Runnable(){public void run(){String result;
 try {if(stage==null || !stage.matches("(before|during|after)"))throw new IOException("invalid stage");
 try(Socket s=new Socket()){s.connect(new InetSocketAddress(InetAddress.getByName("fec0::2"),18445),12000);s.setSoTimeout(12000);s.getOutputStream().write(("WABI_IPV6_"+stage+"\n").getBytes(StandardCharsets.US_ASCII));String line=new BufferedReader(new InputStreamReader(s.getInputStream(),StandardCharsets.US_ASCII)).readLine();if(!("WABI_IPV6_ECHO_"+stage).equals(line))throw new IOException("wrong echo");result="WABI_IPV6_OK_"+stage;}}
 catch(Exception e){result="WABI_IPV6_FAILED_"+stage+"_"+e.toString();}final String r=result;android.util.Log.i("WabiIpv6Probe",r);runOnUiThread(new Runnable(){public void run(){view.setText(r);}});}}).start();}
}
