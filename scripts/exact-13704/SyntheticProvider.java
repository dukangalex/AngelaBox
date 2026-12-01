package org.wabi.httpsprobe;
import android.content.*;import android.database.*;import android.net.Uri;import android.os.*;import android.provider.OpenableColumns;import java.io.*;
public class SyntheticProvider extends ContentProvider {
 public boolean onCreate(){return true;}
 public String getType(Uri u){return "application/octet-stream";}
 public Cursor query(Uri u,String[] p,String s,String[] a,String o){MatrixCursor c=new MatrixCursor(new String[]{OpenableColumns.DISPLAY_NAME,OpenableColumns.SIZE}); c.addRow(new Object[]{"controlled-vpn.json",838});return c;}
 public ParcelFileDescriptor openFile(Uri u,String mode)throws FileNotFoundException{
  if(!u.getPath().equals("/controlled.json")||!mode.equals("r"))throw new FileNotFoundException();
  File f=new File(getContext().getCacheDir(),"controlled-vpn.json");try(InputStream in=getContext().getAssets().open("controlled-vpn.json");FileOutputStream out=new FileOutputStream(f)){byte[] b=new byte[4096];int n;while((n=in.read(b))!=-1)out.write(b,0,n);}catch(IOException e){throw new FileNotFoundException(e.toString());}
  return ParcelFileDescriptor.open(f,ParcelFileDescriptor.MODE_READ_ONLY);
 }
 public Uri insert(Uri u,ContentValues v){throw new UnsupportedOperationException();}public int update(Uri u,ContentValues v,String s,String[] a){throw new UnsupportedOperationException();}public int delete(Uri u,String s,String[] a){throw new UnsupportedOperationException();}
}
