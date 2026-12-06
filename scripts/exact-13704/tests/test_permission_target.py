import pathlib,sys,unittest,xml.etree.ElementTree as ET
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from ui_target import notification_allow_bounds, focused_permission_button, runtime_permission_kind

def ui(message='Allow AngelaBox to send you notifications?', package='com.android.permissioncontroller'):
    root=ET.Element('hierarchy')
    ET.SubElement(root,'node',{'package':package,'resource-id':'com.android.permissioncontroller:id/permission_message','text':message})
    ET.SubElement(root,'node',{'package':package,'resource-id':'com.android.permissioncontroller:id/permission_allow_button','enabled':'true','bounds':'[49,339][311,387]'})
    return root
class PermissionTargetTest(unittest.TestCase):
    def test_notification(self): self.assertEqual(notification_allow_bounds(ui()),[49,339,311,387])
    def test_other_permission(self):
        with self.assertRaises(RuntimeError): notification_allow_bounds(ui('Allow AngelaBox to access location?'))
    def test_other_app(self):
        with self.assertRaises(RuntimeError): notification_allow_bounds(ui('Allow Other to send you notifications?'))
    def test_other_package(self): self.assertIsNone(notification_allow_bounds(ui(package='other')))
    def test_duplicate(self):
        root=ui(); root.append(list(root)[1])
        with self.assertRaises(RuntimeError): notification_allow_bounds(root)
class FocusedPermissionTest(unittest.TestCase):
    def focused(self, **changes):
        r=ui(); n=list(r)[1]; n.set('text','Allow'); n.set('focused','true')
        for k,v in changes.items(): n.set(k.replace('_','-'),v)
        return r
    def check(self,r): return focused_permission_button(r,'com.android.permissioncontroller','com.android.permissioncontroller:id/permission_allow_button',{'Allow'})
    def test_focus(self): self.assertTrue(self.check(self.focused()))
    def test_unfocused(self): self.assertFalse(self.check(self.focused(focused='false')))
    def test_wrong_control(self): self.assertFalse(self.check(self.focused(resource_id='other')))
    def test_wrong_package(self): self.assertFalse(self.check(self.focused(package='other')))
    def test_disabled(self): self.assertFalse(self.check(self.focused(enabled='false')))
    def test_duplicate(self):
        r=self.focused();r.append(list(r)[1]);self.assertFalse(self.check(r))
class RuntimePermissionTest(unittest.TestCase):
    def test_notification(self): self.assertEqual(runtime_permission_kind(ui()),'notification')
    def test_local_network(self): self.assertEqual(runtime_permission_kind(ui('Allow AngelaBox to find, connect to, and determine the relative position of nearby devices?')),'local-network')
    def test_other_app(self):
        with self.assertRaises(RuntimeError): runtime_permission_kind(ui('Allow Other to send you notifications?'))
    def test_unexpected_permission(self):
        with self.assertRaises(RuntimeError): runtime_permission_kind(ui('Allow AngelaBox to access location?'))
    def test_wrong_package(self): self.assertIsNone(runtime_permission_kind(ui(package='other')))
    def test_duplicate(self):
        r=ui();r.append(list(r)[0])
        with self.assertRaises(RuntimeError): runtime_permission_kind(r)
    def test_disabled(self):
        r=ui();list(r)[1].set('enabled','false')
        with self.assertRaises(RuntimeError): runtime_permission_kind(r)
    def test_observed_xml(self):
        base=pathlib.Path('/home/user/workspace/exact-current/47599447800/evidence')
        if not base.exists(): self.skipTest('local evidence not present')
        for filename,kind in [('notification-focus-0.xml','notification'),('vpn-transition-1.xml','local-network')]:
            self.assertEqual(runtime_permission_kind(ET.parse(base/filename).getroot()),kind)
if __name__=='__main__': unittest.main()
