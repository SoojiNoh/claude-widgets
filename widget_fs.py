pass
import os

import objc
from AppKit import NSWindowStyleMaskFullScreen
from Foundation import NSDistributedNotificationCenter, NSObject
from PyObjCTools import AppHelper

PRIMARY, AUX = 128, 256
_wins, _saved, _L = [], {}, []

def name(pid):
    return f"claude.widgetFS.{pid}"

def is_fs(win):
    return bool(win.styleMask() & NSWindowStyleMaskFullScreen)

def request(pid, on):
    NSDistributedNotificationCenter.defaultCenter().postNotificationName_object_userInfo_deliverImmediately_(
        name(pid), None, {"on": bool(on)}, True)

class _L_(NSObject):
    def fs_(self, note):
        on = bool((note.userInfo() or {}).get("on"))
        w = next((x for x in _wins if x.isKeyWindow()), None) or next((x for x in _wins if is_fs(x) != on and x.isVisible()), None)
        if w is None or is_fs(w) == on:
            return
        if on:
            _saved[id(w)] = w.collectionBehavior()
            w.setCollectionBehavior_((w.collectionBehavior() & ~AUX) | PRIMARY)
            w.toggleFullScreen_(None)
        else:
            w.toggleFullScreen_(None)
            AppHelper.callLater(1.5, lambda: None if is_fs(w) else w.setCollectionBehavior_(_saved.pop(id(w), w.collectionBehavior())))

def install(win):
    if not _L:
        _L.append(_L_.alloc().init())
        NSDistributedNotificationCenter.defaultCenter().addObserver_selector_name_object_(_L[0], "fs:", name(os.getpid()), None)
    if win not in _wins:
        _wins.append(win)
