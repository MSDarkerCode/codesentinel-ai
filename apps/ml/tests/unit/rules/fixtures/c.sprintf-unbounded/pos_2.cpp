#include <cstdarg>
#include <cstdio>

void log_to(const char *fmt, va_list args)
{
    char line[128];
    vsprintf(line, fmt, args);
    puts(line);
}
