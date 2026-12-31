// Stand-in for the library's header of this name: any message of ROOT ends the program.
#pragma once
#include <stdexcept>
#include "TError.h"
namespace { const bool crashOnMessage = [] { SetErrorHandler([](int, Bool_t, const char*, const char* m) { throw std::runtime_error(m); }); return true; }(); }
