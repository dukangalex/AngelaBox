import pathlib,sys,unittest,xml.etree.ElementTree as ET
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
import backup_validation as b

def root(*attrs):
 h=ET.Element('hierarchy')
 for a in attrs: ET.SubElement(h,'node',a)
 return h
class BackupSelectorTests(unittest.TestCase):
 def node(self,package='io.chainbox.app.isolated',text='备份数据到本地',bounds='[1,2][11,12]'):
  return {'package':package,'text':text,'bounds':bounds,'enabled':'true'}
 def test_tap_unique_in_target(self):
  with patch.object(b,'adb') as a:
   b.tap(root(self.node()),{'备份数据到本地'},b.PKG)
   a.assert_called_once_with('shell','input','tap','6','7')
 def test_wrong_package_fails_closed(self):
  with patch.object(b,'adb') as a:
   with self.assertRaises(RuntimeError): b.tap(root(self.node(package='evil')) ,{'备份数据到本地'},b.PKG)
   a.assert_not_called()
 def test_duplicate_target_fails_closed(self):
  with patch.object(b,'adb') as a:
   with self.assertRaises(RuntimeError): b.tap(root(self.node(),self.node(bounds='[20,2][40,12]')) ,{'备份数据到本地'},b.PKG)
   a.assert_not_called()
 def test_matching_label_requires_package(self):
  self.assertFalse(b.has(root(self.node(package='evil')) ,{'备份数据到本地'},b.PKG))
class BackupStorageTests(unittest.TestCase):
 def test_find_traverses_symlink_root_and_rejects_noise(self):
  import tempfile
  with tempfile.TemporaryDirectory() as d, patch.object(b,'E',pathlib.Path(d)), patch.object(b,'adb',side_effect=['/sdcard -> /storage/self/primary','/sdcard/./AngelaBox-backup.zip\nnoise\n']) as a:
   self.assertEqual(b.backup_paths(),['/sdcard/./AngelaBox-backup.zip'])
   self.assertEqual(a.call_args_list[1].args,('shell','find','/sdcard/.','-name','AngelaBox-backup.zip','-type','f'))
   self.assertTrue((pathlib.Path(d)/'backup-find.txt').exists())
if __name__=='__main__':unittest.main()
