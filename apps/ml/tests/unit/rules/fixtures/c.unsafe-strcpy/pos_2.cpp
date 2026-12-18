#include <cwchar>

void copy_wide(wchar_t *dst, const wchar_t *src)
{
    wcscpy(dst, src);
}
