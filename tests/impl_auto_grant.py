#!/usr/bin/env python3
# SPDX-License-Identifier: LGPL-2.1-or-later
"""Test double for org.freedesktop.impl.portal.Scanner, the part of the portal that draws the dialog.

It shows nothing and answers at once: it grants the first scanner it is offered, or every scanner
when the application asked for `multiple`. That lets the scenario checks run against the real
frontend without someone pressing Return. The real dialog is tested on its own.

When the frontend says it is still searching, the answer waits for the last UpdateScanners, so the
scanners that arrive later are offered too.

    impl_auto_grant.py BUS_NAME IMPL_INTERFACE_XML
"""
import os
import sys

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib

PATH = "/org/freedesktop/portal/desktop"


def main():
    name, xml_path = sys.argv[1], sys.argv[2]
    with open(xml_path) as f:
        node = Gio.DBusNodeInfo.new_for_xml(f.read())
    iface = node.interfaces[0]

    waiting = {}

    def answer(invocation, ids, multiple, app_id, offered, persist=False):
        chosen = ids if multiple else ids[:1]
        print(f"SelectScanners for {app_id!r}: offered {offered}, granting {chosen}", flush=True)
        # While the file named by STAND_IN_ALL exists the user allows every scanner. It says so even
        # when the application did not ask, which the frontend must not take.
        every = os.path.exists(os.environ.get("STAND_IN_ALL", "/nonexistent"))
        if not chosen and not every:
            invocation.return_value(GLib.Variant("(ua{sv})", (1, {})))
            return
        results = {"scanners": GLib.Variant("as", [] if every else chosen)}
        if every:
            results["all"] = GLib.Variant("b", True)
        # The user agrees to be remembered when the application asks, unless the file named by
        # STAND_IN_DECLINE_PERSIST exists: the answer a dialog with a switch gives
        if persist and not os.path.exists(os.environ.get("STAND_IN_DECLINE_PERSIST", "/nonexistent")):
            results["persist"] = GLib.Variant("b", True)
        invocation.return_value(GLib.Variant("(ua{sv})", (0, results)))

    def on_call(_conn, _sender, _path, _iface, method, params, invocation):
        if method == "UpdateScanners":
            handle, scanners, searching = params.unpack()
            ids = [s[0] for s in scanners]
            print(f"UpdateScanners {ids}, searching {searching}", flush=True)
            invocation.return_value(None)
            entry = waiting.get(handle)
            if entry is None:
                return
            entry["ids"] += ids
            if not searching:
                del waiting[handle]
                answer(entry["invocation"], entry["ids"], entry["multiple"], entry["app_id"], entry["ids"],
                       entry["persist"])
            return
        if method != "SelectScanners":
            invocation.return_dbus_error("org.freedesktop.DBus.Error.UnknownMethod", method)
            return
        handle, _parent, app_id, scanners, options = params.unpack()
        ids = [s[0] for s in scanners]
        if options.get("searching"):
            waiting[handle] = {"invocation": invocation, "ids": ids, "multiple": options.get("multiple"),
                               "app_id": app_id, "persist": options.get("persist")}
            return
        answer(invocation, ids, options.get("multiple"), app_id, ids, options.get("persist"))

    def on_bus(conn, _name):
        conn.register_object(PATH, iface, on_call, None, None)

    Gio.bus_own_name(Gio.BusType.SESSION, name, Gio.BusNameOwnerFlags.NONE, on_bus, None, None)
    GLib.MainLoop().run()


main()
