#ifndef P10_TEST_CONSOLE_STDIO_V1_H
#define P10_TEST_CONSOLE_STDIO_V1_H

/* Preserve the installed buffered-formatting declarations.  This overlay
 * is selected only for tests explicitly using the standalone streams. */
#include_next <stdio.h>
#include "../console-streams-v1.h"

#endif
