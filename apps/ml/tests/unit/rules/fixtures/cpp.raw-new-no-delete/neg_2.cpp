#include <memory>

struct Widget { int size; };

std::unique_ptr<Widget> make()
{
    return std::unique_ptr<Widget>(new Widget());
}
