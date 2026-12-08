#!/usr/bin/env python3
# SPDX-License-Identifier: LGPL-2.1-or-later
"""A scan of several pages stays open from one page to the next, and ends when the application says
so. Run through run-batch-c-frontend.sh, which gives the portal a duplex feeder (tests/fakefeed)
that loses its stack when it is cancelled, and records the calls made to it."""
import os
import sys

from portal_client import Client, check, failures, v

LOG = os.path.join(os.environ["FAKEFEED_DIR"], "log")
END = ("finished", "no-documents", "error", "cancelled")


def calls():
    """What the backend was asked since the last time this was called."""
    try:
        with open(LOG) as f:
            lines = f.read().split()
    except FileNotFoundError:
        return []
    os.unlink(LOG)
    return lines


def page(c, sess):
    """One frame: its last state, and the number of the image the pixels came from."""
    n = len(c.events)
    fd = c.start_frame(sess)
    with os.fdopen(fd, "rb") as f:
        data = f.read()
    _, ev = c.wait_state(sess, END, n)
    return (ev[1] if ev else None), (data[0] if data else None)


def load(c, sess):
    c.set(sess, [("load", v("b", True))])


def main():
    c = Client()
    code, results = c.select()
    sess = c.open(results["scanners"][0][0], "batch")
    calls()

    got = [page(c, sess) for _ in range(4)]
    check("both sides of both sheets arrive, one frame each",
          got == [("finished", n) for n in (1, 2, 3, 4)], got)
    made = calls()
    check("the scan is not cancelled between its pages", made == ["start"] * 4, made)

    state, _ = page(c, sess)
    check("after the last page the feeder says there are no documents", state == "no-documents", state)
    made = calls()
    check("... and the scan is ended then", made == ["start", "cancel"], made)

    load(c, sess)
    calls()
    got = page(c, sess)
    check("a new scan starts after that", got == ("finished", 1), got)
    c.cancel(sess)
    made = calls()
    check("Cancel() of the frame that finished ends the scan", made == ["start", "cancel"], made)
    c.cancel(sess)
    made = calls()
    check("... once", made == [], made)

    load(c, sess)
    calls()
    page(c, sess)
    first = c.last_frame
    page(c, sess)
    calls()
    c.cancel(sess, first)
    made = calls()
    check("Cancel() of an earlier frame leaves the scan open", made == [], made)
    got = page(c, sess)
    check("... and the next page follows", got == ("finished", 3), got)

    calls()
    refused = None
    try:
        load(c, sess)
    except Exception as e:
        refused = e
    made = calls()
    check("setting an option ends a scan that is open between pages", refused is None and made == ["cancel"],
          (refused, made))
    got = page(c, sess)
    check("... and the next frame is the first of a new scan", got == ("finished", 1), got)

    calls()
    c.call("Close", (), "()", iface="org.freedesktop.portal.Session", path=sess)
    c.pump(lambda: os.path.exists(LOG), 5)
    c.pump(lambda: False, 0.5)
    made = calls()
    check("closing the session ends the scan", "cancel" in made, made)

    c.bus.close_sync(None)

    if failures:
        print(f"{len(failures)} failed")
        return 1
    print("all batch checks passed")
    return 0


sys.exit(main())
