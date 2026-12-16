#!/bin/bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# Run all.py against the frontend written in C, with the helper, dialog stand-in and permission
# store of run-persist-c-frontend.sh, and a webcam among the scanners.
#
#   XDP_BUILD=/path/to/xdg-desktop-portal/build tests/run-all-c-frontend.sh
XDP_TEST=all STABLE_CAMERA=1 exec "$(dirname "$0")/run-persist-c-frontend.sh"
