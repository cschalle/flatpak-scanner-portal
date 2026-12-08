#!/bin/bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# Run errors.py against the frontend written in C, with the same fake feeder and setup as
# run-batch-c-frontend.sh.
#
#   XDP_BUILD=/path/to/xdg-desktop-portal/build tests/run-errors-c-frontend.sh
XDP_TEST=errors exec "$(dirname "$0")/run-batch-c-frontend.sh"
