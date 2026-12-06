import pathlib,sys,unittest,xml.etree.ElementTree as ET
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from ui_target import known_deprecation_bounds,DOMAIN_RESOLVER_WARNING,PKG

def dialog():
 r=ET.Element('hierarchy')
 for text in ['Deprecated Warning',DOMAIN_RESOLVER_WARNING,'OK']:
  ET.SubElement(r,'node',{'package':PKG,'text':text,'enabled':'true','bounds':'[277,398][298,418]'})
 return r
class DeprecationTest(unittest.TestCase):
 def test_exact(self): self.assertEqual(known_deprecation_bounds(dialog()),[277,398,298,418])
 def test_other_dialog(self): self.assertIsNone(known_deprecation_bounds(ET.fromstring('<hierarchy><node text="OK"/></hierarchy>')))
 def test_unknown_message(self):
  r=dialog();r[1].set('text','unknown warning')
  with self.assertRaises(RuntimeError):known_deprecation_bounds(r)
 def test_other_owner(self):
  r=dialog();r[2].set('package','other')
  with self.assertRaises(RuntimeError):known_deprecation_bounds(r)
 def test_duplicate_ok(self):
  r=dialog();r.append(r[2])
  with self.assertRaises(RuntimeError):known_deprecation_bounds(r)
 def test_disabled(self):
  r=dialog();r[2].set('enabled','false')
  with self.assertRaises(RuntimeError):known_deprecation_bounds(r)
 def test_observed(self):
  p=pathlib.Path('/home/user/workspace/exact-current/47610580121/raw/vpn-transition-18.xml')
  if not p.exists():self.skipTest('local evidence not present')
  self.assertEqual(known_deprecation_bounds(ET.parse(p).getroot()),[277,398,298,418])
if __name__=='__main__':unittest.main()
