import pathlib,sys,unittest,xml.etree.ElementTree as ET
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from ui_target import dashboard_idle,PKG
def ui(entries):
 r=ET.Element('hierarchy')
 for p,text,desc in entries: ET.SubElement(r,'node',{'package':p,'text':text,'content-desc':desc})
 return r
class IdleTests(unittest.TestCase):
 def test_idle_dashboard(self):
  self.assertTrue(dashboard_idle(ui([(PKG,'Dashboard',''),(PKG,'Idle',''),(PKG,'','Start')])))
 def test_running(self):
  self.assertFalse(dashboard_idle(ui([(PKG,'Dashboard',''),(PKG,'Running',''),(PKG,'','Stop')])))
 def test_stale_stop(self):
  self.assertFalse(dashboard_idle(ui([(PKG,'Dashboard',''),(PKG,'Idle',''),(PKG,'','Start'),(PKG,'','Stop')])))
 def test_other_package(self):
  self.assertFalse(dashboard_idle(ui([('other','Dashboard',''),('other','Idle',''),('other','','Start')])))
 def test_missing_dashboard(self):
  self.assertFalse(dashboard_idle(ui([(PKG,'Idle',''),(PKG,'','Start')])))
 def test_real_prior_idle(self):
  p=pathlib.Path('/home/user/workspace/exact-47618031796/evidence/restart-control-0.xml')
  if not p.exists(): self.skipTest('original evidence unavailable')
  self.assertTrue(dashboard_idle(ET.parse(p).getroot()))
 def test_real_running(self):
  p=pathlib.Path('/home/user/workspace/exact-47618031796/evidence/second-stop-control-0.xml')
  if not p.exists(): self.skipTest('original evidence unavailable')
  self.assertFalse(dashboard_idle(ET.parse(p).getroot()))
if __name__=='__main__': unittest.main()
