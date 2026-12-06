package org.wabi.httpsprobe;
import android.app.Activity;import android.os.Bundle;import android.widget.TextView;import java.net.*;import java.nio.charset.StandardCharsets;
public class UdpProbeActivity extends Activity {
 public void onCreate(Bundle state){super.onCreate(state);final TextView v=new TextView(this);v.setText("WABI_UDP_PENDING");setContentView(v);final String stage=getIntent().getStringExtra("stage");
 new Thread(()->{String result;try{
  if(stage==null||!stage.matches("[a-z0-9-]{1,40}"))throw new IllegalArgumentException("stage");
  byte[] b=("WABI_UDP_"+stage).getBytes(StandardCharsets.US_ASCII);
  try(DatagramSocket s=new DatagramSocket()){s.setSoTimeout(15000);s.connect(InetAddress.getByName("10.123.45.68"),18553);s.send(new DatagramPacket(b,b.length));byte[] buf=new byte[256];DatagramPacket reply=new DatagramPacket(buf,buf.length);s.receive(reply);String got=new String(reply.getData(),reply.getOffset(),reply.getLength(),StandardCharsets.US_ASCII);if(!got.equals("WABI_ECHO_WABI_UDP_"+stage))throw new IllegalStateException("wrong echo");result="WABI_UDP_OK_"+stage;}
 }catch(Exception e){result="WABI_UDP_FAILED_"+e.toString();}final String r=result;android.util.Log.i("WabiUdpProbe",r);runOnUiThread(()->v.setText(r));}).start();}
}
