#include <cstdlib>

unsigned int newSessionKey(void)
{
    return (unsigned int)random();
}
