import pathlib,sys,unittest,xml.etree.ElementTree as ET
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from ui_target import system_explicit_screen,PKG
class PageTests(unittest.TestCase):
 def root(self,title,back='返回',package=PKG):
  r=ET.Element('hierarchy');ET.SubElement(r,'node',{'package':package,'text':title});ET.SubElement(r,'node',{'package':package,'content-desc':back});return r
 def test_page(self):self.assertTrue(system_explicit_screen(self.root('系统显式')))
 def test_wrong_page(self):self.assertFalse(system_explicit_screen(self.root('Remote Control')))
 def test_settings_list_not_page(self):self.assertFalse(system_explicit_screen(self.root('System Explicit','')))
 def test_wrong_owner(self):self.assertFalse(system_explicit_screen(self.root('系统显式',package='other')))
 def test_missing_back(self):self.assertFalse(system_explicit_screen(self.root('系统显式','')))
