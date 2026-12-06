import pathlib,sys,unittest,xml.etree.ElementTree as ET
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from ui_target import notification_allow_bounds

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
if __name__=='__main__': unittest.main()
