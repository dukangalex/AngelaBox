"""Read-only UI target selection for the disposable exact-APK fixture."""
import re
PKG='io.chainbox.app.isolated'
def bounds(value):
    xy=list(map(int,re.findall(r'\d+',value or '')))
    if len(xy)!=4 or xy[2]<=xy[0] or xy[3]<=xy[1]:
        raise RuntimeError('Invalid UI bounds '+repr(value))
    return xy

def select_bounds(root, labels, service_fab=False):
    nodes=[n for n in root.iter('node') if n.get('enabled')=='true' and
           (n.get('text') in labels or n.get('content-desc') in labels)]
    matches={n.get('bounds') for n in nodes}
    if len(matches)==1:
        return bounds(matches.pop())
    # Dashboard has a card toggle and a separate bottom-right service FAB.
    # Both are normal startService/toggleService UI actions (MainActivity).
    # Select the lower FAB only in this exact observed dashboard layout.
    dashboard=any(n.get('package')==PKG and n.get('text')=='Dashboard' for n in root.iter('node'))
    if service_fab and dashboard and len(matches)==2 and all(n.get('package')==PKG for n in nodes):
        a,b=sorted((bounds(x) for x in matches),key=lambda v:v[1])
        if b[1]>a[3] and b[0]>=a[0] and b[2]>b[0]:
            return b
    raise RuntimeError('Ambiguous/missing UI choice '+repr(labels)+' '+repr(matches))


def notification_allow_bounds(root):
    nodes=list(root.iter('node'))
    message=[n.get('text','') for n in nodes if n.get('package')=='com.android.permissioncontroller' and n.get('resource-id')=='com.android.permissioncontroller:id/permission_message']
    allow=[n for n in nodes if n.get('package')=='com.android.permissioncontroller' and n.get('resource-id')=='com.android.permissioncontroller:id/permission_allow_button' and n.get('enabled')=='true']
    if not allow: return None
    if len(allow)!=1 or len(message)!=1 or 'AngelaBox' not in message[0] or 'notifications' not in message[0].lower():
        raise RuntimeError('Unexpected or ambiguous notification permission')
    return bounds(allow[0].get('bounds'))

def focused_permission_button(root, package, resource_id, labels):
    nodes=[n for n in root.iter('node') if n.get('package')==package and
           n.get('resource-id')==resource_id and n.get('text') in labels and
           n.get('enabled')=='true' and n.get('focused')=='true']
    return len(nodes)==1


def runtime_permission_kind(root):
    """Only the two observed prompts needed for this disposable local-peer test."""
    nodes=list(root.iter('node'))
    prompts=[n.get('text','') for n in nodes if n.get('package')=='com.android.permissioncontroller' and n.get('resource-id')=='com.android.permissioncontroller:id/permission_message']
    if not prompts: return None
    known={
        'Allow AngelaBox to send you notifications?':'notification',
        'Allow AngelaBox to find, connect to, and determine the relative position of nearby devices?':'local-network',
    }
    if len(prompts)!=1 or prompts[0] not in known:
        raise RuntimeError('Unexpected or ambiguous runtime permission')
    allows=[n for n in nodes if n.get('package')=='com.android.permissioncontroller' and n.get('resource-id')=='com.android.permissioncontroller:id/permission_allow_button' and n.get('enabled')=='true']
    if len(allows)!=1: raise RuntimeError('Missing or ambiguous runtime allow control')
    bounds(allows[0].get('bounds'))
    return known[prompts[0]]


DOMAIN_RESOLVER_WARNING = 'missing `route.default_domain_resolver` or `domain_resolver` in dial fields is deprecated in sing-box 1.12.0 and will be removed in sing-box 1.14.0. Please check the documentation for migration.'
def known_deprecation_bounds(root):
    """Acknowledge only this exact informational warning; never arbitrary OK dialogs."""
    nodes=list(root.iter('node'))
    title=[n for n in nodes if n.get('text')=='Deprecated Warning']
    if not title: return None
    if len(title)!=1 or title[0].get('package')!=PKG:
        raise RuntimeError('Unexpected deprecation dialog owner/title')
    messages=[n for n in nodes if n.get('package')==PKG and n.get('text')==DOMAIN_RESOLVER_WARNING]
    choices=[n for n in nodes if n.get('text')=='OK' and n.get('enabled')=='true']
    if len(messages)!=1 or len(choices)!=1 or choices[0].get('package')!=PKG:
        raise RuntimeError('Unrecognized/ambiguous deprecation warning')
    return bounds(choices[0].get('bounds'))


def dashboard_idle(root):
    """True only for the target dashboard visibly idle with a Start, no Stop."""
    nodes=[n for n in root.iter('node') if n.get('package')==PKG]
    def has(labels):
        return any(n.get('text') in labels or n.get('content-desc') in labels for n in nodes)
    return has({'Dashboard'}) and has({'Idle'}) and has({'Start','启动','开始'}) and not has({'Stop','停止','Running'})


def labelled_switch(root, label):
    """Smallest target-owned subtree with exact label and one enabled switch."""
    labels=[n for n in root.iter('node') if n.get('package')==PKG and n.get('text')==label]
    if len(labels)!=1:raise RuntimeError('Missing/ambiguous switch label')
    parents={c:p for p in root.iter() for c in p}
    node=labels[0]
    while node in parents:
        node=parents[node]
        switches=[n for n in node.iter('node') if n.get('checkable')=='true']
        if switches:
            if len(switches)!=1:raise RuntimeError('Ambiguous labelled switch')
            s=switches[0]
            if s.get('package')!=PKG or s.get('enabled')!='true' or s.get('checked') not in {'true','false'}:
                raise RuntimeError('Untrusted/disabled switch')
            return bounds(s.get('bounds')),s.get('checked')=='true'
    raise RuntimeError('No switch associated with label')


def system_explicit_screen(root):
    """Require target's actual settings subpage header and back control."""
    nodes=[n for n in root.iter('node') if n.get('package')==PKG]
    return (any(n.get('text')=='系统显式' for n in nodes) and
            any(n.get('content-desc')=='返回' for n in nodes))
