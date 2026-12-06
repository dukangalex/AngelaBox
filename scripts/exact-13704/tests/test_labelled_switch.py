import pathlib,sys,unittest,xml.etree.ElementTree as ET
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from ui_target import labelled_switch,PKG
class SwitchTests(unittest.TestCase):
 def fixture(self,checked='true',package=PKG,extra=False):
  r=ET.Element('hierarchy');row=ET.SubElement(r,'node');ET.SubElement(row,'node',{'package':PKG,'text':'禁用 IPv6'});ET.SubElement(row,'node',{'package':package,'checkable':'true','checked':checked,'enabled':'true','bounds':'[280,200][340,240]'})
  if extra:ET.SubElement(row,'node',{'checkable':'true'})
  return r
 def test_on(self):self.assertEqual(labelled_switch(self.fixture(),'禁用 IPv6'),([280,200,340,240],True))
 def test_off(self):self.assertFalse(labelled_switch(self.fixture('false'),'禁用 IPv6')[1])
 def test_foreign(self):
  with self.assertRaises(RuntimeError):labelled_switch(self.fixture(package='other'),'禁用 IPv6')
 def test_ambiguous(self):
  with self.assertRaises(RuntimeError):labelled_switch(self.fixture(extra=True),'禁用 IPv6')
 def test_missing(self):
  with self.assertRaises(RuntimeError):labelled_switch(self.fixture(),'other')
