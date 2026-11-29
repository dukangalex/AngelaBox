package org.lsposed.manager;
import android.app.Activity;
import android.net.Uri;
import android.os.Binder;
import android.os.Bundle;
import android.util.Log;
public final class ProbeActivity extends Activity {
  @Override public void onCreate(Bundle saved) {
    super.onCreate(saved);
    try {
      Binder testBinder = new Binder();
      String descriptor = getIntent().getBooleanExtra("wrongDescriptor", false) ? "fixture.wrong.descriptor" : "io.github.libxposed.service.IXposedService";
      testBinder.attachInterface(null, descriptor);
      Bundle extras = new Bundle(); extras.putBinder("binder", testBinder);
      Bundle response = getContentResolver().call(
          Uri.parse("content://io.chainbox.app.isolated.XposedService"),
          "SendBinder", null, extras);
      Log.i("WabiXposedFixture", "caller_uid=" + android.os.Process.myUid()
          + " response=" + (response == null ? "rejected" : "non_null"));
    } catch (Exception e) { Log.e("WabiXposedFixture", "fixture call failed", e); }
    finish();
  }
}
