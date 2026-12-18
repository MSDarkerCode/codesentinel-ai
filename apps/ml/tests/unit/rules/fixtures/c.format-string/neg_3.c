#include <stdarg.h>
#include <stdio.h>

/* a printf-style wrapper forwards the caller's format on purpose */
void log_line(const char *fmt, ...)
{
    va_list args;
    va_start(args, fmt);
    vprintf(fmt, args);
    va_end(args);
}
