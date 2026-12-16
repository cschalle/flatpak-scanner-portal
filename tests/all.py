#!/usr/bin/env python3
# SPDX-License-Identifier: LGPL-2.1-or-later
"""An application that asks for all scanners gets them only if the user says so, and then every
scanner but not a camera. Run through run-all-c-frontend.sh."""
import os
import sys
import time

from gi.repository import Gio, GLib

from portal_client import Client, check, failures, v

STORE = "org.freedesktop.impl.portal.PermissionStore"
APP = "org.example.Scanny"
# The frontend keeps the list of scanners for this long, SCANNER_CACHE_SECONDS
CACHE_SECONDS = 30
NOT_ALLOWED = "org.freedesktop.portal.Error.NotAllowed"
DENIED = "org.freedesktop.portal.Error.Access-denied"


def store(c, method, args, sig):
    return c.bus.call_sync(STORE, "/org/freedesktop/impl/portal/PermissionStore", STORE, method,
                           GLib.Variant(sig, args), None, Gio.DBusCallFlags.NONE, 20000, None).unpack()


def listed(c):
    return sorted(s[1]["name"] for s in c.call("ListScanners", ({},), "(a{sv})")[0])


def ids(c):
    return {s[1]["name"]: s[0] for s in c.call("ListScanners", ({},), "(a{sv})")[0]}


def reset(c):
    try:
        for i in store(c, "List", ("scanner",), "(s)")[0]:
            store(c, "Delete", ("scanner", i), "(ss)")
    except GLib.Error as e:
        if "NotFound" not in str(e):
            raise


def names(results):
    return sorted(s[1]["name"] for s in results["scanners"])


def main():
    every = os.environ["STAND_IN_ALL"]
    decline = os.environ["STAND_IN_DECLINE_PERSIST"]
    scanners = sorted(["Fake Serial One", "Fake Port One", "Fake Twin", "Fake Twin", "Fake Address Only",
                       "Fake No Port", "Fake Both Drivers", "Fake Net Printer"])

    c = Client()
    reset(c)

    # Picked from the list, a camera is the user's own choice, as before
    c.select(multiple=v("b", True))
    camera = ids(c).get("Fake Webcam")
    check("a camera the user picked is listed", camera is not None, listed(c))
    check("... and may be opened", c.open_error(camera) not in (NOT_ALLOWED, DENIED), c.open_error(camera))

    # The dialog says all, and the application did not ask
    open(every, "w").close()
    c = Client()
    code, results = c.select()
    check("an application that did not ask for all does not get it, whatever the dialog says",
          results.get("all") is not True and listed(c) == [], (code, results, listed(c)))

    # Asked, and the user picks instead
    os.remove(every)
    c = Client()
    code, results = c.select(all=v("b", True))
    check("an application that asked for all and had one picked gets that one",
          code == 0 and results["all"] is False and len(listed(c)) == 1, (code, results))

    # Asked, and the user agrees
    open(every, "w").close()
    c = Client()
    code, results = c.select(all=v("b", True))
    check("the user allows all, and the answer says so", code == 0 and results["all"] is True, (code, results))
    check("... with the scanners found, and no camera", names(results) == scanners, names(results))
    check("... and not remembered, since that was not asked for", results["persist"] is False, results)
    check("every scanner is listed, the network ones too", listed(c) == scanners, listed(c))
    one = ids(c)["Fake Address Only"]
    check("... and can be opened", c.open_error(one) not in (NOT_ALLOWED, DENIED), c.open_error(one))
    check("the camera cannot", c.open_error(camera) == DENIED, c.open_error(camera))
    check("it is not there in the next run", listed(Client()) == [])

    # The filter says which scanners the dialog offers, not what all means
    c = Client()
    code, results = c.select(all=v("b", True), required_capabilities=v("as", ["handheld"]))
    check("all is allowed when no scanner matches the filter",
          code == 0 and results["all"] is True and results["scanners"] == [], (code, results))
    check("... and then lists every scanner", listed(c) == scanners, listed(c))

    # Remembered
    c = Client()
    code, results = c.select(all=v("b", True), persist=v("b", True))
    check("all can be remembered", code == 0 and results["persist"] is True, (code, results))
    check("... and is there in the next run, scanners with no lasting id included", listed(Client()) == scanners,
          listed(Client()))
    check("... where the camera still cannot be opened", Client().open_error(camera) == DENIED)
    check("the permission store has one entry, all, a yes for the application",
          store(c, "List", ("scanner",), "(s)")[0] == ["all"] and
          store(c, "Lookup", ("scanner", "all"), "(ss)")[0].get(APP) == ["yes"],
          store(c, "List", ("scanner",), "(s)")[0])

    # A scanner that was not there when the user agreed
    open(os.environ["STABLE_EXTRA"], "w").close()
    time.sleep(CACHE_SECONDS + 1)
    check("a scanner added later is listed too", listed(Client()) == sorted(scanners + ["Fake Added Later"]),
          listed(Client()))

    # Taken back
    store(c, "DeletePermission", ("scanner", "all", APP), "(sss)")
    check("taken back, the next run has nothing", listed(Client()) == [], listed(Client()))
    check("... and may open nothing", Client().open_error(one) == NOT_ALLOWED)

    # Another application's
    store(c, "SetPermission", ("scanner", True, "all", "org.example.Other", ["yes"]), "(sbssas)")
    check("the permission of another application is not this one's", listed(Client()) == [])
    reset(c)

    # The user agrees to all and not to be remembered
    open(decline, "w").close()
    c = Client()
    code, results = c.select(all=v("b", True), persist=v("b", True))
    check("all without being remembered",
          results["all"] is True and results["persist"] is False and listed(Client()) == [], (code, results))
    os.remove(decline)
    c.bus.close_sync(None)

    if failures:
        print(f"{len(failures)} failed")
        return 1
    print("all checks of the permission for all scanners passed")
    return 0


sys.exit(main())
