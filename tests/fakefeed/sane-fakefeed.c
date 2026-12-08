/* SPDX-License-Identifier: LGPL-2.1-or-later */
/* A SANE backend for testing scans of more than one page. It has one duplex sheet feeder with two
 * sheets, so four images, and each image is a few gray pixels whose value is the number of the
 * image, from 1. As on such hardware, sane_cancel() ends the batch: what is left of the stack is
 * gone, and the next sane_start() says there are no documents until the option "load" is pressed.
 * While a batch is open no option can be set. Every start and cancel is appended to
 * $FAKEFEED_DIR/log, so that a test can see what was called. A file $FAKEFEED_DIR/fail makes the
 * backend fail: it names the call, "open", "start" or "read", and then a SANE_Status number. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sane/sane.h>

#define IMAGES 4
#define WIDTH 8
#define LINES 4

static const SANE_Device device = { "fakefeed:0", "Fake", "Duplex Feeder", "sheetfed scanner" };
static const SANE_Device *devices[] = { &device, NULL };

static int image;     /* the last image started, 0 for none */
static int sent;      /* bytes of it read */
static int open_batch; /* started and not cancelled */
static int empty;     /* the stack is gone */

static void
record (const char *what)
{
  char path[4096];
  const char *dir = getenv ("FAKEFEED_DIR");
  FILE *f;

  if (dir == NULL)
    return;
  snprintf (path, sizeof path, "%s/log", dir);
  f = fopen (path, "a");
  if (f == NULL)
    return;
  fprintf (f, "%s\n", what);
  fclose (f);
}

/* The status the test asked this call to fail with, or SANE_STATUS_GOOD */
static SANE_Status
failure (const char *call)
{
  char path[4096], wanted[16] = "";
  const char *dir = getenv ("FAKEFEED_DIR");
  int status = SANE_STATUS_GOOD;
  FILE *f;

  if (dir == NULL)
    return SANE_STATUS_GOOD;
  snprintf (path, sizeof path, "%s/fail", dir);
  f = fopen (path, "r");
  if (f == NULL)
    return SANE_STATUS_GOOD;
  if (fscanf (f, "%15s %d", wanted, &status) != 2 || strcmp (wanted, call) != 0)
    status = SANE_STATUS_GOOD;
  fclose (f);
  return (SANE_Status) status;
}

SANE_Status sane_fakefeed_init (SANE_Int *version, SANE_Auth_Callback cb) { if (version) *version = SANE_VERSION_CODE (1, 0, 0); return SANE_STATUS_GOOD; }
void sane_fakefeed_exit (void) {}
SANE_Status sane_fakefeed_get_devices (const SANE_Device ***list, SANE_Bool local) { *list = devices; return SANE_STATUS_GOOD; }

SANE_Status
sane_fakefeed_open (SANE_String_Const name, SANE_Handle *handle)
{
  if (strcmp (name, "fakefeed:0") != 0)
    return SANE_STATUS_INVAL;
  if (failure ("open") != SANE_STATUS_GOOD)
    return failure ("open");
  *handle = (SANE_Handle) &device;
  return SANE_STATUS_GOOD;
}

void sane_fakefeed_close (SANE_Handle handle) {}

static const SANE_Option_Descriptor descriptors[] = {
  { "", "Number of options", "", SANE_TYPE_INT, SANE_UNIT_NONE, sizeof (SANE_Word), SANE_CAP_SOFT_DETECT, SANE_CONSTRAINT_NONE, { NULL } },
  { "load", "Load", "Put the two sheets back", SANE_TYPE_BUTTON, SANE_UNIT_NONE, 0, SANE_CAP_SOFT_SELECT, SANE_CONSTRAINT_NONE, { NULL } },
};
#define OPTIONS ((SANE_Int) (sizeof descriptors / sizeof descriptors[0]))

const SANE_Option_Descriptor *
sane_fakefeed_get_option_descriptor (SANE_Handle handle, SANE_Int option)
{
  return option >= 0 && option < OPTIONS ? &descriptors[option] : NULL;
}

SANE_Status
sane_fakefeed_control_option (SANE_Handle handle, SANE_Int option, SANE_Action action, void *value, SANE_Int *info)
{
  if (info)
    *info = 0;
  if (option == 0 && action == SANE_ACTION_GET_VALUE)
    {
      *(SANE_Word *) value = OPTIONS;
      return SANE_STATUS_GOOD;
    }
  if (option != 1 || action != SANE_ACTION_SET_VALUE)
    return SANE_STATUS_INVAL;
  if (open_batch)
    return SANE_STATUS_DEVICE_BUSY;
  image = 0;
  empty = 0;
  return SANE_STATUS_GOOD;
}

SANE_Status
sane_fakefeed_get_parameters (SANE_Handle handle, SANE_Parameters *p)
{
  p->format = SANE_FRAME_GRAY;
  p->last_frame = SANE_TRUE;
  p->bytes_per_line = p->pixels_per_line = WIDTH;
  p->lines = LINES;
  p->depth = 8;
  return SANE_STATUS_GOOD;
}

SANE_Status
sane_fakefeed_start (SANE_Handle handle)
{
  record ("start");
  if (failure ("start") != SANE_STATUS_GOOD)
    return failure ("start");
  if (empty || image >= IMAGES)
    return SANE_STATUS_NO_DOCS;
  open_batch = 1;
  image++;
  sent = 0;
  return SANE_STATUS_GOOD;
}

SANE_Status
sane_fakefeed_read (SANE_Handle handle, SANE_Byte *data, SANE_Int max, SANE_Int *length)
{
  int n = WIDTH * LINES - sent;

  *length = 0;
  if (failure ("read") != SANE_STATUS_GOOD)
    return failure ("read");
  if (n <= 0)
    return SANE_STATUS_EOF;
  if (n > max)
    n = max;
  memset (data, image, n);
  sent += n;
  *length = n;
  return SANE_STATUS_GOOD;
}

void
sane_fakefeed_cancel (SANE_Handle handle)
{
  record ("cancel");
  if (open_batch)
    empty = 1;
  open_batch = 0;
}

SANE_Status sane_fakefeed_set_io_mode (SANE_Handle h, SANE_Bool n) { return SANE_STATUS_UNSUPPORTED; }
SANE_Status sane_fakefeed_get_select_fd (SANE_Handle h, SANE_Int *fd) { return SANE_STATUS_UNSUPPORTED; }
