#include <syslog.h>

void audit(int level, const char *what)
{
    syslog(level, what);
}
