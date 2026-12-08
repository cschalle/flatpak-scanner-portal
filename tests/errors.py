#!/usr/bin/env python3
# SPDX-License-Identifier: LGPL-2.1-or-later
"""An application can tell why a frame or OpenScanner failed. Run through
run-errors-c-frontend.sh, which gives the portal the fake feeder of tests/fakefeed, whose failures
the test chooses by writing a file."""
import os
import sys

from portal_client import Client, check, failures, v

FAIL = os.path.join(os.environ["FAKEFEED_DIR"], "fail")
# SANE_Status
UNSUPPORTED, CANCELLED, BUSY, INVAL, EOF, JAMMED, NO_DOCS, COVER_OPEN, IO_ERROR, NO_MEM, ACCESS_DENIED = range(1, 12)


def fail(call=None, status=None):
    if call is None:
        if os.path.exists(FAIL):
            os.unlink(FAIL)
        return
    with open(FAIL, "w") as f:
        f.write(f"{call} {status}\n")


def frame_error(c, sess):
    n = len(c.events)
    with os.fdopen(c.start_frame(sess), "rb") as f:
        f.read()
    _, ev = c.wait_state(sess, ("finished", "no-documents", "error", "cancelled"), n)
    return ev[1:] if ev else (None, {})


def main():
    c = Client()
    code, results = c.select()
    sid = results["scanners"][0][0]
    sess = c.open(sid, "errors")
    failed = "org.freedesktop.portal.Error.Failed"

    for call in ("start", "read"):
        for status, word in ((JAMMED, "jammed"), (COVER_OPEN, "cover-open"), (IO_ERROR, "io-error"),
                             (BUSY, "busy"), (ACCESS_DENIED, "access-denied"), (INVAL, "invalid"),
                             (NO_MEM, "failed")):
            fail()
            c.set(sess, [("load", v("b", True))])
            fail(call, status)
            state, details = frame_error(c, sess)
            check(f"a failure of sane_{call} is an error event with error '{word}'",
                  state == "error" and details.get("error") == word, (state, details))

    fail("start", JAMMED)
    state, details = frame_error(c, sess)
    check("the event still has the D-Bus error name and a message",
          details.get("code") == failed and bool(details.get("message")), details)
    fail()
    c.call("Close", (), "()", iface="org.freedesktop.portal.Session", path=sess)

    for status, word in ((BUSY, "busy"), (ACCESS_DENIED, "access-denied"), (IO_ERROR, "io-error"),
                         (INVAL, "unavailable"), (NO_MEM, "failed")):
        fail("open", status)
        code, results = c.open_response(sid)
        check(f"a scanner that does not open answers error '{word}'",
              code == 2 and results.get("error") == word, (code, results))
    fail()
    code, results = c.open_response(sid)
    check("and it opens when it can again", code == 0, (code, results))

    c.bus.close_sync(None)

    if failures:
        print(f"{len(failures)} failed")
        return 1
    print("all error checks passed")
    return 0


sys.exit(main())
