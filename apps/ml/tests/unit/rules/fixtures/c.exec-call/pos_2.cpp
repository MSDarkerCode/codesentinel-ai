#include <unistd.h>

void launch(const char *tool)
{
    execlp(tool, tool, (char *)0);
}
