#include <stdio.h>
#include <stdlib.h>

void run(const char *file)
{
    char cmd[128];
    snprintf(cmd, sizeof cmd, "cat %s", file);
    system(cmd);
}
